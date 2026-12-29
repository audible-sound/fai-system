from __future__ import annotations

from typing import Any

from app.db.connection import get_conn
from app.db.incidents import update_incident


def record_verification(
    incident_id: int,
    decision: str,
    notes: str | None,
    verification_status: str,
    updates: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Update the incident and store the verification in one transaction.

    Raise KeyError if the incident does not exist.
    """
    fields = {**(updates or {}), "verification_status": verification_status}
    with get_conn() as conn:
        if not update_incident(conn, incident_id, fields):
            raise KeyError(incident_id)

        row = conn.execute(
            """
            INSERT INTO verifications (incident_id, decision, notes)
            VALUES (%s, %s, %s)
            RETURNING id, incident_id, decision, notes, created_at
            """,
            (incident_id, decision, notes),
        ).fetchone()
        conn.commit()
    return dict(row)
