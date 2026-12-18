# Architecture

> Decisions are recorded as ADRs in `research/architecture_decisions.md` (ADR-001…011).
> This document describes the system as built.

## Overview

```
                       ┌──────────────────────────────────────────────┐
   RTSP / file /       │  FastAPI app (roadguard.server.app)          │
   webcam / upload ──▶ │                                              │
                       │  routers: system · cameras · calibration ·   │
                       │  analysis · events · analytics · stream ·    │
                       │  settings · memory                           │
                       └───────┬──────────────────────┬───────────────┘
                               │                      │
                 ┌─────────────▼──────────┐   ┌───────▼──────────────┐
                 │  JobManager (threads)  │   │  Read APIs (SQLite)  │
                 │  AnalysisRunner loop   │   │  events · analytics  │
                 └─────────────┬──────────┘   └───────▲──────────────┘
                               │                      │
     per frame:               │                      │ persists
   ┌──────────────────────────▼──────────────────────┴──────────┐
   │ Pipeline (roadguard.pipeline.runner.AnalysisRunner)         │
   │  1. VideoSource.read()            (File / RTSP / Webcam)    │
   │  2. YoloV8Detector.detect()       (letterbox → ORT → NMS)   │
   │  3. ByteTrack.update()            (Kalman + 2-stage IoU)    │
   │  4. Calibration.bottom_center_world()  (homography → m)     │
   │  5. Trajectory.add()              (median-of-steps speed)   │
   │  6. ConflictEngine.step()         (TTC · PET · risk)        │
   │  7. annotate + evidence ring + callbacks (WS / MJPEG)       │
   └─────────────────────────────────────────────────────────────┘
```

## Components

| Layer | Module | Responsibility |
|---|---|---|
| Detection | `roadguard/detection/` | YOLOv8 ONNX inference, letterbox, pure-numpy NMS, class map |
| Tracking | `roadguard/tracking/` | ByteTrack-style tracker: Kalman filter, high/low-score two-stage association |
| Calibration | `roadguard/calibration/` | 4+-point homography fit (RANSAC), validation residuals, px↔metres |
| Analytics | `roadguard/analytics/` | trajectories, TTC (Hayward), PET (occupancy), risk scoring, conflict engine |
| Pipeline | `roadguard/pipeline/` | frame loop, sources, annotation, evidence writer |
| Persistence | `roadguard/db/` | SQLAlchemy models, SQLite (WAL), session factory |
| API | `roadguard/server/`, `roadguard/routers/` | REST endpoints, WebSocket hubs, job manager, MJPEG |
| Memory | `roadguard/memory/`, `roadguard/routers/memory_api.py` | project_memory parser + consistency checker API |

## Key design decisions (summary of ADRs)

* **ADR-001** onnxruntime + NumPy only — no PyTorch (CPU footprint, sandbox constraints).
* **ADR-002** YOLOv8n ONNX baseline (3.2 M params, ~90 ms/frame CPU); YOLO11n as
  drop-in upgrade path; AGPL provenance documented.
* **ADR-003** own ByteTrack implementation (τ_high 0.5, τ_low 0.1, IoU + Kalman);
  BoT-SORT with ReID as future upgrade.
* **ADR-004** homography from ≥4 coplanar control points, RANSAC, leave-in residuals;
  a 4-point fit is exact by construction → ≥1 checkpoint point required for honest validation.
* **ADR-005** TTC = distance/closing-rate (Hayward), PET = occupancy gap at the
  conflict point (SSAM semantics); both return `null` when not measurable.
* **ADR-006** weighted risk score, per-event confidence = data-quality indicator.
* **ADR-007** SQLite (WAL) single-file persistence; jobs in worker threads with an
  asyncio bridge (no Celery/Redis on purpose).
* **ADR-008** REST + WebSocket (annotated frames) + MJPEG fallback.
* **ADR-009** React + Vite + TS + Recharts with a custom token layer (no component
  framework) implementing the fixed visual identity.
* **ADR-010** evidence = short annotated MP4 clip + thumbnail + trajectory JSON.
* **ADR-011** project-memory subsystem: progress is *checked* against repo/tests/git,
  never trusted from prose.

## Threading model

* Uvicorn event loop serves REST/WS.
* Each analysis job runs in its own worker thread (`JobManager`), publishing frames
  through an asyncio bridge (`_schedule`) — WS/MJPEG viewers never block inference.
* Detector sessions are process-wide singletons (`get_detector()`); concurrent jobs
  share one ORT session (serialised internally).

## Data flow of one conflict event

1. Interaction qualifies (distance ≤ 15 m and closing) → `_Interaction` opens.
2. Per frame: min TTC (collision course only), min separation, max relative speed,
   trajectory samples for both tracks, closest-approach midpoint (`close_pos`).
3. Track ends / goes stale → `_finalise`: PET from zone occupancy over the window;
   candidacy requires at least one surrogate below threshold (TTC ≤ 1.5 s, PET ≤ 5 s,
   or separation ≤ 3 m) **and** ≥3 qualifying frames **and** ≥5 trajectory samples.
4. `score_risk()` → 0–100 + category + confidence + human-readable factors.
5. Runner assigns event id, writes evidence clip + thumb (optional), callback →
   `JobManager` persists `ConflictEvent` + `TrackRecord` rows.
6. Dashboard reads events/series endpoints; drawer shows breakdown + trajectory viz.

## Frontend architecture

* SPA (React Router) with a persistent chrome: collapsible sidebar (5 nav groups),
  top bar (backend health, live job indicator), toast system.
* `api/client.ts` — typed fetch wrapper; `api/hooks.ts` — polling hooks; WS via
  `/api/ws/jobs/{id}`, MJPEG fallback `/api/mjpeg/{id}` (always relative URLs; the
  Vite dev server proxies to the backend).
* Design tokens in `styles/tokens.css`: background `#101820`, accent `#27B6A3`,
  risk colours `#27B77A / #E5A83B / #E45C61` reserved for actual risk states only.
* Charts: Recharts with custom dark tooltips; tabular numerals; monospace telemetry.

## Security & privacy posture

* No outbound network calls at runtime (video, frames and metrics stay on host).
* RTSP credentials accepted but never logged (`RtspSource._mask`).
* Retention purge on startup enforces configured windows (uploads/evidence/events).
* Not multi-tenant: single deployment boundary, local auth out of scope (documented
  limitation, `research/risks_and_limitations.md`).
