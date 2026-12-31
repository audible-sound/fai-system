from math import isfinite
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from app import db, storage
from app.modules import (
    accident,
    crash_detect,
    decision,
    detect_track,
    fire_smoke,
    obstruction,
    preprocess,
    severity,
)


def _incident_timestamp(value) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if value is None:
        return datetime.now(timezone.utc)
    if isinstance(value, (int, float)):
        return datetime.now(timezone.utc)
    return datetime.now(timezone.utc)


def run_pipeline(video_id: int) -> None:
    video = db.get_video(video_id)
    if video is None:
        return

    db.set_video_status(video_id, "processing")
    db.set_video_stage(video_id, "preparing")
    camera = db.get_camera(video["camera_id"]) or {"id": video["camera_id"]}
    video_path = storage.resolve_stored_path(video["path"])

    frames = preprocess.preprocess(str(video_path))
    moving_camera = any(bool(frame.get("moving_camera")) for frame in frames)
    db.set_video_status(video_id, "processing", moving_camera=moving_camera)

    db.set_video_stage(video_id, "tracking")
    tracks = detect_track.detect_track(frames)
    db.set_video_stage(video_id, "checking")
    crash_scores = crash_detect.crash_detect(frames, tracks)
    alerts = accident.accident(tracks, crash_scores)

    db.set_video_stage(video_id, "assessing")
    open_incidents: list[dict] = []
    for alert in alerts:
        incident = accident.reason(alert, open_incidents)
        if incident is None:
            continue

        # The detector supplies seconds since the beginning of the video.
        offset = incident["timestamp"]
        if (
            isinstance(offset, bool)
            or not isinstance(offset, (int, float))
            or not isfinite(offset)
            or offset < 0
        ):
            raise ValueError(
                "Expected a finite, non-negative accident time in seconds."
            )
        clip, clip_start = storage.save_clip(video_path, float(offset))
        clip_path = str(clip)

        with ThreadPoolExecutor(max_workers=3) as pool:
            severity_future = pool.submit(severity.severity, clip_path, incident)
            obstruction_future = pool.submit(
                obstruction.obstruction,
                tracks,
                incident,
                camera,
                frames=frames,
                moving_camera=moving_camera,
            )
            fire_future = pool.submit(fire_smoke.fire_smoke, clip_path)
            assessments = {
                "severity": severity_future.result(),
                "obstruction": obstruction_future.result(),
                "fire_smoke": fire_future.result(),
            }

        summary = {
            "camera_id": video["camera_id"],
            "location": camera.get("location"),
            "severity": assessments["severity"].get("severity"),
            "obstruction": assessments["obstruction"].get("level"),
            "fire": assessments["fire_smoke"].get("fire"),
            "smoke": assessments["fire_smoke"].get("smoke"),
            "overturned": assessments["severity"].get("overturned"),
        }
        decided = decision.decision(
            {
                **incident,
                **summary,
                "alert": alert,
                "accident_detected": incident.get("accident_detected", True),
            },
            assessments,
            camera,
        )

        #keep detector candidates separate from confirmed vehicle involvement
        vehicles = decided["profile"]["vehicles"]
        vehicles["candidate_count"] = incident.get("vehicle_count")
        vehicles["involvement_confirmed"] = alert.get("involvement_confirmed") is True

        created = db.create_incident(
            {
                "video_id": video_id,
                **summary,
                "timestamp": _incident_timestamp(incident.get("timestamp")),
                "vehicle_count": vehicles["count"],
                "vehicle_types": incident.get("vehicle_types"),
                "accident_detected": incident.get("accident_detected", True),
                "confidence": {
                    "severity": assessments["severity"].get("confidence"),
                    "fire_smoke": assessments["fire_smoke"].get("confidence"),
                    "alert": incident.get("alert_score"),
                },
                "module_outputs": {
                    "incident_profile": decided["profile"],
                    "alert": alert,
                    "incident": incident,
                    "clip_start": clip_start,
                    "severity": assessments["severity"],
                    "obstruction": assessments["obstruction"],
                    "fire_smoke": assessments["fire_smoke"],
                },
                "clip_path": storage.as_stored_path(clip),
                "priority": decided["priority"],
                "agencies": decided["agencies"],
                "justification": decided["justification"],
                "report": decided["report"],
                "verification_status": "pending",
            }
        )
        open_incidents.append(created)

    db.set_video_stage(video_id, "done")
    db.set_video_status(video_id, "completed", moving_camera=moving_camera)
