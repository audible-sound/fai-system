import json
from datetime import datetime

def assess_priority(
    detected,
    severity,
    level,
    fire,
    smoke,
    review_flags=(),
    *,
    severity_uncertain=False,
):
    #preserve assessment uncertainties for dispatcher verification
    flags: list[str] = list(review_flags or ())

    if detected is not True:
        flags.append("Accident not established")

    if severity not in ("Moderate", "Severe"):
        flags.append("Severity outside the two-class model")

    if severity_uncertain:
        flags.append("Uncertain severity")

    if level not in ("None", "Partial", "Major"):
        flags.append("Obstruction unavailable")

    for name, value in (("fire", fire), ("smoke", smoke)):
        if type(value) is not bool:
            flags.append(f"Unknown {name} status")

    #remove duplicate review flags
    flags = list(dict.fromkeys(flags))

    priority = None
    reason = "Manual assessment required"

    #an accident must first be established
    if detected is not True:
        return priority, reason, flags

    #evaluate independently supported critical indicators
    critical = []

    if (
        severity == "Severe"
        and not severity_uncertain
        and "Uncertain severity" not in flags
    ):
        critical.append("Severe accident")

    if fire is True:
        critical.append("Fire")

    if smoke is True:
        critical.append("Smoke")

    #critical evidence can support preliminary High priority even when other assessment results require verification
    if critical:
        priority = "High"
        reason = ", ".join(critical)

    #lower priorities require complete assessment evidence
    elif not flags:
        if level == "Major":
            priority = "Medium"
            reason = "Moderate accident with major obstruction"
        else:
            priority = "Low"
            reason = "Moderate accident with no or partial obstruction"

    return priority, reason, flags


def recommend_agencies(detected, severity, level, fire, smoke):
    #Evaluate each trigger independently and separate conditional suggestions
    agencies = {}
    conditional = {}
    if detected is True:

        def add(agency, why):
            agencies.setdefault(agency, []).append(why)

        add("PDRM", "Secure and investigate the accident scene")
        if level == "Major":
            add("PDRM", "Manage major traffic obstruction")
        if severity == "Severe":
            add("BOMBA", "Severe accident may require rescue")
            add("MOH", "Severe accident may involve serious injuries")
        if fire is True:
            add("BOMBA", "Visible fire")
        if smoke is True:
            add("BOMBA", "Visible smoke")
        if level == "Major" and "BOMBA" not in agencies:
            conditional["BOMBA"] = (
                "Must assess rescue needs for major obstruction"
            )
    recommended = [
        {"agency": name, "reason": "; ".join(reasons)}
        for name, reasons in agencies.items()
    ]
    pending = [{"agency": name, "reason": reason} for name, reason in conditional.items()]
    return recommended, pending

def incident_profile(
    event,
    obstruction,
    *,
    severity,
    fire,
    smoke,
    confidence=None,
    review_flags=(),
    severity_uncertain=False,
):
    #use None for unknown indicators, False for known negatives
    scores = confidence or {}
    vehicles = []
    for vehicle in event["vehicles"]:
        label = vehicle.get("label") or vehicle.get("type")
        if not label:
            raise ValueError("Expected a vehicle label or type")
        vehicles.append({**vehicle, "label": label})
    detected = event["detected"]
    severity = "Severe" if severity == "High" else severity
    level = obstruction.get("level")

    if isinstance(level, str):
        level = level.strip().title() or None
    flags_to_review: list[str] = list(review_flags or ())
    for key, reason in (
        ("geometry_review_required", "Verify estimated lane geometry"),
        ("limited_observation", "Insufficient vehicle observations"),
        ("low_demand_warning", "Insufficient traffic demand"),
    ):
        if obstruction.get(key):
            flags_to_review.append(reason)
    if level is None and obstruction.get("justification"):
        flags_to_review.append(obstruction["justification"])
    flags_to_review = list(dict.fromkeys(flags_to_review))

    priority, reason, flags = assess_priority(
        detected, severity, level, fire, smoke, flags_to_review, severity_uncertain=severity_uncertain,
    )
    recommended, conditional = recommend_agencies(
        detected, severity, level, fire, smoke
    )

    lanes = obstruction.get("lanes")
    total = obstruction.get("total_lanes")
    if total is None and isinstance(lanes, dict) and lanes:
        total = len(lanes)
    rule = obstruction.get("rule")
    justification = obstruction.get("justification")
    if isinstance(rule, str) and " " in rule and not justification:
        justification, rule = rule, None
    traffic = {
        **obstruction,
        "level": level,
        "blocked_lanes": obstruction.get("blocked_lanes"),
        "total_lanes": total,
        "lanes": lanes,
        "queue_length": obstruction.get("queue_length"),
        "obstruction_ratio": obstruction.get("obstruction_ratio"),
        "justification": justification,
        "rule": rule,
    }
    profile = {
        "incident_id": event["incident_id"],
        "camera_id": event["camera_id"],
        "location": event["location"],
        "timestamp": event["timestamp"],
        "vehicles": {
            "count": len(vehicles) if vehicles else None,
            "types": [v["label"] for v in vehicles],
            "details": vehicles,
        },
        "accident_detection": {
            "detected": detected,
            "alert": event.get("alert"),
            "confidence": scores.get("accident_detection", scores.get("accident")),
        },
        "severity": {
            "level": severity,
            "confidence": scores.get("severity"),
        },
        "obstruction": traffic,
        "fire_smoke": {
            "fire_detected": fire,
            "fire_confidence": scores.get("fire"),
            "smoke_detected": smoke,
            "smoke_confidence": scores.get("smoke"),
        },
        "decision_support": {
            "priority": priority,
            "priority_reason": reason,
            "recommended_agencies": recommended,
            "conditional_agencies": conditional,
        },
        "verification": {
            "status": "Pending",
            "verified_by": None,
            "verified_at": None,
            "remarks": None,
            "review_flags": flags,
        },
    }

    #reject invalid num values b4 sending response to browser
    json.dumps(profile, allow_nan=False)

    #return report dict for further processing
    return profile

