"""Central configuration for RoadGuard AI.

All tunables live here (env-overridable via ROADGUARD_* variables, see .env.example).
Risk thresholds/weights are INITIAL engineering values, not scientifically validated.
"""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ROADGUARD_", env_file=".env", extra="ignore")

    # --- paths ---
    data_dir: Path = REPO_ROOT / "data"
    models_dir: Path = REPO_ROOT / "models"
    uploads_dir: Path = REPO_ROOT / "data" / "uploads"
    evidence_dir: Path = REPO_ROOT / "data" / "evidence"
    db_path: Path = REPO_ROOT / "data" / "roadguard.db"
    # Optional managed PostgreSQL URL (Neon). When unset, SQLite remains the
    # default for local development and the existing test suite.
    database_url: str | None = None
    project_memory_dir: Path = REPO_ROOT / "project_memory"

    # --- server ---
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "*"

    # --- detection ---
    detector_weights: str = "yolov8n.onnx"
    class_map_file: str = "coco_classes.json"
    det_conf_threshold: float = 0.35
    det_iou_threshold: float = 0.45
    det_input_size: int = 640
    # CPU inference tuning; override with ROADGUARD_DET_INTRA_OP_THREADS / ROADGUARD_DET_INTER_OP_THREADS.
    det_intra_op_threads: int = 1
    det_inter_op_threads: int = 1
    opencv_threads: int = 1
    baseline_classes: tuple[str, ...] = (
        "person", "bicycle", "car", "motorcycle", "bus", "truck",
    )
    supported_classes: tuple[str, ...] = (
        "person", "bicycle", "car", "motorcycle", "bus", "truck",
        "auto_rickshaw", "e_rickshaw",
    )

    # --- tracking (ByteTrack) ---
    track_buf: int = 30
    track_thresh: float = 0.5
    match_thresh: float = 0.8
    min_hits: int = 3
    frame_rate: int = 30

    # --- calibration ---
    min_calib_points: int = 4
    calib_validation_tolerance_m: float = 1.0

    # --- analytics ---
    risk_weight_ttc: float = 50.0
    risk_weight_pet: float = 30.0
    risk_weight_distance: float = 10.0
    risk_weight_rel_speed: float = 10.0
    ttc_conflict_threshold_s: float = 1.5
    pet_conflict_threshold_s: float = 5.0
    conflict_distance_threshold_m: float = 15.0
    event_min_persistence_frames: int = 3
    event_min_track_len: int = 5
    ttc_max_horizon_s: float = 10.0
    pet_max_horizon_s: float = 8.0
    pet_zone_radius_m: float = 2.5
    ttc_collision_radius_m: float = 6.0
    rel_speed_ref_kmh: float = 100.0
    risk_cat_medium_min: float = 40.0
    risk_cat_high_min: float = 70.0
    speed_plausible_max_mps: float = 55.0

    # --- pipeline ---
    process_every_n_frames: int = 1
    max_evidence_frames: int = 90
    live_stream_fps: float = 6.0
    jpeg_quality: int = 80

    # --- retention ---
    upload_retention_days: int = 7
    evidence_retention_days: int = 30
    events_retention_days: int = 365

    # --- jobs ---
    max_concurrent_jobs: int = 1
    job_progress_every: int = 5

    # --- logging ---
    log_level: str = "INFO"
    log_json: bool = False


settings = Settings()


def ensure_dirs() -> None:
    """Create runtime directories (idempotent)."""
    for p in (settings.data_dir, settings.uploads_dir, settings.evidence_dir):
        p.mkdir(parents=True, exist_ok=True)
