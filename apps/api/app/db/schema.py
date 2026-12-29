from __future__ import annotations

from app.db.connection import get_conn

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
"""


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(SCHEMA_SQL)
        conn.execute(
            """
            INSERT INTO cameras (id, name, location)
            VALUES ('CAM-001', 'Default camera', NULL)
            ON CONFLICT (id) DO NOTHING
            """
        )
        conn.commit()
