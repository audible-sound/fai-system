from collections import defaultdict

from ultralytics import YOLO

from app.modules.yolo import box_pixels, device as yolo_device, predict_boxes
from app.storage import REPO_ROOT

MODEL_PATH = REPO_ROOT / "models" / "crash_detector.pt"

# Same settings as in training, because the accident classifier learned from these scores
IMAGE_SIZE = 640
MIN_CONFIDENCE = 0.05
MIN_COVERED = 0.5  # a crash box belongs to a vehicle if it covers at least half of it


def share_inside(box: list[float], crash_box: list[float]) -> float:
    """Return the share of a vehicle box that lies inside the crash box."""
    x1, y1, x2, y2 = box
    width = min(x2, crash_box[2]) - max(x1, crash_box[0])
    height = min(y2, crash_box[3]) - max(y1, crash_box[1])
    return max(width, 0.0) * max(height, 0.0) / ((x2 - x1) * (y2 - y1))


def crash_detect(frames: list[dict], tracks: list[dict]) -> list[dict]:
    """Find crash boxes in every frame and give their scores to the vehicles they cover."""
    device = yolo_device()
    model = YOLO(MODEL_PATH)
    vehicles = defaultdict(list)
    for track in tracks:
        vehicles[track["frame"]].append(track)

    scores: list[dict] = []
    for index, frame in enumerate(frames):
        found = predict_boxes(
            model, frame["image"], imgsz=IMAGE_SIZE, conf=MIN_CONFIDENCE, device=device
        )
        width, height = frame["width"], frame["height"]

        # Keep the highest score for each vehicle, and for the boxes without a vehicle (None)
        best: dict[int | None, dict] = {}
        for confidence, xyxyn in zip(found.conf.tolist(), found.xyxyn.tolist()):
            crash_box = box_pixels(xyxyn, width, height)
            covered = [
                vehicle["id"]
                for vehicle in vehicles[index]
                if share_inside(vehicle["box"], crash_box) >= MIN_COVERED
            ]
            for track_id in covered or [None]:
                if track_id not in best or confidence > best[track_id]["score"]:
                    best[track_id] = {
                        "track_id": track_id,
                        "score": confidence,
                        "timestamp": frame["timestamp"],
                        "frame": index,
                        "box": crash_box,
                    }
        scores.extend(best.values())
    return scores
