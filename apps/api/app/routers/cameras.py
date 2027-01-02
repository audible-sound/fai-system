from fastapi import APIRouter

from app import db
from app.schemas import CameraOut

router = APIRouter(prefix="/cameras", tags=["cameras"])


@router.get("", response_model=list[CameraOut])
def list_cameras() -> list[CameraOut]:
    return [CameraOut(**row) for row in db.list_cameras()]