def decision(incident: dict, assessments: dict, camera: dict) -> dict:
    #fuse the existing module outputs into preliminary advice for the API
    severity = assessments.get("severity") or {}
    hazard = assessments.get("fire_smoke") or {}
    road = dict(assessments.get("obstruction") or {})
    level = str(severity.get("severity") or "").strip().title()
    level = {"High": "Severe", "Medium": "Moderate"}.get(level, level or None)
    vehicle_ids = incident.get("involved_vehicles") or []
    types = incident.get("vehicle_types") or []
    count = max(len(vehicle_ids), len(types), incident.get("vehicle_count") or 0)
    vehicles = [
        {"id": vehicle_ids[i] if i < len(vehicle_ids) else None,
         "label": types[i] if i < len(types) else "unknown"}
        for i in range(count)
    ]
    timestamp = incident.get("timestamp")
    if isinstance(timestamp, datetime):
        timestamp = timestamp.isoformat()
    event = {
        "incident_id": incident.get("incident_id"),
        "camera_id": camera.get("id") or incident.get("camera_id"),
        "location": camera.get("location") or incident.get("location"),
        "timestamp": timestamp, "detected": incident.get("accident_detected"),
        "vehicles": vehicles, "alert": incident.get("alert"),
    }
    flags = list(incident.get("review_flags") or [])
    for out, key, reason in (
        (severity, "uncertain", "Uncertain severity"),
        (hazard, "uncertain", "Uncertain fire or smoke assessment"),
    ):
        if out.get(key):
            flags.append(reason)
    profile = incident_profile(
        event,
        road,
        severity=level,
        fire=hazard.get("fire"),
        smoke=hazard.get("smoke"),
        review_flags=flags,
        severity_uncertain=severity.get("uncertain", True) is not False,
        confidence={
            "accident_detection": incident.get("alert_score"),
            "severity": severity.get("confidence"),
            "fire": hazard.get("fire_confidence"),
            "smoke": hazard.get("smoke_confidence"),
        },
    )
    profile["fire_smoke"]["confidence"] = hazard.get("confidence")
    road = profile["obstruction"]
    json.dumps(profile, allow_nan=False)
    support = profile["decision_support"]
    priority = (support["priority"] or "Review").lower()
    agencies = [v["agency"] for v in support["recommended_agencies"]]
    reasons = [support["priority_reason"], *profile["verification"]["review_flags"]]
    for group in ("recommended_agencies", "conditional_agencies"):
        for item in support[group]:
            prefix = "Conditional " if group == "conditional_agencies" else ""
            reasons.append(f"{prefix}{item['agency']} — {item['reason']}")
    justification = " | ".join(reasons)

    def show(value):
        return "unknown" if value is None else str(value)

    time_label = "Video offset (s)" if isinstance(timestamp, (int, float)) else "Time"
    report = "\n".join([
        "INCIDENT REPORT",
        f"Camera: {show(event['camera_id'])} · Location: {show(event['location'])}",
        f"{time_label}: {show(timestamp)}",
        f"Accident detected: {show(event['detected'])}",
        f"Estimated vehicles involved: {show(profile['vehicles']['count'])} · {', '.join(str(v['label']) for v in vehicles)}",
        f"Severity: {show(level)}",
        f"Obstruction: {show(road.get('level'))} · Queue: {show(road.get('queue_length'))}",
        f"Blocked lanes: {show(road.get('blocked_lanes'))}",
        f"Total lanes: {show(road.get('total_lanes'))} · Obstruction ratio: {show(road.get('obstruction_ratio'))}",
        f"Rule: {show(road.get('rule'))} · Passage: {show(road.get('passage_evidence'))}",
        f"Evidence: {show(road.get('justification'))}",
        f"Fire: {show(hazard.get('fire'))} · Smoke: {show(hazard.get('smoke'))}",
        f"Priority: {priority} · Recommended agencies: {', '.join(agencies) or 'none'}",
        justification,
        "Pending human verification. No dispatch has been made.",
    ])
    return {"priority": priority, "agencies": agencies, "justification": justification,
            "report": report, "profile": profile}