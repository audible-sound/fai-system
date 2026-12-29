
from fastapi import APIRouter, HTTPException

from app import db
from app.schemas import IncidentOut, VerifyIn, VerifyOut

router = APIRouter(prefix="/incidents", tags=["verify"])

STATUS_BY_DECISION = {
    "confirm": "confirmed",
    "reject": "rejected",
    "modify": "modified",
}
MODIFIABLE_FIELDS = {"priority", "agencies", "justification", "report"}


@router.post("/{incident_id}/verify", response_model=VerifyOut)
def verify_incident(incident_id: int, body: VerifyIn) -> VerifyOut:
    verification_status = STATUS_BY_DECISION[body.decision]
    updates = None
    if body.decision == "modify":
        updates = body.model_dump(include=MODIFIABLE_FIELDS, exclude_none=True)

    try:
        row = db.record_verification(
            incident_id,
            body.decision,
            body.notes,
            verification_status,
            updates,
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="Incident not found") from None

    incident = db.get_incident(incident_id)
    assert incident is not None
    return VerifyOut(
        id=row["id"],
        incident_id=row["incident_id"],
        decision=row["decision"],
        notes=row["notes"],
        created_at=row["created_at"],
        incident=IncidentOut(**incident),
    )
