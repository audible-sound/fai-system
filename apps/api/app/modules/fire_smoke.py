from ultralytics import YOLO

from app.modules.preprocess import read_frames
from app.modules.yolo import box_pixels, device as yolo_device, predict_boxes
from app.storage import REPO_ROOT

MODEL_PATH = REPO_ROOT / "models" / "fire-smoke.pt"
IMAGE_SIZE = 640
MIN_CONFIDENCE = 0.335
MIN_FRAMES = 3  # a class is confirmed when it appears in at least this many sampled frames


def _flag(frame_count: int) -> tuple[bool | None, bool]:
    """Return the class flag."""
    if frame_count >= MIN_FRAMES:
        return True, False
    if frame_count >= 1:
        return None, True
    return False, False


def fire_smoke(clip_path: str) -> dict:
    frames = read_frames(clip_path)
    device = yolo_device()
    model = YOLO(MODEL_PATH)

    boxes: list[dict] = []
    seen = {"fire": set(), "smoke": set()}
    scores = {"fire": 0.0, "smoke": 0.0}

    for index, frame in enumerate(frames):
        found = predict_boxes(
            model, frame["image"], imgsz=IMAGE_SIZE, conf=MIN_CONFIDENCE, device=device
        )
        width, height = frame["width"], frame["height"]
        for class_id, confidence, xyxyn in zip(
            found.cls.tolist(), found.conf.tolist(), found.xyxyn.tolist()
        ):
            name = model.names[int(class_id)]
            if name not in seen:
                continue
            score = float(confidence)
            boxes.append(
                {
                    "class": name,
                    "confidence": score,
                    "box": box_pixels(xyxyn, width, height),
                    "timestamp": frame["timestamp"],
                }
            )
            seen[name].add(index)
            scores[name] = max(scores[name], score)

    fire, fire_uncertain = _flag(len(seen["fire"]))
    smoke, smoke_uncertain = _flag(len(seen["smoke"]))
    return {
        "fire": fire,
        "smoke": smoke,
        "fire_confidence": scores["fire"],
        "smoke_confidence": scores["smoke"],
        "confidence": max(scores["fire"], scores["smoke"]),
        "uncertain": fire_uncertain or smoke_uncertain,
        "boxes": boxes,
    }
