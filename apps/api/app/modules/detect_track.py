from ultralytics import YOLO

from app.modules.yolo import box_pixels, device as yolo_device
from app.storage import REPO_ROOT

MODEL_PATH = REPO_ROOT / "models" / "yolo26n.pt"

# Same settings as in training, because the accident classifier learned from these tracks
IMAGE_SIZE = 960
MIN_CONFIDENCE = 0.1
TRACKER = "fasttrack.yaml"
ROAD_USERS = [0, 1, 2, 3, 5, 7]  # person, bicycle, car, motorcycle, bus and truck


def detect_track(frames: list[dict]) -> list[dict]:
    """Find the road users in every frame and give each one an ID."""
    device = yolo_device()
    model = YOLO(MODEL_PATH)  # a new model for each video, so IDs never mix between uploads
    tracks: list[dict] = []
    for index, frame in enumerate(frames):
        found = model.track(
            frame["image"],
            persist=True,
            tracker=TRACKER,
            imgsz=IMAGE_SIZE,
            conf=MIN_CONFIDENCE,
            classes=ROAD_USERS,
            device=device,
            verbose=False,
        )[0].boxes.cpu().numpy()
        if found.id is None:
            continue
        width, height = frame["width"], frame["height"]
        for track_id, class_id, confidence, xyxyn in zip(
            found.id, found.cls, found.conf, found.xyxyn.tolist()
        ):
            tracks.append(
                {
                    "id": int(track_id),
                    "class": model.names[int(class_id)],
                    "confidence": float(confidence),
                    "box": box_pixels(xyxyn, width, height),
                    "timestamp": frame["timestamp"],
                    "frame": index,
                    "frame_width": width,
                }
            )
    return tracks
