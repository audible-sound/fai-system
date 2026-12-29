from __future__ import annotations

from typing import Any

from app.db.connection import get_conn


def create_video(camera_id: str, path: str, status: str = "queued") -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            """
            INSERT INTO videos (camera_id, path, status)
            VALUES (%s, %s, %s)
            RETURNING id, camera_id, path, status, moving_camera
            """,
            (camera_id, path, status),
        ).fetchone()
        conn.commit()
    return dict(row)


def get_video(video_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT id, camera_id, path, status, moving_camera
            FROM videos
            WHERE id = %s
            """,
            (video_id,),
        ).fetchone()
    return dict(row) if row else None


def set_video_status(
    video_id: int,
    status: str,
    moving_camera: bool | None = None,
) -> None:
    with get_conn() as conn:
        if moving_camera is None:
            conn.execute(
                "UPDATE videos SET status = %s WHERE id = %s",
                (status, video_id),
            )
        else:
            conn.execute(
                """
                UPDATE videos
                SET status = %s, moving_camera = %s
                WHERE id = %s
                """,
                (status, moving_camera, video_id),
            )
        conn.commit()
