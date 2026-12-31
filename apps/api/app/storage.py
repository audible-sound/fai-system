
import subprocess
from pathlib import Path
from uuid import uuid4

import cv2
import imageio_ffmpeg
from fastapi import UploadFile

REPO_ROOT = Path(__file__).resolve().parents[3]
UPLOAD_DIR = REPO_ROOT / "storage" / "uploads"
CLIP_DIR = REPO_ROOT / "storage" / "clips"

CLIP_SECONDS = 10.0
BEFORE_CRASH = 3.0  # seconds of the clip before the crash, so 7 seconds are left for after it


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


def _video_seconds(source: Path) -> float:
    cap = cv2.VideoCapture(str(source))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    cap.release()
    return frames / fps if fps > 0 else 0.0


def save_clip(source: Path, timestamp: float) -> tuple[Path, float]:
    """Cut the 10 seconds around the crash and save them under storage/clips.

    timestamp is the crash time in seconds from the start of the video.
    Near the start or end of the video the clip moves, so it still has 10 seconds.
    A shorter video is kept whole.
    Return the clip and the second of the video where it starts.
    """
    ensure_dirs()
    dest = CLIP_DIR / f"{uuid4().hex}.mp4"
    last_start = max(_video_seconds(source) - CLIP_SECONDS, 0.0)
    start = min(max(timestamp - BEFORE_CRASH, 0.0), last_start)
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-loglevel", "error",
        "-ss", f"{start:.3f}", "-i", str(source), "-t", str(CLIP_SECONDS),
        "-an",  # no sound
        # H.264 with these settings plays in every browser. It needs an even width and height
        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
        "-movflags", "+faststart",
        str(dest),
    ]
    result = subprocess.run(command, capture_output=True, text=True, errors="replace")
    if result.returncode != 0:
        dest.unlink(missing_ok=True)
        raise RuntimeError(f"Could not cut a clip from {source}: {result.stderr.strip()}")
    return dest, start


def as_stored_path(path: Path) -> str:
    """Store paths relative to the repo root, with / so they work on every system"""
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)
