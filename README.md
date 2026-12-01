# Real-Time Vehicle Analytics System

A real-time vehicle detection, tracking and traffic analytics application built using NVIDIA DeepStream 8, YOLOv8, PostgreSQL, FastAPI and React.

## Overview

The system processes an RTSP camera stream, detects and tracks vehicles, records detection and line-crossing events in PostgreSQL, and displays analytics through a React dashboard.

## Features

- Real-time vehicle detection using YOLOv8 and NVIDIA DeepStream
- Multi-object tracking with persistent track IDs
- Vehicle classification: car, motorcycle, bus and truck
- Vehicle colour estimation
- Virtual line-crossing detection and direction recording
- PostgreSQL storage for detection and crossing events
- FastAPI REST backend
- React dashboard with charts and analytics
- RTSP video streaming through MediaMTX

## System Architecture

```text
RTSP Camera / Video
        |
        v
     MediaMTX
        |
        v
 NVIDIA DeepStream 8
        |
        v
 YOLOv8 Vehicle Detection
        |
        v
 Multi-Object Tracking
        |
        v
 Vehicle Analytics
        |
        v
    PostgreSQL
        |
        v
      FastAPI
        |
        v
  React Dashboard
```

## Project Screenshots

### Dashboard Overview
![Dashboard Overview](screenshots/dashboard-overview.png)

### Vehicle Analytics
![Vehicle Analytics](screenshots/vehicle-analytics.png)

### API / System View
![API and System View](screenshots/vehicle-analyticsapi.png)

## Technology Stack

| Component | Technology |
|---|---|
| Operating System | Ubuntu 24.04 / WSL2 |
| Video Analytics | NVIDIA DeepStream 8 |
| Object Detection | YOLOv8n |
| Object Tracking | NVIDIA NvTracker |
| GPU Acceleration | NVIDIA GPU / TensorRT |
| Video Streaming | MediaMTX / RTSP |
| Backend | Python / FastAPI |
| Database | PostgreSQL 16 |
| Frontend | React / Vite |
| Charts | Recharts |
| Containerization | Docker |

## Project Structure

```text
vehicle-analytics/
├── backend/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   ├── package.json
│   └── Dockerfile
├── deepstream/
│   ├── scripts/
│   │   └── vehicle_analytics.py
│   └── DeepStream-Yolo/
├── database/
│   └── schema.sql
├── mediamtx/
│   └── mediamtx.yml
├── models/
├── .gitignore
└── README.md
```

## Requirements

- Ubuntu 24.04 or compatible Linux environment
- Docker with NVIDIA Container Toolkit
- NVIDIA GPU and compatible drivers
- NVIDIA DeepStream 8 container image
- PostgreSQL 16
- Node.js 20 or later for frontend development

## Environment Configuration

Copy the backend environment template:

```bash
cp backend/.env.example backend/.env
```

Edit backend/.env and set your database password. Never commit real credentials or the .env file.

## Database Setup

The database schema is available in database/schema.sql. Create the vehicle_analytics database and application user, then apply the schema:

```bash
psql -U vehicle_user -d vehicle_analytics -f database/schema.sql
```

The schema defines cameras, detection_events and crossing_events, including their keys, sequences and indexes.

## Application Access

When the application containers are running:

| Service | URL |
|---|---|
| React Dashboard | http://localhost:3000 |
| FastAPI Backend | http://localhost:8000 |
| API Health | http://localhost:8000/health |
| Swagger Documentation | http://localhost:8000/docs |

## API Endpoints

| Endpoint | Description |
|---|---|
| GET /health | Backend and database health |
| GET /api/cameras | Camera information |
| GET /api/dashboard/summary | Dashboard summary |
| GET /api/analytics/vehicle-types | Vehicle type analytics |
| GET /api/analytics/colors | Vehicle colour analytics |
| GET /api/analytics/directions | Crossing direction analytics |
| GET /api/analytics/hourly | Hourly analytics |
| GET /api/detections | Detection records with filters and pagination |
| GET /api/crossings | Crossing records with filters and pagination |

Interactive API documentation is available at http://localhost:8000/docs.

## Data Flow

1. MediaMTX provides the RTSP camera stream.
2. DeepStream processes the incoming video.
3. YOLOv8 detects vehicles.
4. NvTracker assigns and maintains tracking IDs.
5. Analytics logic estimates vehicle colours and detects line crossings.
6. Detection and crossing events are stored in PostgreSQL.
7. FastAPI provides REST APIs for stored records.
8. React retrieves API data and displays dashboard analytics.

## Limitations

- Vehicle colour estimation may vary with lighting, shadows and camera quality.
- Tracking IDs are not guaranteed to identify the same physical vehicle across separate camera streams.
- Line-crossing accuracy depends on camera position and the configured counting line.
- GPU compatibility depends on the host NVIDIA driver and DeepStream/TensorRT environment.
- The current development setup is configured around camera1. Additional cameras require configuration and validation.

## Project Status

The current development environment has a working DeepStream-to-PostgreSQL processing pipeline, a FastAPI backend and a React dashboard.

Further work can include performance optimization, multi-camera validation, improved vehicle attribute classification and deployment improvements.

## Third-Party Components

This project uses NVIDIA DeepStream and DeepStream-Yolo. Refer to the included third-party license files and upstream project terms when using or redistributing these components.

## Author

Developed as a vehicle detection and traffic analytics project combining computer vision, GPU-accelerated video processing, backend APIs and web technologies.
