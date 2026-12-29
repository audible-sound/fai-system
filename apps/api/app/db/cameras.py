from __future__ import annotations

from typing import Any

import psycopg

from app.db.connection import get_conn


def _fetch_camera(conn: psycopg.Connection, camera_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT id, name, location, lane_polygons FROM cameras WHERE id = %s",
        (camera_id,),
    ).fetchone()
    return dict(row) if row else None


def ensure_camera(camera_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO cameras (id, name, location)
            VALUES (%s, %s, NULL)
            ON CONFLICT (id) DO NOTHING
            """,
            (camera_id, camera_id),
        )
        camera = _fetch_camera(conn, camera_id)
        assert camera is not None
        conn.commit()
    return camera


def get_camera(camera_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        return _fetch_camera(conn, camera_id)
