# Changelog

## [0.5.0] — 2026-12-18 — Hosted deployment preparation (in progress)
### Added
- Optional Neon/PostgreSQL support via `ROADGUARD_DATABASE_URL` and psycopg 3; SQLite remains the default for local development and tests.
- PostgreSQL JSONB/Gin index for event risk payloads.
- Configurable frontend API origin (`VITE_API_BASE_URL`) for Render REST/WebSocket connections.
- Docker image build now fetches and validates the baseline YOLOv8n ONNX weights.
- Isolated deployment branch, Neon project, Render Docker service, and Vercel staging project.
### Notes
- Deployment is not yet verified: Render's Neon secret is not configured and persistent upload/evidence storage is unresolved.


All notable changes to RoadGuard AI. Format loosely follows Keep a Changelog;
versions are milestone-based (pre-1.0).

## [0.4.0] — 2026-12-18 — Documentation, memory & Docker
### Added
- Full documentation set: `README.md`, `AGENTS.md`, `ARCHITECTURE.md`,
  `API_DOCUMENTATION.md`, `DATABASE_SCHEMA.md`, `FEATURES.md`, `WORKFLOW.md`,
  `DEVELOPMENT_LOG.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `TESTING.md`,
  `ROADMAP.md`, `.env.example`.
- `project_memory/` subsystem files matching the parser contract
  (`PROJECT_MEMORY.md`, `PROGRESS_TRACKER.md`, `SESSION_LOG.md`, …).
- Docker: `Dockerfile`, `docker-compose.yml`, `.dockerignore`.

## [0.3.0] — 2026-12-18 — QA suite
### Added
- 70-test pytest suite: detection, tracking, calibration, TTC, PET, risk,
  conflict engine, database, API contracts, pipeline E2E.
- `tests/conftest.py` writes `evaluation/last_test_run.json` from real run counts.
- Isolated test database (`data/test_roadguard.db`).
### Verified
- `68 passed, 2 skipped, 0 failed` (E2E asserts a HIGH-risk event from the
  fixture video with an honest explanation).

## [0.2.0] — 2026-12-18 — Frontend dashboard
### Added
- React + Vite + TS application (`frontend/`), strict type checking, production build.
- 11 pages: Command Center, Live Monitoring, Cameras, Conflict Intelligence,
  Analytics, Calibration Studio, Video Analysis, Event History, System Health,
  Settings, Project Memory.
- WebSocket frame streaming with MJPEG fallback; design-token visual identity
  (`#101820` / `#27B6A3` / risk triad, Inter, tabular numerals, mono telemetry).
### Fixed
- Recharts tooltip colour typo; model-status field mapping to the real
  `/api/system/model` contract.

## [0.1.0] — 2026-12-18 — Backend core
### Added
- Detection: YOLOv8n ONNX via onnxruntime, letterbox, pure-numpy class-aware NMS.
- Tracking: ByteTrack-style Kalman + two-stage IoU association (τ_high 0.5).
- Calibration: ≥4-point RANSAC homography, leave-in residual validation,
  px↔metres, checkpoint guidance.
- Analytics: median-of-steps speed, Hayward TTC, occupancy-based PET, weighted
  risk score (50/30/10/10) with per-event confidence, conflict engine with
  persistence gate (≥3 qualifying frames, ≥5 samples).
- Pipeline: file/RTSP/webcam sources, annotated output, evidence ring
  (MP4 clip + thumbnail), progress callbacks.
- API: 9 routers (system, cameras, calibration, analysis, events, analytics,
  stream, settings, memory), WebSocket + MJPEG, job manager with cooperative
  cancel, CSV export, retention purge.
- Memory manager: parser for `project_memory/` + 8-check consistency report.
### Fixed (found during E2E)
- Event pair-key type mismatch suppressing all events.
- Evidence path mismatch between runner and job persistence.
- PET false positives from stationary vehicles (zone radius → 2.5 m).
- PET conflict point: closest-approach midpoint preferred over median CPA votes.
- Worker-thread asyncio bridge; naive/aware datetime comparison in overview.

## [0.0.1] — 2026-12-18 — Phase 1 research
### Added
- `research/`: literature review, technology comparison, dataset analysis,
  model selection, ADR-001…011, references [R1]–[R27], risks & limitations.
