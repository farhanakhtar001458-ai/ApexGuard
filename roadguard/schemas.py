"""Shared data contracts for RoadGuard AI.

Every module and API route exchanges these types. Changing a field here is a
breaking API change — record it in project_memory/API_CHANGELOG.md.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------- enums
class RoadUserClass(str, Enum):
    PERSON = "person"
    BICYCLE = "bicycle"
    CAR = "car"
    MOTORCYCLE = "motorcycle"
    BUS = "bus"
    TRUCK = "truck"
    AUTO_RICKSHAW = "auto_rickshaw"
    E_RICKSHAW = "e_rickshaw"


class RiskCategory(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class CameraStatus(str, Enum):
    UNKNOWN = "unknown"
    ONLINE = "online"
    OFFLINE = "offline"
    ERROR = "error"


class CameraSourceType(str, Enum):
    FILE = "file"          # uploaded / local video file
    RTSP = "rtsp"
    WEBCAM = "webcam"


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class EventStatus(str, Enum):
    OPEN = "open"          # detected, persisted
    REVIEWED = "reviewed"  # acknowledged by operator
    DISMISSED = "dismissed"  # false positive (operator-marked)


class CalibrationStatus(str, Enum):
    DRAFT = "draft"
    VALID = "valid"
    INVALID = "invalid"


# --------------------------------------------------------------------------- detection / tracking
class Detection(BaseModel):
    """Single-frame detector output (image coordinates, pixels)."""
    cls: str
    conf: float = Field(ge=0.0, le=1.0)
    x1: float
    y1: float
    x2: float
    y2: float
    frame_idx: int
    t: float  # seconds from stream start


class TrackPoint(BaseModel):
    """One calibrated observation of a track (road-plane metres + image px)."""
    t: float
    x: float = Field(description="world X (m)")
    y: float = Field(description="world Y (m)")
    px: float = Field(description="image x (px)")
    py: float = Field(description="image y (px)")


class TrackSnapshot(BaseModel):
    """Current state of one tracked road user."""
    track_id: int
    cls: str
    conf: float
    bbox: tuple[float, float, float, float]  # x1,y1,x2,y2 image px
    world: Optional[tuple[float, float]] = None  # centroid in road plane (m)
    velocity: Optional[tuple[float, float]] = None  # m/s in road plane
    speed_kmh: Optional[float] = None
    heading_deg: Optional[float] = None
    age: int = Field(description="frames since creation")
    hits: int = Field(description="confirmed observations")
    confirmed: bool = True
    track_len: int = Field(default=0, description="world points accumulated")


# --------------------------------------------------------------------------- calibration
class CalibPoint(BaseModel):
    """One ground-control point: image pixel + real-world coordinates (m)."""
    px: float
    py: float
    x: float = Field(description="world X (m)")
    y: float = Field(description="world Y (m)")


class CalibrationProfileIn(BaseModel):
    name: str
    camera_id: Optional[int] = None
    points: list[CalibPoint] = Field(min_length=4, max_length=12)
    notes: str = ""
    image_width: Optional[int] = None
    image_height: Optional[int] = None


class CalibrationValidation(BaseModel):
    status: CalibrationStatus
    mean_residual_m: Optional[float] = None
    max_residual_m: Optional[float] = None
    residuals_m: list[float] = []
    notes: str = ""


class CalibrationProfileOut(BaseModel):
    id: int
    name: str
    camera_id: Optional[int]
    status: CalibrationStatus
    points: list[CalibPoint]
    homography: Optional[list[list[float]]] = None  # 3x3 row-major
    validation: CalibrationValidation
    notes: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --------------------------------------------------------------------------- cameras
class CameraIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    source_type: CameraSourceType
    source_uri: str = Field(default="", description="rtsp://…, file path, or webcam index")
    location: str = ""
    description: str = ""
    calibration_profile_id: Optional[int] = None
    enabled: bool = True
    # per-camera processing overrides (None → global settings)
    conf_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class CameraOut(BaseModel):
    id: int
    name: str
    source_type: CameraSourceType
    source_uri: str
    location: str
    description: str
    calibration_profile_id: Optional[int]
    enabled: bool
    conf_threshold: Optional[float]
    status: CameraStatus = CameraStatus.UNKNOWN
    status_detail: str = ""
    last_seen: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CameraTestResult(BaseModel):
    ok: bool
    detail: str
    width: Optional[int] = None
    height: Optional[int] = None
    fps: Optional[float] = None


# --------------------------------------------------------------------------- analysis jobs
class AnalysisConfig(BaseModel):
    """Per-job processing configuration."""
    conf_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    calibration_profile_id: Optional[int] = None
    risk_weights: Optional[dict[str, float]] = None  # {ttc,pet,distance,rel_speed}
    ttc_threshold_s: Optional[float] = None
    pet_threshold_s: Optional[float] = None
    save_evidence: bool = True
    annotate: bool = True


class AnalysisJobCreate(BaseModel):
    camera_id: Optional[int] = None
    video_path: Optional[str] = Field(default=None, description="server-relative upload path")
    config: AnalysisConfig = Field(default_factory=AnalysisConfig)
    label: str = ""


class AnalysisJobOut(BaseModel):
    id: str
    camera_id: Optional[int]
    source: str
    label: str
    status: JobStatus
    progress: float = Field(ge=0.0, le=1.0, description="0..1")
    frames_total: int = 0
    frames_done: int = 0
    fps_processing: Optional[float] = None
    detections_total: int = 0
    tracks_total: int = 0
    events_total: int = 0
    error: str = ""
    created_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    result: Optional[dict[str, Any]] = None

    model_config = {"from_attributes": True}


# --------------------------------------------------------------------------- events / risk
class RiskBreakdown(BaseModel):
    """Interpretable risk score — every contribution is from the configured model."""
    total: float = Field(ge=0.0, le=100.0)
    category: RiskCategory
    ttc_points: float = 0.0
    pet_points: float = 0.0
    distance_points: float = 0.0
    rel_speed_points: float = 0.0
    weights: dict[str, float] = Field(default_factory=dict)
    confidence: float = Field(ge=0.0, le=1.0, description="data-quality confidence, not crash probability")
    factors: list[str] = Field(default_factory=list, description="human-readable contributions")


class EventMetrics(BaseModel):
    min_ttc_s: Optional[float] = Field(default=None, description="null = no collision course / unavailable")
    min_pet_s: Optional[float] = None
    min_distance_m: Optional[float] = None
    max_rel_speed_kmh: Optional[float] = None
    conflict_point: Optional[tuple[float, float]] = None


class EventTrackInfo(BaseModel):
    track_id: int
    cls: str
    role: str = Field(description="e.g. 'primary', 'secondary'")
    samples: int
    speed_kmh_end: Optional[float] = None


class ConflictEventOut(BaseModel):
    id: str
    camera_id: Optional[int]
    job_id: Optional[str]
    started_at: datetime
    ended_at: Optional[datetime]
    tracks: list[EventTrackInfo]
    metrics: EventMetrics
    risk: RiskBreakdown
    status: EventStatus
    evidence_available: bool = False
    frame_start: int = 0
    frame_end: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


class EventTrajectoryPoint(BaseModel):
    track_id: int
    t: float
    x: float
    y: float
    px: float
    py: float


class ConflictEventDetail(ConflictEventOut):
    trajectory: list[EventTrajectoryPoint] = []
    explanation: list[str] = Field(default_factory=list, description="metric explanations")


class EventListResponse(BaseModel):
    items: list[ConflictEventOut]
    total: int
    page: int
    page_size: int


# --------------------------------------------------------------------------- analytics
class AnalyticsSummary(BaseModel):
    events_total: int
    events_high: int
    events_medium: int
    events_low: int
    avg_risk: float
    min_ttc_observed: Optional[float]
    min_pet_observed: Optional[float]
    cameras_active: int
    road_users_current: int
    avg_speed_kmh: float
    period_start: Optional[datetime] = None
    period_end: Optional[datetime] = None


class SeriesPoint(BaseModel):
    bucket: str
    value: float


class SeriesResponse(BaseModel):
    series: str
    unit: str
    points: list[SeriesPoint]


# --------------------------------------------------------------------------- system / health
class HealthOut(BaseModel):
    status: str
    version: str
    uptime_s: float
    detector_loaded: bool
    detector_detail: str
    db_ok: bool
    time: datetime


class SystemMetrics(BaseModel):
    """REAL measured values only (psutil / OS interfaces)."""
    cpu_percent: float
    cpu_count: int
    mem_percent: float
    mem_used_gb: float
    mem_total_gb: float
    disk_used_gb: float
    disk_total_gb: float
    process_rss_mb: float
    process_cpu_percent: float
    gpu: Optional[dict[str, Any]] = None  # None when no GPU tooling is available
    db_size_mb: float
    active_jobs: int
    live_streams: int


class SettingsOut(BaseModel):
    risk_weights: dict[str, float]
    ttc_threshold_s: float
    pet_threshold_s: float
    risk_categories: dict[str, float]
    det_conf_threshold: float
    det_iou_threshold: float
    upload_retention_days: int
    evidence_retention_days: int
    events_retention_days: int
    baseline_classes: list[str]
    supported_classes: list[str]
    model_file: str
    model_status: str


class SettingsIn(BaseModel):
    risk_weights: Optional[dict[str, float]] = None
    ttc_threshold_s: Optional[float] = None
    pet_threshold_s: Optional[float] = None
    risk_categories: Optional[dict[str, float]] = None  # {medium_min, high_min}
    det_conf_threshold: Optional[float] = None
    det_iou_threshold: Optional[float] = None
    upload_retention_days: Optional[int] = None
    evidence_retention_days: Optional[int] = None
    events_retention_days: Optional[int] = None


# --------------------------------------------------------------------------- project memory
class ModuleProgress(BaseModel):
    module: str
    agent: str
    status: str  # NOT_STARTED..VERIFIED (see PROGRESS_TRACKER.md)
    pct: int = Field(ge=0, le=100)
    updated: str = ""


class MemoryOverview(BaseModel):
    overall_pct: float
    phase: str
    last_checkpoint: str
    last_session: str
    modules: list[ModuleProgress]
    completed_count: int
    pending_count: int
    open_bugs: int


class ConsistencyReport(BaseModel):
    checked_at: datetime
    ok: bool
    checks: list[dict[str, Any]]
    score: float = Field(ge=0.0, le=1.0, description="fraction of checks passed")
