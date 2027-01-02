"""
Inputs: 10-second clip_path, the incident dict from accident reasoning and the second of the video where the clip starts.
Outputs: {severity, confidence, uncertain, reason, boxes}.
"""

import cv2
from ultralytics import YOLO

from app.modules.preprocess import read_frames
from app.modules.yolo import box_pixels, device as yolo_device
from app.storage import BEFORE_CRASH, REPO_ROOT

MODEL_PATH = REPO_ROOT / "models" / "severity.pt"
IMAGE_SIZE = 640
FRAME_STEP = 0.5  # seconds between two checked frames

# These values come from the validation images in severity.ipynb
MIN_CONFIDENCE = 0.30  # ignore weaker detections
REVIEW_CONFIDENCE = {"moderate": 0.85, "severe": 0.30}  # below this average, a person must check the result
MIN_FRAMES = 3  # one or two frames are not enough evidence
MIN_OVERLAP = 0.3  # the detection must match the accident location


def _overlap(a, b) -> float:
    """Return the shared area divided by the smaller box."""
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return max(0.0, width) * max(0.0, height) / smaller if smaller > 0 else 0.0


def _frames_after_crash(frames: list[dict], crash_time: float) -> list[dict]:
    """Keep one frame every half second, starting at the crash."""
    kept: list[dict] = []
    for frame in frames:
        if frame["timestamp"] >= crash_time + len(kept) * FRAME_STEP - 0.01:
            kept.append(frame)
    return kept


def _assess(votes: list[dict]) -> dict:
    """Combine the strongest detection of each frame into one result."""
    if len(votes) < MIN_FRAMES:
        return {"severity": None, "confidence": None, "uncertain": True,
                "reason": "Accident visible in too few frames"}

    # Severe needs enough frames of its own, otherwise the result is moderate
    severe = [vote["confidence"] for vote in votes if vote["class"] == "severe"]
    moderate = [vote["confidence"] for vote in votes if vote["class"] == "moderate"]
    level, scores = ("severe", severe) if len(severe) >= MIN_FRAMES else ("moderate", moderate)
    confidence = sum(scores) / len(scores)

    if len(scores) < MIN_FRAMES:
        reason = "Frames disagree"
    elif confidence < REVIEW_CONFIDENCE[level]:
        reason = "Low confidence"
    else:
        reason = "Enough clear evidence"
    return {"severity": level, "confidence": round(confidence, 2),
            "uncertain": reason != "Enough clear evidence", "reason": reason}


def severity(clip_path: str, incident: dict, clip_start: float | None = None) -> dict:
    """Return the severity of the accident, or None when it is not visible in enough frames."""
    timestamp = float(incident["timestamp"])
    crash_time = min(timestamp, BEFORE_CRASH) if clip_start is None else timestamp - clip_start
    frames = _frames_after_crash(read_frames(clip_path), crash_time)
    device = yolo_device()
    model = YOLO(MODEL_PATH)

    votes: list[dict] = []
    for frame in frames:
        # The training images were stretched to 640x640, so the full frame is prepared in the same way
        image = cv2.resize(frame["image"], (IMAGE_SIZE, IMAGE_SIZE))
        # nms=False uses the NMS-free output of YOLO26, which the limits above were set for
        found = model.predict(
            image, imgsz=IMAGE_SIZE, conf=MIN_CONFIDENCE, nms=False, device=device, verbose=False
        )[0].boxes.cpu().numpy()

        matching = []
        for class_id, confidence, xyxyn in zip(
            found.cls.tolist(), found.conf.tolist(), found.xyxyn.tolist()
        ):
            box = box_pixels(xyxyn, frame["width"], frame["height"])
            if _overlap(box, incident["accident_box"]) >= MIN_OVERLAP:
                matching.append(
                    {
                        "class": model.names[int(class_id)].lower(),
                        "confidence": confidence,
                        "box": box,
                        "timestamp": frame["timestamp"],
                    }
                )
        if matching:
            votes.append(max(matching, key=lambda vote: vote["confidence"]))

    return {**_assess(votes), "boxes": votes}