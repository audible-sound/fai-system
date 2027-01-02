"""
Inputs: tracks from detect_track and crash scores from crash_detect.
Outputs: alerts; reasoning returns None for aftermath or a new incident dict.

An alert is {track_id, score, timestamp, box, class, vehicles}.
track_id and class are None for a backup alert, where no vehicle was tracked at the crash box.
"""

import json

import numpy as np
import pandas as pd
from xgboost import XGBClassifier

from app.modules.crash_detect import MIN_COVERED, share_inside
from app.storage import REPO_ROOT

MODEL_PATH = REPO_ROOT / "models" / "accident_classifier.json"
RULES_PATH = REPO_ROOT / "models" / "alert_rules.json"

VEHICLES = ["car", "motorcycle", "bus", "truck"]
TYPE_ID = {"person": 0, "bicycle": 1, "car": 2, "motorcycle": 3, "bus": 5, "truck": 7}

# Later alerts are the aftermath of an earlier incident if they are close to it
SAME_EVENT = 5.0  # seconds since the last alert of the incident, anywhere in the picture
SAME_PLACE = 30.0  # seconds since its first alert, if the boxes touch


# The two feature functions are copied from accident_classifier.ipynb in fai-models.
# Keep them the same as the notebook, or the classifier scores will be wrong.
def _motion_features(track: pd.DataFrame) -> pd.DataFrame:
    """Describe how one vehicle moves, using only its last second."""
    # Speeds are measured in box heights per second, so near and far vehicles can be compared
    time = track["time"].to_numpy()
    centre = np.c_[track["x1"] + track["x2"], track["y1"] + track["y2"]] / 2
    height = (track["y2"] - track["y1"]).to_numpy()
    shape = np.log((track["x2"] - track["x1"]).to_numpy() / height)
    crash_score = track["crash_score"].to_numpy()
    rows = []
    for i in range(len(track)):
        start, middle = np.searchsorted(time, [time[i] - 1.001, time[i] - 0.501])
        new = (centre[i] - centre[middle]) / (time[i] - time[middle]) if i > middle else np.full(2, np.nan)
        old = (centre[middle] - centre[start]) / (time[middle] - time[start]) if middle > start else np.full(2, np.nan)
        speed, old_speed = np.hypot(*new) / height[i], np.hypot(*old) / height[i]
        turn = abs(np.degrees(np.arctan2(new[0] * old[1] - new[1] * old[0], new @ old)))
        moved = np.flatnonzero(np.hypot(*(centre[start:i + 1] - centre[i]).T) > 0.1 * height[i])
        still_from = start + moved[-1] + 1 if len(moved) else start
        rows.append([*new, speed, (old_speed - speed) / max(time[i] - time[start], 0.1) * 2,
                     0 if min(speed, old_speed) < 0.2 else turn, time[i] - time[still_from],
                     np.ptp(shape[start:i + 1]), crash_score[start:i + 1].mean(), min(time[i] - time[0], 2)])
    names = ["vx", "vy", "speed", "deceleration", "heading_change", "stopped_time", "shape_change", "crash_score", "track_age"]
    return track.assign(**dict(zip(names, np.array(rows).T)))


