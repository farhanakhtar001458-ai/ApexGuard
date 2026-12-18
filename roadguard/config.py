"""Central configuration for RoadGuard AI.

All tunables live here (env-overridable via ROADGUARD_* variables, see .env.example).
Risk thresholds are INITIAL engineering values — not scientifically validated boundaries.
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
    # classes the current baseline model can emit (COCO-backed six)
    baseline_classes: tuple[str, ...] = (
        "person", "bicycle", "car", "motorcycle", "bus", "truck",
    )
    # all classes the platform supports end-to-end (require fine-tuned weights)
    supported_classes: tuple[str, ...] = (
        "person", "bicycle", "car", "motorcycle", "bus", "truck",
        "auto_rickshaw", "e_rickshaw",
    )

    # --- tracking (ByteTrack) ---
    track_buf: int = 30            # frames to keep lost tracks
    track_thresh: float = 0.5      # high-score threshold (tau_high, ByteTrack default 0.6 → configurable)
    match_thresh: float = 0.8      # max IoU distance for first association
    min_hits: int = 3              # hits before a track is confirmed
    frame_rate: int = 30           # Kalman process noise scaling (ByteTrack convention)

    # --- calibration ---
    min_calib_points: int = 4
    calib_validation_tolerance_m: float = 1.0  # mean residual tolerated for "valid" status

    # --- analytics ---
    # Initial weights from the project brief; configurable; require validation on labelled data.
    risk_weight_ttc: float = 50.0
    risk_weight_pet: float = 30.0
    risk_weight_distance: float = 10.0
    risk_weight_rel_speed: float = 10.0

    # SSAM-derived INITIAL conflict thresholds (FHWA defaults), configurable.
    ttc_conflict_threshold_s: float = 1.5
    pet_conflict_threshold_s: float = 5.0
    # distance below which an interaction is considered spatially conflicting (metres)
    conflict_distance_threshold_m: float = 15.0
    # minimum evidence to raise an event (anti-false-positive persistence)
    event_min_persistence_frames: int = 3
    event_min_track_len: int = 5        # world-point samples required per track
    # TTC distance/velocity guards (avoid absurd values)
    ttc_max_horizon_s: float = 10.0
    pet_max_horizon_s: float = 8.0
    # radius around the conflict point considered "occupied" for PET (metres).
    # Kept tight: a large zone marks stationary vehicles near the crossing as
    # perpetual occupants, inflating PET=0 false positives (verified on fixture).
    pet_zone_radius_m: float = 2.5
    # separation below which a closing approach counts as a collision course (metres)
    ttc_collision_radius_m: float = 6.0
    # reference relative speed for full distance/rel-speed score components (km/h)
    rel_speed_ref_kmh: float = 100.0

    # risk categories (INITIAL, unvalidated)
    risk_cat_medium_min: float = 40.0
    risk_cat_high_min: float = 70.0

    # speed sanity (m/s) per class family — used for confidence damping, not hard rejection
    speed_plausible_max_mps: float = 55.0  # ~200 km/h absolute ceiling

    # --- pipeline ---
    process_every_n_frames: int = 1
    max_evidence_frames: int = 90
    live_stream_fps: float = 6.0
    jpeg_quality: int = 80

    # --- retention (DPDP-aligned defaults) ---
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
