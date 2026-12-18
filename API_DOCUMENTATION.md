# API Documentation

Base URL: `/api` (OpenAPI docs at `/docs`, ReDoc at `/redoc`).
All responses are JSON unless noted. Errors: `{"detail": "…"}` with proper HTTP status.

## System

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness + detector/DB status: `{status, version, uptime_s, detector_loaded, db_ok, time}` |
| GET | `/system/metrics` | **Real** OS metrics via psutil: CPU %, memory, disk, DB size, RSS, GPU (null when absent), active jobs, live streams |
| GET | `/system/model` | Weights info: `{loaded, detail, file, classes_supported, classes_available_now, input_size, conf_threshold, iou_threshold, last_infer_ms, note}` |

## Cameras

| Method | Path | Body / notes |
|---|---|---|
| GET | `/cameras` | list |
| POST | `/cameras` | `CameraIn {name*, source_type: file\|rtsp\|webcam, source_uri, location, description, enabled, calibration_profile_id, conf_threshold}` → 201 |
| GET | `/cameras/{id}` | single |
| PUT | `/cameras/{id}` | full `CameraIn` |
| DELETE | `/cameras/{id}` | → 204 |
| POST | `/cameras/{id}/test` | connection probe → `{ok, detail}` (RTSP masked, file existence, webcam index) |

## Calibration

| Method | Path | Notes |
|---|---|---|
| POST | `/calibration/profiles` | `CalibrationProfileIn {name*, camera_id?, points[4..12] {px,py,x,y}, notes, image_width?, image_height?}` → 201, includes validation |
| GET | `/calibration/profiles` | list with validation results |
| GET | `/calibration/profiles/{id}` | single |
| PUT | `/calibration/profiles/{id}/validate` | recompute residuals |
| DELETE | `/calibration/profiles/{id}` | → 204 |
| POST | `/calibration/preview` | fit + validate **without saving** → `{validation, homography}` (Calibration Studio live feedback) |

Validation: RANSAC fit, leave-in residuals per control point.
`status: valid` when mean residual ≤ tolerance (default 1.0 m); a 4-point fit is
exact by construction so `notes` warns that a checkpoint point is required for a
meaningful check.

## Analysis

| Method | Path | Notes |
|---|---|---|
| POST | `/videos/upload` | multipart `file`; validates extension/size; probes frames/fps/duration → `{path, filename, frames, fps, width, height, duration_s}` |
| POST | `/analysis/jobs` | `{camera_id?, video_path?, label?, config?}` — one of camera/video required; config: `{annotate, save_evidence, calibration_profile_id, conf_threshold, risk_weights, ttc_threshold_s, pet_threshold_s}` → 201 |
| GET | `/analysis/jobs` | list, newest first |
| GET | `/analysis/jobs/{id}` | progress/status: `{status, progress, frames_done, frames_total, detections_total, tracks_total, events_total, fps_processing, error, …}` |
| POST | `/analysis/jobs/{id}/cancel` | cooperative cancel |
| GET | `/analysis/jobs/{id}/events` | events produced by this run |
| GET | `/analysis/jobs/{id}/tracks` | completed track records (class, samples, speeds) |
| GET | `/analysis/jobs/{id}/frame` | latest annotated frame as `image/jpeg` |
| GET | `/analysis/live-jobs` | currently running jobs (dashboard indicator) |

## Events

| Method | Path | Notes |
|---|---|---|
| GET | `/events` | filters: `page, page_size, risk, status, days, camera_id, cls, sort(started_at\|risk\|ttc), order` → `{items, total, page, page_size}` |
| GET | `/events/{id}` | detail incl. risk breakdown, factors, explanation, trajectory |
| PATCH | `/events/{id}/status` | `{status: open\|reviewed\|dismissed}` |
| GET | `/events/{id}/evidence` | annotated MP4 clip (`video/mp4`) |
| GET | `/events/{id}/thumb` | JPEG thumbnail |
| GET | `/export/events.csv` | CSV export of filtered events |

Event risk object: `{total 0–100, category LOW\|MEDIUM\|HIGH, ttc_points, pet_points,
distance_points, rel_speed_points, weights, confidence, factors[]}`.
`confidence` is a **data-quality** indicator, not a crash probability.

## Analytics

| Method | Path | Notes |
|---|---|---|
| GET | `/analytics/summary?days=N` | totals, per-category counts, avg risk, min TTC/PET observed, active cameras |
| GET | `/analytics/overview` | per-camera + per-hour + recent-highlights aggregates |
| GET | `/analytics/series?type=…&days=N&camera_id=` | types: `risk_trend, hourly, class_dist, speed_dist, ttc_dist, pet_dist, camera_compare` → `{series, unit, points: [{bucket, value}]}` |

Empty periods are **omitted**, never zero-filled — absent data stays absent.

## Streaming

| Endpoint | Type | Notes |
|---|---|---|
| WS | `/api/ws/jobs/{job_id}` | frames: `{type: "frame", jpeg_b64, seq, t, tracks, events, stats}`; `{type: "end", reason}` |
| WS | `/api/ws/system` | periodic system stats + live job list |
| GET | `/api/mjpeg/{job_id}` | `multipart/x-mixed-replace` MJPEG fallback for browsers without WS |

## Settings

| Method | Path | Notes |
|---|---|---|
| GET | `/settings` | current values incl. risk weights, thresholds, retention, model status |
| PUT | `/settings` | partial update `{risk_weights, ttc_threshold_s, pet_threshold_s, risk_categories, det_conf_threshold, det_iou_threshold, upload_retention_days, evidence_retention_days, events_retention_days}` — applies immediately |

## Project memory

| Method | Path | Notes |
|---|---|---|
| GET | `/memory/overview` | parsed progress tracker + claimed phase/session |
| GET | `/memory/consistency` | 8-check consistency report (docs, memory files, verified artifacts, git, test evidence, claim vs tracker, model weights, frontend build) |
| GET | `/memory/files` | list of `project_memory/*.md` |
| GET | `/memory/files/{path}` | safe file reader (allow-listed, no traversal) |
| GET | `/memory/session/latest` | latest `SESSION ID:` block |
| GET | `/memory/agents` | parsed `AGENT_ACTIVITY.md` rows |

## Error conventions

* `400` business rule violations (e.g. bad source), `404` unknown ids,
  `422` schema validation (FastAPI default), `409` conflicts where applicable.
* Pipeline errors never crash the server: job status becomes `failed` with `error` text.
