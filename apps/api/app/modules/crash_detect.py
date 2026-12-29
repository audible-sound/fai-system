"""
Inputs: frames and tracks from detect_track.
Outputs: per-track crash scores {track_id, score, timestamp}.
TODO: implement
"""


def crash_detect(frames: list[dict], tracks: list[dict]) -> list[dict]:
    """Return a dummy crash score for each track."""
    _ = frames
    return [
        {
            "track_id": track["id"],
            "score": 0.85,
            "timestamp": track["timestamp"],
        }
        for track in tracks
    ]
