import os
import time
import threading


class Camera1Perf:
    def __init__(self):
        self.enabled = os.getenv("CAMERA1_PERF", "0") == "1"
        self.lock = threading.Lock()

        self.started_ns = 0
        self.ingress_total = 0
        self.processed_total = 0

        self.callback_count = 0
        self.callback_time_ns = 0
        self.callback_max_ns = 0

        self.last_tick_ns = 0
        self.last_ingress = 0
        self.last_processed = 0

        self.measurement_started_ns = 0
        self.measurement_ingress_start = 0
        self.measurement_processed_start = 0
        self.measurement_callback_count_start = 0
        self.measurement_callback_time_start = 0
        self.measurement_callback_max_start = 0

        self.summary_printed = False

    def start(self):
        if not self.enabled:
            return

        now = time.monotonic_ns()
        with self.lock:
            self.started_ns = now
            self.last_tick_ns = now

        print("CAMERA1 PERF | Instrumentation enabled")
        print("CAMERA1 PERF | Warmup: 10 seconds")
        print("CAMERA1 PERF | Measurement: 60 seconds")

    def ingress_probe(self, pad, info, user_data):
        if self.enabled and info.get_buffer() is not None:
            with self.lock:
                self.ingress_total += 1

        # Import Gst lazily; the application already initializes it.
        from gi.repository import Gst
        return Gst.PadProbeReturn.OK

    def record_processed(self, frame_count, callback_time_ns):
        if not self.enabled:
            return

        with self.lock:
            self.processed_total += frame_count
            self.callback_count += 1
            self.callback_time_ns += callback_time_ns
            self.callback_max_ns = max(
                self.callback_max_ns, callback_time_ns
            )

    def mark_event_queued(self, event):
        if self.enabled:
            event["_perf_enqueued_ns"] = time.monotonic_ns()

    def queue_snapshot(self, event_queue):
        now = time.monotonic_ns()

        with event_queue.mutex:
            depth = len(event_queue.queue)
            timestamps = [
                item.get("_perf_enqueued_ns")
                for item in event_queue.queue
                if isinstance(item, dict)
                and item.get("_perf_enqueued_ns") is not None
            ]

        oldest_age_ms = (
            (now - min(timestamps)) / 1_000_000
            if timestamps else 0.0
        )

        return depth, oldest_age_ms

    def report_tick(self, event_queue):
        if not self.enabled:
            return False

        now = time.monotonic_ns()

        with self.lock:
            elapsed = (now - self.started_ns) / 1_000_000_000

            ingress = self.ingress_total
            processed = self.processed_total

            interval_s = max(
                (now - self.last_tick_ns) / 1_000_000_000,
                0.001
            )

            ingress_fps = (ingress - self.last_ingress) / interval_s
            processed_fps = (
                processed - self.last_processed
            ) / interval_s

            self.last_tick_ns = now
            self.last_ingress = ingress
            self.last_processed = processed

            if elapsed >= 10 and self.measurement_started_ns == 0:
                self.measurement_started_ns = now
                self.measurement_ingress_start = ingress
                self.measurement_processed_start = processed
                self.measurement_callback_count_start = (
                    self.callback_count
                )
                self.measurement_callback_time_start = (
                    self.callback_time_ns
                )
                self.measurement_callback_max_start = (
                    self.callback_max_ns
                )

            if 10 <= elapsed < 70:
                phase = "MEASURE"
            elif elapsed < 10:
                phase = "WARMUP"
            else:
                phase = "DRAIN"

        depth, oldest_age_ms = self.queue_snapshot(event_queue)

        print(
            f"CAMERA1 PERF | {phase} | "
            f"elapsed={elapsed:.1f}s | "
            f"ingress_fps={ingress_fps:.2f} | "
            f"processed_fps={processed_fps:.2f} | "
            f"queue_depth={depth} | "
            f"oldest_queue_age_ms={oldest_age_ms:.1f}"
        )

        if elapsed >= 70 and not self.summary_printed:
            with self.lock:
                duration = max(
                    (now - self.measurement_started_ns)
                    / 1_000_000_000,
                    0.001
                )

                measured_ingress = (
                    ingress - self.measurement_ingress_start
                )
                measured_processed = (
                    processed - self.measurement_processed_start
                )

                callback_count = (
                    self.callback_count
                    - self.measurement_callback_count_start
                )
                callback_time = (
                    self.callback_time_ns
                    - self.measurement_callback_time_start
                )

                callback_max = max(
                    0,
                    self.callback_max_ns
                    - self.measurement_callback_max_start
                )

                self.summary_printed = True

            average_callback_ms = (
                callback_time / callback_count / 1_000_000
                if callback_count else 0.0
            )

            print("========== CAMERA1 PHASE 1 SUMMARY ==========")
            print(f"Measurement duration: {duration:.2f} seconds")
            print(f"Decoded ingress buffers: {measured_ingress}")
            print(f"Processed frame metadata: {measured_processed}")
            print(
                f"Average ingress FPS: "
                f"{measured_ingress / duration:.2f}"
            )
            print(
                f"Average processed FPS: "
                f"{measured_processed / duration:.2f}"
            )
            print(
                f"RGBA callback average time: "
                f"{average_callback_ms:.3f} ms"
            )
            print(
                f"RGBA callback maximum time: "
                f"{callback_max / 1_000_000:.3f} ms"
            )
            print(
                f"Final DB queue depth: {depth}, "
                f"oldest queued age: {oldest_age_ms:.1f} ms"
            )
            print("==============================================")

            return False

        return True
