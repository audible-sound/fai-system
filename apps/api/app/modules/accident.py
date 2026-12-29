"""
Inputs: tracks and per-track crash scores.
Outputs: alerts; reasoning returns None for aftermath or a new incident dict.
TODO: implement
"""


def accident(tracks: list[dict], crash_scores: list[dict]) -> list[dict]:
    """Raise a dummy alert from the first track so the rest of the pipeline can run."""
    if not tracks:
        return []
    track = tracks[0]
    score = 0.0
    for item in crash_scores:
        if item.get("track_id") == track["id"]:
            score = float(item.get("score", 0.0))
            break
    return [
        {
            "track_id": track["id"],
            "score": score,
            "timestamp": track["timestamp"],
            "box": track["box"],
            "class": track["class"],
        }
    ]


def reason(alert: dict, open_incidents: list[dict] | None = None) -> dict | None:
    """Return None when the alert is aftermath; otherwise a new incident dict.
    """
    if open_incidents:
        return None
    return {
        "timestamp": alert.get("timestamp"),
        "vehicle_count": 1,
        "vehicle_types": [alert.get("class", "car")],
        "accident_detected": True,
        "involved_vehicles": [alert.get("track_id")],
        "accident_box": alert.get("box"),
        "alert_score": alert.get("score"),
        "site": alert.get("box"),
    }
