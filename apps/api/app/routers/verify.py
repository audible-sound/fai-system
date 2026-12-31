import re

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


def _update_report(report: str, priority: str | None, agencies: list[str] | None) -> str:
    """Rewrite the priority line, so the report always matches the incident."""
    line = f"Priority: {priority} · Recommended agencies: {', '.join(agencies or []) or 'none'}"
    # Older reports have the agencies on their own line below the priority
    return re.sub(r"^Priority: .*(\nRecommended agencies: .*)?$", lambda _: line, report, flags=re.MULTILINE)


@router.post("/{incident_id}/verify", response_model=VerifyOut)
def verify_incident(incident_id: int, body: VerifyIn) -> VerifyOut:
    verification_status = STATUS_BY_DECISION[body.decision]
    incident = db.get_incident(incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found")

    # Start from the AI's values, so an earlier change is undone unless it is sent again
    updates = {}
    if incident["ai_priority"]:
        updates = {"priority": incident["ai_priority"], "agencies": incident["ai_agencies"]}
    if body.decision == "confirm":
        updates |= body.model_dump(include={"priority", "agencies"}, exclude_none=True)
    elif body.decision == "modify":
        updates |= body.model_dump(include=MODIFIABLE_FIELDS, exclude_none=True)

    final = {**incident, **updates}
    if final["report"]:
        updates["report"] = _update_report(final["report"], final["priority"], final["agencies"])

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
