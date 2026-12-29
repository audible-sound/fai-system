"""
Inputs: 10-second clip_path around the accident.
Outputs: {fire, smoke, confidence}.
TODO: implement
"""


def fire_smoke(clip_path: str) -> dict:
    """Return dummy no-fire / no-smoke until the detector is loaded."""
    _ = clip_path
    return {
        "fire": False,
        "smoke": False,
        "confidence": 0.0,
    }
