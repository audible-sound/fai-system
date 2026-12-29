"""
Inputs: incident dict, assessments {severity, obstruction, fire_smoke}, camera dict.
Outputs: {priority, agencies, justification, report}.
"""

from __future__ import annotations

from typing import Any


HIGH_SEVERITY = {"high", "severe"}
MODERATE_SEVERITY = {"moderate", "medium"}
LOW_SEVERITY = {"low"}
MAJOR_OBSTRUCTION = {"major"}
PARTIAL_OR_NONE = {"none", "partial", ""}


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value > 0
    return _norm(value) in {"true", "yes", "1", "detected"}


def _severity_bucket(severity: str) -> str:
    if severity in HIGH_SEVERITY:
        return "high"
    if severity in MODERATE_SEVERITY:
        return "moderate"
    if severity in LOW_SEVERITY:
        return "low"
    return severity


def _priority(
    severity: str,
    obstruction: str,
    fire_or_smoke: bool,
    uncertain: bool,
) -> tuple[str, str]:
    if uncertain:
        return (
            "review",
            "Assessment is uncertain or conflicting, so priority is flagged for human verification.",
        )
    if fire_or_smoke:
        return (
            "high",
            "Fire or smoke indicates a potential hazard that requires urgent assessment.",
        )
    if severity == "high":
        return (
            "high",
            "High severity indicates a potential serious incident, needing urgent assessment.",
        )
    if severity == "moderate" and obstruction in MAJOR_OBSTRUCTION:
        return (
            "medium",
            "Major obstructions require prompt intervention to manage road safety and traffic flow.",
        )
    if severity == "moderate" and obstruction in PARTIAL_OR_NONE:
        return (
            "low",
            "Moderate severity shows a significant incident needing timely assistance.",
        )
    if severity == "low" and not fire_or_smoke:
        return (
            "low",
            "Low severity with no fire or smoke is treated as a lower-urgency incident pending verification.",
        )
    return (
        "review",
        "Priority could not be assigned from the available indicators and needs human verification.",
    )


def _agencies(
    severity: str,
    obstruction: str,
    fire: bool,
    smoke: bool,
    overturned: bool,
) -> tuple[list[str], list[str]]:
    agencies: list[str] = []
    reasons: list[str] = []
    fire_or_smoke = fire or smoke

    pdrm_reasons: list[str] = []
    if severity in {"low", "moderate", "high"}:
        pdrm_reasons.append(f"severity is {severity}")
    if obstruction in MAJOR_OBSTRUCTION:
        pdrm_reasons.append("traffic obstruction is major")
    if overturned:
        pdrm_reasons.append("an overturned vehicle was detected")
    if pdrm_reasons:
        agencies.append("PDRM")
        reasons.append(
            "PDRM: "
            + "; ".join(pdrm_reasons)
            + ". To manage traffic obstruction, secure the accident scene, and support accident investigation."
        )

    bomba_reasons: list[str] = []
    if severity == "high":
        bomba_reasons.append("severity is high")
    if obstruction in MAJOR_OBSTRUCTION:
        bomba_reasons.append("obstruction is major (requires human assessment)")
    if fire_or_smoke:
        bomba_reasons.append("fire or smoke was detected")
    if overturned:
        bomba_reasons.append("an overturned vehicle was detected")
    if bomba_reasons:
        agencies.append("BOMBA")
        reasons.append(
            "BOMBA: "
            + "; ".join(bomba_reasons)
            + ". To provide fire suppression and rescue assistance."
        )

    moh_reasons: list[str] = []
    if severity == "high":
        moh_reasons.append("severity is high")
    if overturned:
        moh_reasons.append("an overturned vehicle was detected")
    if moh_reasons:
        agencies.append("MOH")
        reasons.append(
            "MOH: "
            + "; ".join(moh_reasons)
            + ". To provide medical assessment and assistance for injuries."
        )

    return agencies, reasons


def _report(
    incident: dict,
    camera: dict,
    severity: str,
    obstruction: str,
    fire: bool,
    smoke: bool,
    overturned: bool,
    priority: str,
    agencies: list[str],
    justification: str,
) -> str:
    location = camera.get("location") or incident.get("location") or "unknown"
    camera_id = camera.get("id") or incident.get("camera_id") or "unknown"
    vehicle_types = incident.get("vehicle_types") or []
    types_text = ", ".join(str(item) for item in vehicle_types) if vehicle_types else "unknown"
    agencies_text = ", ".join(agencies) if agencies else "none"
    return "\n".join(
        [
            "INCIDENT REPORT",
            f"Camera: {camera_id}",
            f"Location: {location}",
            f"Time: {incident.get('timestamp', 'unknown')}",
            f"Vehicles involved: {incident.get('vehicle_count', 'unknown')} ({types_text})",
            f"Accident detected: {incident.get('accident_detected', True)}",
            f"Severity: {severity or 'unknown'}",
            f"Obstruction: {obstruction or 'unknown'}",
            f"Fire: {'yes' if fire else 'no'}",
            f"Smoke: {'yes' if smoke else 'no'}",
            f"Overturned vehicle: {'yes' if overturned else 'no'}",
            f"Priority: {priority}",
            f"Recommended agencies: {agencies_text}",
            f"Justification: {justification}",
            "This is a suggestion only. A call taker must confirm, modify, or reject; the system never dispatches.",
        ]
    )


def decision(incident: dict, assessments: dict, camera: dict) -> dict:
    """Assign priority, recommend agencies, and fill a fixed report template."""
    severity_out = assessments.get("severity") or {}
    obstruction_out = assessments.get("obstruction") or {}
    fire_out = assessments.get("fire_smoke") or {}

    severity = _severity_bucket(_norm(severity_out.get("severity") or incident.get("severity")))
    obstruction = _norm(obstruction_out.get("level") or incident.get("obstruction"))
    fire = _as_bool(fire_out.get("fire") if "fire" in fire_out else incident.get("fire"))
    smoke = _as_bool(fire_out.get("smoke") if "smoke" in fire_out else incident.get("smoke"))
    overturned = _as_bool(
        severity_out.get("overturned") if "overturned" in severity_out else incident.get("overturned")
    )
    uncertain = _as_bool(severity_out.get("uncertain"))

    priority, priority_reason = _priority(severity, obstruction, fire or smoke, uncertain)
    agencies, agency_reasons = _agencies(severity, obstruction, fire, smoke, overturned)

    justification_parts = [priority_reason, *agency_reasons]
    if uncertain:
        justification_parts.append("Severity prediction is uncertain and needs human verification.")
    justification = " ".join(justification_parts)

    report = _report(
        incident,
        camera,
        severity,
        obstruction,
        fire,
        smoke,
        overturned,
        priority,
        agencies,
        justification,
    )
    return {
        "priority": priority,
        "agencies": agencies,
        "justification": justification,
        "report": report,
    }
