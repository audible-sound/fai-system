from __future__ import annotations

from app.db.connection import get_conn

# Demo cameras shown on the dashboard. Change the locations here
CAMERAS = [
    ("CAM-001", "Federal Highway, KM 12"),
    ("CAM-002", "Jalan Ampang junction"),
    ("CAM-003", "Cheras Highway, KM 9"),
    ("CAM-004", "Jalan Balakong flyover"),
]

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS cameras (
    id TEXT PRIMARY KEY,
    name TEXT,
    location TEXT,
    lane_polygons JSONB
);

CREATE TABLE IF NOT EXISTS videos (
    id SERIAL PRIMARY KEY,
    camera_id TEXT NOT NULL REFERENCES cameras(id),
    path TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    moving_camera BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS incidents (
    id SERIAL PRIMARY KEY,
    video_id INTEGER REFERENCES videos(id),
    camera_id TEXT REFERENCES cameras(id),
    location TEXT,
    incident_timestamp TIMESTAMPTZ,
    vehicle_count INTEGER,
    vehicle_types JSONB,
    accident_detected BOOLEAN,
    severity TEXT,
    obstruction TEXT,
    fire BOOLEAN,
    smoke BOOLEAN,
    overturned BOOLEAN,
    confidence JSONB,
    module_outputs JSONB,
    clip_path TEXT,
    priority TEXT,
    agencies JSONB,
    justification TEXT,
    report TEXT,
    verification_status TEXT NOT NULL DEFAULT 'pending'
);

CREATE TABLE IF NOT EXISTS verifications (
    id SERIAL PRIMARY KEY,
    incident_id INTEGER NOT NULL REFERENCES incidents(id),
    decision TEXT NOT NULL,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- The last pipeline step that started. NULL for videos uploaded before this column was added
ALTER TABLE videos ADD COLUMN IF NOT EXISTS stage TEXT;
"""


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(SCHEMA_SQL)
        for camera_id, location in CAMERAS:
            conn.execute(
                """
                INSERT INTO cameras (id, name, location)
                VALUES (%s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET location = EXCLUDED.location
                """,
                (camera_id, camera_id, location),
            )
        conn.commit()
