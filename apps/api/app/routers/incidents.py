from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app import db, storage
from app.schemas import IncidentOut

router = APIRouter(prefix="/incidents", tags=["incidents"])


@router.get("", response_model=list[IncidentOut])
def list_incidents() -> list[IncidentOut]:
    return [IncidentOut(**row) for row in db.list_incidents()]


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(incident_id: int) -> IncidentOut:
    incident = db.get_incident(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return IncidentOut(**incident)


@router.get("/{incident_id}/clip", response_class=FileResponse)
def get_clip(incident_id: int) -> FileResponse:
    incident = db.get_incident(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    if not incident["clip_path"]:
        raise HTTPException(status_code=404, detail="Clip not found")
    clip = storage.resolve_stored_path(incident["clip_path"])
    if not clip.is_file():
        raise HTTPException(status_code=404, detail="Clip not found")
    # Without no-cache, the browser can show an old clip after the database is reset
    return FileResponse(clip, media_type="video/mp4", headers={"Cache-Control": "no-cache"})
