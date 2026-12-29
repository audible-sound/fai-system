"""
Inputs: video_path to an uploaded .mp4.
Outputs: frames list of {timestamp, image, width, moving_camera}.
TODO: implement
"""


def preprocess(video_path: str) -> list[dict]:
    """Return dummy timed frames so the pipeline can run before OpenCV is added."""
    _ = video_path
    return [
        {
            "timestamp": 0.0,
            "image": None,
            "width": 640,
            "moving_camera": False,
        }
    ]