def _neighbour_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Compare each road user with the others in the same frame."""
    n = len(frame)
    if n == 1:
        return frame.assign(density=1, overlap=0.0, nearest_distance=10.0, closing_speed=0.0, relative_speed=0.0)
    x1, y1, x2, y2 = frame[["x1", "y1", "x2", "y2"]].to_numpy().T
    height, area = y2 - y1, (x2 - x1) * (y2 - y1)
    shared = (np.minimum.outer(x2, x2) - np.maximum.outer(x1, x1)).clip(0) * (np.minimum.outer(y2, y2) - np.maximum.outer(y1, y1)).clip(0)
    iou = shared / (np.add.outer(area, area) - shared)
    np.fill_diagonal(iou, 0)
    centre, velocity = np.c_[x1 + x2, y1 + y2] / 2, frame[["vx", "vy"]].to_numpy()
    offset = centre[None] - centre[:, None]
    distance = np.hypot(offset[..., 0], offset[..., 1])
    np.fill_diagonal(distance, np.inf)
    row, near = np.arange(n), distance.argmin(1)
    gap = distance[row, near]
    approach = -((velocity[near] - velocity) * offset[row, near]).sum(1) / gap.clip(1)
    speed = frame["speed"].to_numpy()
    close = (distance < 5 * height[:, None]) & frame["type"].isin(VEHICLES).to_numpy() & ~np.isnan(speed)
    relative = [speed[i] - np.median(speed[close[i]]) if close[i].any() else 0 for i in row]
    return frame.assign(density=n, overlap=iou.max(1), nearest_distance=(gap / height).clip(max=10),
                        closing_speed=approach / height, relative_speed=relative)


def _build_features(tracks: list[dict], crash_scores: list[dict]) -> pd.DataFrame:
    """Return one row per tracked road user and frame, with the features of the classifier."""
    score_of = {(item["frame"], item["track_id"]): item["score"] for item in crash_scores}
    rows = []
    for track in tracks:
        # Use pixels of a 640-wide frame, so distances are the same for every video size
        x1, y1, x2, y2 = (value * 640 / track["frame_width"] for value in track["box"])
        rows.append(
            {
                "track": track["id"],
                "frame": track["frame"],
                "time": track["timestamp"],
                "type": track["class"],
                "type_id": TYPE_ID[track["class"]],
                "confidence": track["confidence"],
                "x1": x1,
                "y1": y1,
                "x2": x2,
                "y2": y2,
                "crash_score": score_of.get((track["frame"], track["id"]), 0.0),
                "box_size": np.sqrt((x2 - x1) * (y2 - y1)) / 640,
            }
        )
    data = pd.DataFrame(rows)
    data = pd.concat([_motion_features(track) for _, track in data.groupby("track")])
    return pd.concat([_neighbour_features(frame) for _, frame in data.groupby("frame")])


def _find_alerts(rows: list[tuple], threshold: float, hold_seconds: float) -> list[tuple]:
    """Return the first (frame, time, score) of each run that stays above the threshold long enough.

    rows are the (frame, time, score) of one vehicle. A missing frame ends the run.
    """
    alerts = []
    started = last_frame = None
    raised = False
    for frame, time, score in sorted(rows):
        if score <= threshold:
            started = None
            continue
        if started is None or frame != last_frame + 1:
            started, raised = time, False
        last_frame = frame
        if not raised and time - started >= hold_seconds - 0.001:
            alerts.append((frame, time, score))
            raised = True
    return alerts


def accident(tracks: list[dict], crash_scores: list[dict]) -> list[dict]:
    """Raise vehicle alerts from the classifier, and backup alerts from boxes without a vehicle."""
    rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    crash_boxes = {(item["frame"], item["track_id"]): item["box"] for item in crash_scores}
    alerts = []

    if tracks:
        features = _build_features(tracks, crash_scores)
        classifier = XGBClassifier()
        classifier.load_model(MODEL_PATH)
        features["score"] = classifier.predict_proba(features[rules["features"]])[:, 1]
        by_frame: dict[int, dict[int, dict]] = {}
        for track in tracks:
            by_frame.setdefault(track["frame"], {})[track["id"]] = track
        for track_id, rows in features.groupby("track"):
            points = list(zip(rows["frame"].tolist(), rows["time"].tolist(), rows["score"].tolist()))
            for frame, time, score in _find_alerts(points, **rules["vehicle_alert"]):
                road_user = by_frame[frame][track_id]
                # The crash box shows the whole accident. Without one, use the box of the vehicle
                box = crash_boxes.get((frame, track_id), road_user["box"])
                vehicles = [
                    {"id": other["id"], "class": other["class"]}
                    for other in by_frame[frame].values()
                    if other["class"] in VEHICLES
                    and (other["id"] == track_id or share_inside(other["box"], box) >= MIN_COVERED)
                ]
                alerts.append(
                    {
                        "track_id": int(track_id),
                        "score": score,
                        "timestamp": time,
                        "box": box,
                        "class": road_user["class"],
                        "vehicles": vehicles,
                    }
                )

    backup = [(item["frame"], item["timestamp"], item["score"]) for item in crash_scores if item["track_id"] is None]
    for frame, time, score in _find_alerts(backup, **rules["backup_alert"]):
        alerts.append(
            {
                "track_id": None,
                "score": score,
                "timestamp": time,
                "box": crash_boxes[(frame, None)],
                "class": None,
                "vehicles": [],
            }
        )
    return sorted(alerts, key=lambda alert: (alert["timestamp"], -alert["score"]))


def _touches(a: list[float], b: list[float]) -> bool:
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def reason(alert: dict, open_incidents: list[dict] | None = None) -> dict | None:
    """Return None when the alert is aftermath; otherwise a new incident dict.

    open_incidents are the saved incidents of this video.
    """
    for saved in open_incidents or []:
        earlier = saved["module_outputs"]["incident"]
        since_first = alert["timestamp"] - earlier["timestamp"]
        since_last = alert["timestamp"] - earlier.get("last_alert", earlier["timestamp"])
        same_place = since_first < SAME_PLACE and _touches(alert["box"], earlier["accident_box"])
        if since_last < SAME_EVENT or same_place:
            earlier["last_alert"] = alert["timestamp"]
            return None

    vehicles = alert["vehicles"]
    incident = {
        "timestamp": alert["timestamp"],
        "accident_detected": True,
        "involved_vehicles": [vehicle["id"] for vehicle in vehicles],
        "accident_box": alert["box"],
        "alert_score": alert["score"],
        "site": alert["box"],
    }
    # Left out for a backup alert, because no vehicle was tracked there and the count is unknown
    if vehicles:
        incident["vehicle_count"] = len(vehicles)
        incident["vehicle_types"] = [vehicle["class"] for vehicle in vehicles]
    return incident
