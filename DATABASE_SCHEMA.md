# Database Schema

SQLite (WAL mode) at `data/roadguard.db` (path configurable via `ROADGUARD_DB_PATH`).
Managed by SQLAlchemy models in `roadguard/db/models.py`; schema is created on app
startup (`init_db()` → `Base.metadata.create_all`).

## Entity-relationship overview

```
cameras ──< conflict_events >── analysis_jobs
   │              │                   │
   │              └──< track_records >┘ (job_id, camera_id)
   │
calibration_profiles (camera_id → cameras)
settings (key/value JSON)
```

## Tables

### `cameras`
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| name | VARCHAR(120) | |
| source_type | VARCHAR(16) | `file` \| `rtsp` \| `webcam` |
| source_uri | TEXT | rtsp://…, absolute path, or device index |
| location, description | TEXT | |
| calibration_profile_id | FK → calibration_profiles, nullable | binding for metric jobs |
| enabled | BOOLEAN | |
| conf_threshold | FLOAT, nullable | per-camera override |
| status | VARCHAR(16) | `unknown/online/offline/error` (runtime) |
| status_detail | TEXT | last test result |
| last_seen | DATETIME, nullable | |
| created_at / updated_at | DATETIME | |

### `calibration_profiles`
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| name | VARCHAR(120) | |
| camera_id | FK → cameras, nullable | |
| points_json | JSON | `[{px, py, x, y}]` ≥4 points (control points in px + metres) |
| homography_json | JSON | cached 3×3 H (px → world) |
| validation_json | JSON | `{status, mean_residual_m, max_residual_m, residuals_m, notes}` |
| image_width / image_height | INT, nullable | reference frame size |
| notes | TEXT | |
| created_at / updated_at | DATETIME | |

### `analysis_jobs`
| Column | Type | Notes |
|---|---|---|
| id | VARCHAR(32) PK | uuid hex[:32] |
| camera_id | FK → cameras, nullable | SET NULL on delete |
| source | TEXT | resolved source description |
| source_kind | VARCHAR(16) | file/rtsp/webcam |
| label | VARCHAR(255) | user-facing label |
| status | VARCHAR(16) index | queued → running → completed/failed/cancelled |
| progress | FLOAT | 0..1 |
| frames_total / frames_done | INT | |
| fps_processing | FLOAT, nullable | measured processing rate |
| detections_total / tracks_total / events_total | INT | |
| error | TEXT | failure detail (honest, never swallowed) |
| config_json | JSON | annotate, save_evidence, thresholds… |
| result_json | JSON, nullable | final stats |
| created_at / started_at / finished_at | DATETIME | |

### `conflict_events`
| Column | Type | Notes |
|---|---|---|
| id | VARCHAR(32) PK | uuid hex[:16] |
| camera_id | FK → cameras, nullable | SET NULL |
| job_id | FK → analysis_jobs, nullable | SET NULL |
| started_at / ended_at | DATETIME index | interaction window (stream time) |
| frame_start / frame_end | INT | |
| tracks_json | JSON | `[{track_id, cls, role, …}]` involved users |
| metrics_json | JSON | `{min_ttc_s, min_pet_s, min_distance_m, max_rel_speed_kmh}` — null = not measurable |
| risk_json | JSON | full `RiskBreakdown`: total, category, per-component points, weights, confidence, factors |
| trajectory_json | JSON | per-track `[(t, x, y, px, py), …]` for replay/viz |
| explanation_json | JSON | human-readable risk factors + caveats |
| status | VARCHAR(16) | `open` \| `reviewed` \| `dismissed` |
| evidence_path / evidence_thumb | TEXT, nullable | annotated clip + thumbnail on disk (`data/evidence/`) |
| created_at | DATETIME | index used by analytics windows |

### `track_records`
Completed-track summaries — the basis for classification and speed analytics.

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| job_id | FK → analysis_jobs, nullable | CASCADE |
| camera_id | FK → cameras, nullable | SET NULL |
| track_id | INT | tracker id (unique per run) |
| cls | VARCHAR(32) index | COCO class of the track |
| t_start / t_end | FLOAT | seconds from stream start |
| samples | INT | trajectory observations |
| median_speed_kmh / max_speed_kmh | FLOAT, nullable | median-of-step-speeds (research §5.2) |
| created_at | DATETIME | |

### `settings`
| Column | Type | Notes |
|---|---|---|
| key | VARCHAR(64) PK | e.g. `risk`, `detection`, `retention` |
| value_json | JSON | stored knobs (weights, thresholds, retention windows) |
| updated_at | DATETIME | auto-updated |

## Conventions & notes

* **No data leaves SQLite**: single-file, WAL for concurrent readers during writes.
* JSON columns keep the schema flexible; canonical parsing/validation lives in
  `roadguard/schemas.py` (Pydantic), so DB rows and API payloads never diverge.
* Analytics filters run in Python over JSON fields where SQLite JSON support would
  be fragile — acceptable at expected volumes (documented limitation).
* Retention purge (`purge_retention()` at startup) deletes rows/files older than the
  configured windows for uploads, evidence and events (DPDP purpose limitation).
* Test runs use a separate file (`data/test_roadguard.db`, see `tests/conftest.py`)
  so tests never mutate runtime data.
