"""
Inputs: 10-second clip_path and the incident dict from accident reasoning.
Outputs: {severity, overturned, confidence, uncertain}.
TODO: implement
"""


def severity(clip_path: str, incident: dict) -> dict:
    """Return dummy moderate severity with no overturned vehicle."""
    _ = clip_path, incident
    return {
        "severity": "moderate",
        "overturned": False,
        "confidence": 0.7,
        "uncertain": False,
    }
