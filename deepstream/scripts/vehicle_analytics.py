import sys
import time
import queue
import threading
from datetime import datetime, timezone

import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gst, GLib

import pyds
import psycopg2
import cv2
import numpy as np
import ctypes
import cupy as cp


# ---------------- CONFIGURATION ----------------

RTSP_URL = "rtsp://mediamtx:8554/camera1"
CAMERA_NAME = "camera1"

INFER_CONFIG = (
    "/workspace/deepstream/DeepStream-Yolo/"
    "config_infer_primary_yolov8n.txt"
)

TRACKER_LIBRARY = (
    "/opt/nvidia/deepstream/deepstream/lib/"
    "libnvds_nvmultiobjecttracker.so"
)

DB_CONFIG = {
    "host": "vehicle-postgres",
    "port": 5432,
    "database": "vehicle_analytics",
    "user": "vehicle_user",
    "password": "vehicle_pass_2026"
}

VEHICLE_CLASSES = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck"
}

COUNT_LINE_Y = 800

previous_centers = {}
counted_ids = set()
total_count = 0

EVENT_QUEUE = queue.Queue(maxsize=20000)
main_loop = None


# ---------------- DATABASE WORKER ----------------

def database_worker():

    connection = None
    camera_id = None
    pending = []
    last_flush = time.time()

    def connect_database():
        conn = psycopg2.connect(**DB_CONFIG)
        conn.autocommit = False

        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO cameras (camera_name, rtsp_url, location)
                VALUES (%s, %s, %s)
                ON CONFLICT (camera_name) DO NOTHING
                """,
                (CAMERA_NAME, RTSP_URL, "Camera 1")
            )

            cursor.execute(
                "SELECT camera_id FROM cameras WHERE camera_name = %s",
                (CAMERA_NAME,)
            )

            result = cursor.fetchone()

        conn.commit()

        if result is None:
            conn.close()
            raise RuntimeError("Camera record could not be found")

        print("PostgreSQL connected. Camera ID:", result[0])
        return conn, result[0]

    def flush_events(conn, cam_id, events):

        if not events:
            return

        detections = [e for e in events if e["event_type"] == "detection"]
        crossings = [e for e in events if e["event_type"] == "crossing"]

        with conn.cursor() as cursor:

            if detections:
                cursor.executemany(
                    """
                    INSERT INTO detection_events
                    (
                        camera_id, track_id, vehicle_type,
                        vehicle_color, confidence,
                        bbox_x, bbox_y, bbox_width, bbox_height,
                        detected_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    [
                        (
                            cam_id,
                            e["track_id"],
                            e["vehicle_type"],
                            e["vehicle_color"],
                            e["confidence"],
                            e["x"],
                            e["y"],
                            e["width"],
                            e["height"],
                            e["timestamp"]
                        )
                        for e in detections
                    ]
                )

            if crossings:
                cursor.executemany(
                    """
                    INSERT INTO crossing_events
                    (camera_id, track_id, vehicle_type, direction, crossed_at)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    [
                        (
                            cam_id,
                            e["track_id"],
                            e["vehicle_type"],
                            e["direction"],
                            e["timestamp"]
                        )
                        for e in crossings
                    ]
                )

        conn.commit()

        if detections or crossings:
            print(
                f"DB SAVED | Detections: {len(detections)} | "
                f"Crossings: {len(crossings)}"
            )

    stopping = False

    while not stopping:

        try:
            event = EVENT_QUEUE.get(timeout=0.5)

            if event is None:
                stopping = True
            else:
                pending.append(event)

            EVENT_QUEUE.task_done()

        except queue.Empty:
            pass

        should_flush = (
            len(pending) >= 100
            or (pending and time.time() - last_flush >= 1)
            or (stopping and pending)
        )

        if should_flush:

            try:
                if connection is None or connection.closed:
                    connection, camera_id = connect_database()

                flush_events(connection, camera_id, pending)
                pending.clear()
                last_flush = time.time()

            except Exception as error:
                print("DATABASE ERROR:", error)

                if connection is not None:
                    try:
                        connection.close()
                    except Exception:
                        pass

                connection = None
                camera_id = None

                # Keep pending events for the next connection attempt.
                time.sleep(2)

    if connection is not None:
        connection.close()

    print("Database worker stopped.")


def save_event(event):

    try:
        EVENT_QUEUE.put_nowait(event)

    except queue.Full:
        print("WARNING: Database event queue is full. Event skipped.")


# ---------------- VEHICLE COLOR CLASSIFICATION ----------------

def classify_vehicle_color(frame, x, y, width, height):
    frame_h, frame_w = frame.shape[:2]

    x1 = max(0, int(x))
    y1 = max(0, int(y))
    x2 = min(frame_w, int(x + width))
    y2 = min(frame_h, int(y + height))

    if x2 <= x1 or y2 <= y1:
        return "unknown"

    # Focus on the central body to reduce background pixels.
    crop_x1 = x1 + int((x2 - x1) * 0.15)
    crop_x2 = x1 + int((x2 - x1) * 0.85)
    crop_y1 = y1 + int((y2 - y1) * 0.25)
    crop_y2 = y1 + int((y2 - y1) * 0.75)

    roi = frame[crop_y1:crop_y2, crop_x1:crop_x2, :3].get()

    if roi.size == 0 or roi.shape[0] < 4 or roi.shape[1] < 4:
        return "unknown"

    hsv = cv2.cvtColor(roi, cv2.COLOR_RGB2HSV)
    pixels = hsv.reshape(-1, 3)[::5]

    saturation = pixels[:, 1]
    brightness = pixels[:, 2]

    median_s = float(np.median(saturation))
    median_v = float(np.median(brightness))

    if median_s < 35:
        if median_v < 50:
            return "black"
        if median_v < 120:
            return "gray"
        if median_v < 190:
            return "silver"
        return "white"

    colored_pixels = pixels[saturation >= 45]

    if len(colored_pixels) < 10:
        return "unknown"

    hue = float(np.median(colored_pixels[:, 0]))

    if hue < 10 or hue >= 170:
        return "red"
    if hue < 22:
        return "brown" if median_v < 130 else "orange"
    if hue < 35:
        return "yellow"
    if hue < 85:
        return "green"
    if hue < 130:
        return "blue"
    return "purple"


# ---------------- VEHICLE METADATA ----------------

def extract_metadata(pad, info, user_data):

    global total_count

    buffer = info.get_buffer()

    if not buffer:
        return Gst.PadProbeReturn.OK

    batch_meta = pyds.gst_buffer_get_nvds_batch_meta(hash(buffer))

    if not batch_meta:
        return Gst.PadProbeReturn.OK

    frame_list = batch_meta.frame_meta_list

    while frame_list:

        try:
            frame_meta = pyds.NvDsFrameMeta.cast(frame_list.data)
        except StopIteration:
            break

        # Access the RGBA frame for vehicle color analysis.
        try:
            data_type, shape, strides, dataptr, size = (
                pyds.get_nvds_buf_surface_gpu(
                    hash(buffer), frame_meta.batch_id
                )
            )
            ctypes.pythonapi.PyCapsule_GetPointer.restype = ctypes.c_void_p
            ctypes.pythonapi.PyCapsule_GetPointer.argtypes = [
                ctypes.py_object, ctypes.c_char_p
            ]
            c_data_ptr = ctypes.pythonapi.PyCapsule_GetPointer(
                dataptr, None
            )
            owner = buffer
            unownedmem = cp.cuda.UnownedMemory(c_data_ptr, size, owner)
            memptr = cp.cuda.MemoryPointer(unownedmem, 0)
            frame = cp.ndarray(
                shape=shape,
                dtype=data_type,
                memptr=memptr,
                strides=strides,
                order="C",
            )
        except Exception as error:
            print("FRAME ACCESS ERROR:", error)
            frame = None

        obj_list = frame_meta.obj_meta_list

        while obj_list:

            try:
                obj_meta = pyds.NvDsObjectMeta.cast(obj_list.data)
            except StopIteration:
                break

            class_name = VEHICLE_CLASSES.get(obj_meta.class_id)

            if class_name:

                rect = obj_meta.rect_params
                track_id = int(obj_meta.object_id)

                timestamp = datetime.now(timezone.utc)

                x = float(rect.left)
                y = float(rect.top)
                width = float(rect.width)
                height = float(rect.height)

                vehicle_color = (
                    classify_vehicle_color(frame, x, y, width, height)
                    if frame is not None else "unknown"
                )

                print(
                    f"DETECTION | "
                    f"Time: {timestamp.isoformat()} | "
                    f"Camera: {CAMERA_NAME} | "
                    f"Type: {class_name} | "
                    f"Track ID: {track_id} | "
                    f"Confidence: {obj_meta.confidence:.2f} | "
                    f"X: {x:.0f} | Y: {y:.0f} | "
                    f"Color: {vehicle_color}"
                )

                if track_id != 0xFFFFFFFFFFFFFFFF:

                    save_event({
                        "event_type": "detection",
                        "track_id": track_id,
                        "vehicle_type": class_name,
                        "vehicle_color": vehicle_color,
                        "confidence": float(obj_meta.confidence),
                        "x": x,
                        "y": y,
                        "width": width,
                        "height": height,
                        "timestamp": timestamp
                    })

                    center_y = y + height / 2
                    previous_y = previous_centers.get(track_id)

                    if previous_y is not None:

                        crossed = (
                            previous_y < COUNT_LINE_Y <= center_y
                            or
                            previous_y > COUNT_LINE_Y >= center_y
                        )

                        if crossed and track_id not in counted_ids:

                            counted_ids.add(track_id)
                            total_count += 1

                            direction = (
                                "down"
                                if center_y > previous_y
                                else "up"
                            )

                            save_event({
                                "event_type": "crossing",
                                "track_id": track_id,
                                "vehicle_type": class_name,
                                "direction": direction,
                                "timestamp": timestamp
                            })

                            print("\n" + "=" * 45)
                            print("VEHICLE COUNT:", total_count)
                            print("Vehicle:", class_name)
                            print("Track ID:", track_id)
                            print("Direction:", direction)
                            print("=" * 45 + "\n")

                    previous_centers[track_id] = center_y

            try:
                obj_list = obj_list.next
            except StopIteration:
                break

        try:
            frame_list = frame_list.next
        except StopIteration:
            break

    return Gst.PadProbeReturn.OK


# ---------------- RTSP SOURCE ----------------

def connect_source(source, pad, streammux):

    caps = pad.get_current_caps()

    if not caps:
        caps = pad.query_caps(None)

    if not caps:
        return

    structure = caps.get_structure(0)

    if not structure.get_name().startswith("video/"):
        return

    sink_pad = streammux.get_request_pad("sink_0")

    if sink_pad and not sink_pad.is_linked():

        result = pad.link(sink_pad)

        if result == Gst.PadLinkReturn.OK:
            print("RTSP video source connected successfully.")
        else:
            print("RTSP source linking failed:", result)


# ---------------- BUS HANDLER ----------------

def bus_call(bus, message, loop):

    if message.type == Gst.MessageType.EOS:
        print("End of stream received.")
        loop.quit()

    elif message.type == Gst.MessageType.ERROR:

        error, debug = message.parse_error()

        print("GStreamer ERROR:", error)
        print("Debug information:", debug)

        loop.quit()

    return True


# ---------------- MAIN PIPELINE ----------------

def main():

    global main_loop

    Gst.init(None)

    # Start PostgreSQL background worker.
    db_thread = threading.Thread(
        target=database_worker,
        daemon=True
    )
    db_thread.start()

    pipeline = Gst.Pipeline.new("vehicle-analytics-pipeline")

    source = Gst.ElementFactory.make("uridecodebin", "camera-source")
    streammux = Gst.ElementFactory.make("nvstreammux", "stream-muxer")
    pgie = Gst.ElementFactory.make("nvinfer", "vehicle-detector")
    tracker = Gst.ElementFactory.make("nvtracker", "vehicle-tracker")
    converter = Gst.ElementFactory.make("nvvideoconvert", "color-converter")
    capsfilter = Gst.ElementFactory.make("capsfilter", "rgba-caps")
    sink = Gst.ElementFactory.make("fakesink", "output-sink")

    elements = [source, streammux, pgie, tracker, converter, capsfilter, sink]

    for element in elements:

        if element is None:
            print("ERROR: Failed to create a GStreamer element.")
            EVENT_QUEUE.put(None)
            db_thread.join(timeout=5)
            return

        pipeline.add(element)

    source.set_property("uri", RTSP_URL)

    source.connect(
        "pad-added",
        lambda src, pad: connect_source(src, pad, streammux)
    )

    streammux.set_property("width", 1920)
    streammux.set_property("height", 1080)
    streammux.set_property("batch-size", 1)
    streammux.set_property("live-source", 1)
    streammux.set_property("batched-push-timeout", 40000)

    pgie.set_property("config-file-path", INFER_CONFIG)

    tracker.set_property("tracker-width", 640)
    tracker.set_property("tracker-height", 384)
    tracker.set_property("gpu-id", 0)
    tracker.set_property("ll-lib-file", TRACKER_LIBRARY)

    # Unified memory is required for frame access on x86_64.
    converter.set_property("nvbuf-memory-type", 3)
    capsfilter.set_property(
        "caps",
        Gst.Caps.from_string(
            "video/x-raw(memory:NVMM), format=RGBA"
        )
    )

    sink.set_property("sync", False)
    sink.set_property("async", False)

    if not streammux.link(pgie):
        print("ERROR: Streammux linking failed.")
        pipeline.set_state(Gst.State.NULL)
        EVENT_QUEUE.put(None)
        db_thread.join(timeout=5)
        return

    if not pgie.link(tracker):
        print("ERROR: Inference-to-tracker linking failed.")
        pipeline.set_state(Gst.State.NULL)
        EVENT_QUEUE.put(None)
        db_thread.join(timeout=5)
        return

    if not tracker.link(converter):
        print("ERROR: Tracker-to-converter linking failed.")
        pipeline.set_state(Gst.State.NULL)
        EVENT_QUEUE.put(None)
        db_thread.join(timeout=5)
        return

    if not converter.link(capsfilter):
        print("ERROR: Converter-to-capsfilter linking failed.")
        pipeline.set_state(Gst.State.NULL)
        EVENT_QUEUE.put(None)
        db_thread.join(timeout=5)
        return

    if not capsfilter.link(sink):
        print("ERROR: Capsfilter-to-sink linking failed.")
        pipeline.set_state(Gst.State.NULL)
        EVENT_QUEUE.put(None)
        db_thread.join(timeout=5)
        return

    rgba_src_pad = capsfilter.get_static_pad("src")

    if not rgba_src_pad:
        print("ERROR: Could not get RGBA source pad.")
        pipeline.set_state(Gst.State.NULL)
        EVENT_QUEUE.put(None)
        db_thread.join(timeout=5)
        return

    rgba_src_pad.add_probe(
        Gst.PadProbeType.BUFFER,
        extract_metadata,
        None
    )

    main_loop = GLib.MainLoop()

    bus = pipeline.get_bus()
    bus.add_signal_watch()
    bus.connect("message", bus_call, main_loop)

    print("\nStarting vehicle analytics on camera1...")
    print("YOLOv8n detection enabled.")
    print("NvTracker enabled.")
    print("Line crossing count enabled.")
    print("PostgreSQL event storage enabled.")
    print("Vehicle color classification enabled (HSV heuristic).")
    print("Press Ctrl+C to stop.\n")

    try:

        state = pipeline.set_state(Gst.State.PLAYING)

        if state == Gst.StateChangeReturn.FAILURE:
            print("ERROR: Pipeline failed to start.")
        else:
            main_loop.run()

    except KeyboardInterrupt:
        print("\nStopping vehicle analytics...")

    finally:

        pipeline.set_state(Gst.State.NULL)

        # Allow queued database events to be saved.
        EVENT_QUEUE.put(None)
        db_thread.join(timeout=15)

        print("Vehicle analytics stopped.")


if __name__ == "__main__":
    main()
