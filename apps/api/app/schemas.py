from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class CameraOut(BaseModel):
    id: str
    location: str


class VideoOut(BaseModel):
    id: int
    camera_id: str
    location: str | None = None
    path: str
    status: str
    stage: str | None = None
    moving_camera: bool = False


class IncidentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    video_id: int | None = None
    camera_id: str | None = None
    location: str | None = None
    timestamp: datetime | None = None
    vehicle_count: int | None = None
    vehicle_types: list[str] | None = None
    accident_detected: bool | None = None
    severity: str | None = None
    obstruction: str | None = None
    fire: bool | None = None
    smoke: bool | None = None
    overturned: bool | None = None
    confidence: dict[str, Any] | None = None
    module_outputs: dict[str, Any] | None = None
    clip_path: str | None = None
    priority: str | None = None
    agencies: list[str] | None = None
    justification: str | None = None
    report: str | None = None
    verification_status: str = "pending"
    note: str | None = None
    ai_priority: str | None = None
    ai_agencies: list[str] | None = None


class VerifyIn(BaseModel):
    decision: Literal["confirm", "reject", "modify"]
    notes: str | None = None
    priority: str | None = None
    agencies: list[str] | None = None
    justification: str | None = None
    report: str | None = None


class VerifyOut(BaseModel):
    id: int
    incident_id: int
    decision: str
    notes: str | None = None
    created_at: datetime
    incident: IncidentOut


class HealthOut(BaseModel):
    status: str
    database: str = Field(description="ok when PostgreSQL accepts a connection")
