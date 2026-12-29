
import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

REPO_ROOT = Path(__file__).resolve().parents[3]
UPLOAD_DIR = REPO_ROOT / "storage" / "uploads"
CLIP_DIR = REPO_ROOT / "storage" / "clips"


def ensure_dirs() -> None:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    CLIP_DIR.mkdir(parents=True, exist_ok=True)


def save_upload(file: UploadFile) -> Path:
    """Write an uploaded .mp4 under storage/uploads and return the path."""
    ensure_dirs()
    dest = UPLOAD_DIR / f"{uuid4().hex}.mp4"
    with dest.open("wb") as out:
        while True:
            chunk = file.file.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
    return dest


def clip_path_for(incident_id: int) -> Path:
    """Return the path for a 10-second incident clip."""
    ensure_dirs()
    return CLIP_DIR / f"{incident_id}.mp4"


def resolve_stored_path(stored: str) -> Path:
    """Turn a stored relative path into an absolute path on disk."""
    path = Path(stored)
    if path.is_absolute():
        return path
    return REPO_ROOT / path


def save_clip(source: Path | None = None) -> Path:
    """Write a 10-second incident clip placeholder under storage/clips.

    TO DO: Implement clipping logic
    """
    ensure_dirs()
    dest = CLIP_DIR / f"{uuid4().hex}.mp4"
    if source is not None and source.exists():
        shutil.copyfile(source, dest)
    else:
        dest.write_bytes(b"")
    return dest


def as_stored_path(path: Path) -> str:
    """Store paths relative to the repo root"""
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)
