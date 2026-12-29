from fastapi import APIRouter, HTTPException

from app import db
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
