"""
Inputs: tracks, incident dict, and camera row (lane_polygons may be null).
Outputs: {level, lanes, queue_length, rule}.
TODO: implement
"""


def obstruction(tracks: list[dict], incident: dict, camera: dict) -> dict:
    """Return dummy partial obstruction until lane rules are implemented."""
    _ = tracks, incident, camera
    return {
        "level": "partial",
        "lanes": [],
        "queue_length": 0,
        "rule": "stub",
    }
