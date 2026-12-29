"""
Inputs: frames from preprocess.
Outputs: tracks list of {id, class, confidence, box, timestamp}.
TODO: implement
"""


def detect_track(frames: list[dict]) -> list[dict]:
    """Return one dummy car track so later stubs have an identity to score."""
    timestamp = frames[0]["timestamp"] if frames else 0.0
    return [
        {
            "id": 1,
            "class": "car",
            "confidence": 0.9,
            "box": [40, 40, 120, 120],
            "timestamp": timestamp,
        }
    ]
