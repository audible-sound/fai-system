from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile

from app import db, storage
from app.pipeline.run import run_pipeline
from app.schemas import VideoOut

router = APIRouter(prefix="/videos", tags=["videos"])


def _process_video(video_id: int) -> None:
    try:
        run_pipeline(video_id)
    except Exception:
        db.set_video_status(video_id, "failed")
        raise


@router.post("", response_model=VideoOut, status_code=201)
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    camera_id: str = Form(...),
) -> VideoOut:
    filename = (file.filename or "").lower()
    if not filename.endswith(".mp4"):
        raise HTTPException(status_code=400, detail="Upload an .mp4 file")
    if not camera_id.strip():
        raise HTTPException(status_code=400, detail="camera_id is required")

    db.ensure_camera(camera_id.strip())
    saved = storage.save_upload(file)
    video = db.create_video(camera_id.strip(), storage.as_stored_path(saved))
    background_tasks.add_task(_process_video, video["id"])
    return VideoOut(**video)


@router.get("/{video_id}", response_model=VideoOut)
def get_video(video_id: int) -> VideoOut:
    video = db.get_video(video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    return VideoOut(**video)
