from __future__ import annotations

from typing import Any

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from app.db.connection import get_conn

_JSONB_COLUMNS = {"vehicle_types", "confidence", "module_outputs", "agencies"}


def _db_values(fields: dict[str, Any]) -> list[Any]:
    """Return field values in order, wrapping non-null JSONB columns."""
    return [
        Jsonb(value) if column in _JSONB_COLUMNS and value is not None else value
        for column, value in fields.items()
    ]


def _incident_select() -> str:
    return """
        SELECT
            i.id,
            i.video_id,
            i.camera_id,
            COALESCE(i.location, c.location) AS location,
            i.incident_timestamp AS timestamp,
            i.vehicle_count,
            i.vehicle_types,
            i.accident_detected,
            i.severity,
            i.obstruction,
            i.fire,
            i.smoke,
            i.overturned,
            i.confidence,
            i.module_outputs,
            i.clip_path,
            i.priority,
            i.agencies,
            i.justification,
            i.report,
            i.verification_status,
            v.notes AS note
        FROM incidents i
        LEFT JOIN cameras c ON c.id = i.camera_id
        LEFT JOIN LATERAL (
            SELECT notes FROM verifications WHERE incident_id = i.id ORDER BY id DESC LIMIT 1
        ) v ON TRUE
    """


def _with_ai_values(row: dict[str, Any]) -> dict[str, Any]:
    """Add the AI's own priority and agencies, which a review never changes."""
    profile = (row["module_outputs"] or {}).get("incident_profile")
    support = profile["decision_support"] if profile else None  # older incidents have no profile
    return {
        **row,
        "ai_priority": (support["priority"] or "review").lower() if support else None,
        "ai_agencies": [item["agency"] for item in support["recommended_agencies"]] if support else None,
    }


def _get_incident(conn: psycopg.Connection, incident_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        _incident_select() + " WHERE i.id = %s",
        (incident_id,),
    ).fetchone()
    return _with_ai_values(row) if row else None


def update_incident(conn: psycopg.Connection, incident_id: int, fields: dict[str, Any]) -> bool:
    """Update incident columns inside the caller's transaction.

    Return False if the incident does not exist.
    """
    if "id" in fields:
        raise ValueError("Incident id cannot be updated")
    assignments = sql.SQL(", ").join(
        sql.SQL("{} = %s").format(sql.Identifier(column)) for column in fields
    )
    cursor = conn.execute(
        sql.SQL("UPDATE incidents SET {} WHERE id = %s").format(assignments),
        (*_db_values(fields), incident_id),
    )
    return cursor.rowcount > 0


def list_incidents() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(_incident_select() + " ORDER BY i.id DESC").fetchall()
    return [_with_ai_values(row) for row in rows]


def get_incident(incident_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        return _get_incident(conn, incident_id)


def create_incident(payload: dict[str, Any]) -> dict[str, Any]:
    """Insert an incident profile. Used by the pipeline after fusion."""
    fields = {
        "video_id": payload.get("video_id"),
        "camera_id": payload.get("camera_id"),
        "location": payload.get("location"),
        "incident_timestamp": payload.get("timestamp") or payload.get("incident_timestamp"),
        "vehicle_count": payload.get("vehicle_count"),
        "vehicle_types": payload.get("vehicle_types"),
        "accident_detected": payload.get("accident_detected", True),
        "severity": payload.get("severity"),
        "obstruction": payload.get("obstruction"),
        "fire": payload.get("fire"),
        "smoke": payload.get("smoke"),
        "overturned": payload.get("overturned"),
        "confidence": payload.get("confidence"),
        "module_outputs": payload.get("module_outputs"),
        "clip_path": payload.get("clip_path"),
        "priority": payload.get("priority"),
        "agencies": payload.get("agencies"),
        "justification": payload.get("justification"),
        "report": payload.get("report"),
        "verification_status": payload.get("verification_status", "pending"),
    }
    columns = ", ".join(fields)
    placeholders = ", ".join(["%s"] * len(fields))
    with get_conn() as conn:
        row = conn.execute(
            f"""
            INSERT INTO incidents ({columns})
            VALUES ({placeholders})
            RETURNING id
            """,
            _db_values(fields),
        ).fetchone()

        #database generates the incident ID. Complete the initial advice snapshot in this transaction before it can be read by the dashboard
        outputs = fields["module_outputs"] or {}
        profile = outputs.get("incident_profile")
        if profile is not None:
            outputs = {
                **outputs,
                "incident_profile": {
                    **profile,
                    "incident_id": row["id"]
                }
            }
            update_incident(
                conn,
                row["id"],
                {"module_outputs": outputs}
            )
        created = _get_incident(conn, row["id"])
        assert created is not None
        conn.commit()
    return created