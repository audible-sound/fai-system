"""Database access for the API. Import with `from app import db`."""

from app.db.cameras import ensure_camera, get_camera, list_cameras
from app.db.connection import ping
from app.db.incidents import create_incident, get_incident, list_incidents
from app.db.schema import init_db
from app.db.verifications import record_verification
from app.db.videos import create_video, get_video, set_video_stage, set_video_status

__all__ = [
    "init_db",
    "ping",
    "ensure_camera",
    "get_camera",
    "list_cameras",
    "create_video",
    "get_video",
    "set_video_stage",
    "set_video_status",
    "list_incidents",
    "get_incident",
    "create_incident",
    "record_verification",
]
