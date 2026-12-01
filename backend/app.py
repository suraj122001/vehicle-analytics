import os
from contextlib import contextmanager
from datetime import datetime

import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware


app = FastAPI(
    title="Vehicle Analytics API",
    description="Live vehicle detection and traffic analytics from DeepStream and PostgreSQL.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@contextmanager
def get_db():
    connection = None
    try:
        connection = psycopg2.connect(
            host=os.environ["DB_HOST"],
            port=os.getenv("DB_PORT", "5432"),
            dbname=os.environ["DB_NAME"],
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            connect_timeout=5,
        )
        yield connection
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}")
    finally:
        if connection is not None:
            connection.close()


def fetch_all(sql, params=None):
    with get_db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params or ())
            return [dict(row) for row in cur.fetchall()]


def fetch_one(sql, params=None):
    rows = fetch_all(sql, params)
    return rows[0] if rows else {}


@app.get("/")
def root():
    return {
        "application": "Vehicle Analytics API",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def health():
    row = fetch_one("SELECT NOW() AS database_time")
    return {
        "status": "healthy",
        "database": "connected",
        "database_time": row["database_time"],
    }


@app.get("/api/cameras")
def cameras():
    return fetch_all("""
        SELECT camera_id, camera_name, location, created_at
        FROM cameras
        ORDER BY camera_id
    """)


@app.get("/api/dashboard/summary")
def dashboard_summary():
    detections = fetch_one("""
        SELECT
            COUNT(*) AS total_detections,
            COUNT(*) FILTER (
                WHERE detected_at >= NOW() - INTERVAL '24 hours'
            ) AS detections_24h,
            COUNT(DISTINCT track_id) AS distinct_track_ids,
            MAX(detected_at) AS latest_detection
        FROM detection_events
    """)

    crossings = fetch_one("""
        SELECT
            COUNT(*) AS total_crossings,
            COUNT(*) FILTER (
                WHERE crossed_at >= NOW() - INTERVAL '24 hours'
            ) AS crossings_24h,
            MAX(crossed_at) AS latest_crossing
        FROM crossing_events
    """)

    return {
        "detections": detections,
        "crossings": crossings,
    }


@app.get("/api/analytics/vehicle-types")
def vehicle_types():
    return fetch_all("""
        SELECT vehicle_type, COUNT(*) AS total
        FROM detection_events
        GROUP BY vehicle_type
        ORDER BY total DESC
    """)


@app.get("/api/analytics/colors")
def vehicle_colors():
    return fetch_all("""
        SELECT
            COALESCE(NULLIF(vehicle_color, ''), 'unknown') AS vehicle_color,
            COUNT(*) AS total
        FROM detection_events
        GROUP BY 1
        ORDER BY total DESC
    """)


@app.get("/api/analytics/directions")
def crossing_directions():
    return fetch_all("""
        SELECT
            COALESCE(direction, 'unknown') AS direction,
            COUNT(*) AS total
        FROM crossing_events
        GROUP BY direction
        ORDER BY total DESC
    """)


@app.get("/api/detections")
def detections(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    vehicle_type: str | None = None,
    vehicle_color: str | None = None,
    camera_id: int | None = None,
):
    conditions = []
    params = []

    if vehicle_type:
        conditions.append("vehicle_type = %s")
        params.append(vehicle_type)

    if vehicle_color:
        conditions.append("vehicle_color = %s")
        params.append(vehicle_color)

    if camera_id is not None:
        conditions.append("camera_id = %s")
        params.append(camera_id)

    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    params.extend([limit, offset])

    return fetch_all(f"""
        SELECT
            event_id, camera_id, track_id, vehicle_type, vehicle_color,
            confidence, bbox_x, bbox_y, bbox_width, bbox_height, detected_at
        FROM detection_events
        {where}
        ORDER BY detected_at DESC
        LIMIT %s OFFSET %s
    """, params)


@app.get("/api/crossings")
def crossings(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    vehicle_type: str | None = None,
    direction: str | None = None,
    camera_id: int | None = None,
):
    conditions = []
    params = []

    if vehicle_type:
        conditions.append("vehicle_type = %s")
        params.append(vehicle_type)

    if direction:
        conditions.append("direction = %s")
        params.append(direction)

    if camera_id is not None:
        conditions.append("camera_id = %s")
        params.append(camera_id)

    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    params.extend([limit, offset])

    return fetch_all(f"""
        SELECT
            crossing_id, camera_id, track_id, vehicle_type, direction, crossed_at
        FROM crossing_events
        {where}
        ORDER BY crossed_at DESC
        LIMIT %s OFFSET %s
    """, params)


@app.get("/api/analytics/hourly")
def hourly_analytics():
    return fetch_all("""
        SELECT
            date_trunc('hour', detected_at) AS hour,
            vehicle_type,
            COUNT(*) AS total
        FROM detection_events
        WHERE detected_at >= NOW() - INTERVAL '24 hours'
        GROUP BY 1, 2
        ORDER BY 1
    """)
