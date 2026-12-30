"""
Inputs: video_path to an uploaded .mp4.
Outputs: frames list of {timestamp, image, width, height, moving_camera}.

image is a BGR picture of at most 960 pixels on its longest side.
width and height are the size of the original video, so boxes can be converted back.
"""

import cv2
import numpy as np

STEP = 0.115  # shortest time between two kept frames in seconds, same as in training
MAX_SIDE = 960  # the vehicle tracker works at this size, so larger frames only use more memory

# Moving camera check: on a fixed camera, most of the background stays in the same place
CHECK_EVERY = 1.0  # seconds between two compared frames
CHECK_WIDTH = 320  # compare small frames, which is faster and ignores tiny details
STILL_PIXELS = 1.0  # a point that moved less than this is still
MIN_POINTS = 20  # frames with fewer points are too dark or empty to compare
MIN_STILL_SHARE = 0.3  # the view moved if fewer points than this are still
MIN_MOVING_SHARE = 0.5  # the camera is moving if the view moved in at least this share of the checks


def _shrink(image: np.ndarray, size: int) -> np.ndarray:
    """Make the longest side at most this size, without changing the shape."""
    height, width = image.shape[:2]
    scale = size / max(height, width)
    if scale >= 1:
        return image
    return cv2.resize(image, (round(width * scale), round(height * scale)))


def _still_share(before: np.ndarray, after: np.ndarray) -> float | None:
    """Return the share of points that stayed in place, or None if there are too few points."""
    points = cv2.goodFeaturesToTrack(before, maxCorners=200, qualityLevel=0.01, minDistance=8)
    if points is None or len(points) < MIN_POINTS:
        return None
    moved, found, _ = cv2.calcOpticalFlowPyrLK(before, after, points, None)
    distance = np.linalg.norm((moved - points).reshape(-1, 2), axis=1)
    return float(((found.ravel() == 1) & (distance < STILL_PIXELS)).mean())


def _is_moving_camera(frames: list[dict]) -> bool:
    """Give one answer for the whole video, so a single shaky frame does not count."""
    shares = []
    before, last = None, 0.0
    for frame in frames:
        if before is not None and frame["timestamp"] - last < CHECK_EVERY:
            continue
        after = cv2.cvtColor(_shrink(frame["image"], CHECK_WIDTH), cv2.COLOR_BGR2GRAY)
        if before is not None:
            share = _still_share(before, after)
            if share is not None:
                shares.append(share)
        before, last = after, frame["timestamp"]
    if not shares:
        return False
    return float(np.mean(np.array(shares) < MIN_STILL_SHARE)) >= MIN_MOVING_SHARE


def preprocess(video_path: str) -> list[dict]:
    """Read about 8 frames a second from the video. Raise ValueError if it cannot be read."""
    cap = cv2.VideoCapture(video_path)
    frames: list[dict] = []
    last = -1.0
    try:
        while cap.grab():
            timestamp = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
            if timestamp - last < STEP:
                continue
            ok, image = cap.retrieve()
            if not ok:
                continue
            last = timestamp
            height, width = image.shape[:2]
            frames.append(
                {
                    "timestamp": round(timestamp, 4),
                    "image": _shrink(image, MAX_SIDE),
                    "width": width,
                    "height": height,
                }
            )
    finally:
        cap.release()
    if not frames:
        raise ValueError(f"Could not read any frames from {video_path}")

    moving_camera = _is_moving_camera(frames)
    for frame in frames:
        frame["moving_camera"] = moving_camera
    return frames
