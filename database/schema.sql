-- Vehicle Analytics Database Schema
-- PostgreSQL 16
-- Schema only: no application data or credentials.

CREATE TABLE public.cameras (
    camera_id integer NOT NULL,
    camera_name varchar(100) NOT NULL,
    rtsp_url text,
    location varchar(255),
    created_at timestamptz DEFAULT now(),
    CONSTRAINT cameras_pkey PRIMARY KEY (camera_id),
    CONSTRAINT cameras_camera_name_key UNIQUE (camera_name)
);

CREATE SEQUENCE public.cameras_camera_id_seq
    AS integer START WITH 1 INCREMENT BY 1 CACHE 1;

ALTER SEQUENCE public.cameras_camera_id_seq
    OWNED BY public.cameras.camera_id;

ALTER TABLE public.cameras
    ALTER COLUMN camera_id
    SET DEFAULT nextval('public.cameras_camera_id_seq'::regclass);


CREATE TABLE public.detection_events (
    event_id bigint NOT NULL,
    camera_id integer,
    track_id bigint,
    vehicle_type varchar(50) NOT NULL,
    vehicle_color varchar(50) DEFAULT 'unknown',
    confidence double precision,
    bbox_x double precision,
    bbox_y double precision,
    bbox_width double precision,
    bbox_height double precision,
    detected_at timestamptz DEFAULT now(),
    CONSTRAINT detection_events_pkey PRIMARY KEY (event_id),
    CONSTRAINT detection_events_camera_id_fkey
        FOREIGN KEY (camera_id) REFERENCES public.cameras(camera_id)
);

CREATE SEQUENCE public.detection_events_event_id_seq
    START WITH 1 INCREMENT BY 1 CACHE 1;

ALTER SEQUENCE public.detection_events_event_id_seq
    OWNED BY public.detection_events.event_id;

ALTER TABLE public.detection_events
    ALTER COLUMN event_id
    SET DEFAULT nextval('public.detection_events_event_id_seq'::regclass);


CREATE TABLE public.crossing_events (
    crossing_id bigint NOT NULL,
    camera_id integer,
    track_id bigint NOT NULL,
    vehicle_type varchar(50),
    direction varchar(30),
    crossed_at timestamptz DEFAULT now(),
    CONSTRAINT crossing_events_pkey PRIMARY KEY (crossing_id),
    CONSTRAINT crossing_events_camera_id_fkey
        FOREIGN KEY (camera_id) REFERENCES public.cameras(camera_id)
);

CREATE SEQUENCE public.crossing_events_crossing_id_seq
    START WITH 1 INCREMENT BY 1 CACHE 1;

ALTER SEQUENCE public.crossing_events_crossing_id_seq
    OWNED BY public.crossing_events.crossing_id;

ALTER TABLE public.crossing_events
    ALTER COLUMN crossing_id
    SET DEFAULT nextval('public.crossing_events_crossing_id_seq'::regclass);


CREATE INDEX idx_detection_time
    ON public.detection_events USING btree (detected_at);

CREATE INDEX idx_detection_track
    ON public.detection_events USING btree (track_id);

CREATE INDEX idx_crossing_time
    ON public.crossing_events USING btree (crossed_at);
