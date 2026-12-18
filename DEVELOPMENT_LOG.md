# Development Log

Chronological record of what was built and how it was verified. Dates in UTC.

## 2026-12-18 — Session 1: Phase 1 (research)
* Surveyed detectors (YOLOv8 vs YOLO11 vs RT-DETR), trackers (ByteTrack vs
  BoT-SORT vs OC-SORT), calibration and surrogate-safety literature.
* Produced `research/` package: literature review, technology comparison,
  dataset analysis (IDD, ThirdEye), model selection, ADR-001…ADR-011,
  references [R1]–[R27], risks & limitations (binding honesty rules).
* Commit: `74bd98d`.

## 2026-12-18 — Session 2: backend core (Agents 4/5/6)
* Fetched YOLOv8n ONNX (12.8 MB, `[1,3,640,640] → [1,84,8400]`, ~92 ms/frame CPU)
  via GitHub tarball after release-asset downloads proved blocked; verified with
  onnxruntime. `scripts/fetch_models.sh` documents the path.
* Built `roadguard/`: detection (letterbox/NMS/decode), ByteTrack-style tracking,
  homography calibration + validation, trajectories (median-of-steps speed),
  TTC/PET/risk, conflict engine with persistence gate, pipeline runner with
  evidence ring, SQLite layer, FastAPI (14 endpoint groups), WebSocket + MJPEG,
  job manager, memory manager.
* Fixture: crop-based conflict video (90 frames @15 fps) built from a real aerial
  intersection photo with detector-visible vehicle cut-outs; camera + 5-point
  calibration seeded by `scripts/setup_sample.py`.
* **E2E verification (fixture):** 635 detections, 9 tracks, 7 events — designed
  crossing TTC 0.541 s / PET 0.0 / 4.1 m → **risk 74.6 HIGH**, evidence clip +
  thumbnail + CSV export all served; summary 1 HIGH / 2 MEDIUM / 4 LOW.
* Bugs found & fixed during E2E (documented, not hidden): enum access on str
  columns, naive-vs-aware datetime compare, event-loop bridge in worker threads,
  pair-key type mismatch (0 events), evidence path mismatch, PET zone radius
  false positives (2.5 m), PET conflict-point selection (closest-approach
  midpoint preferred over median CPA votes).
* Commit: `a45a354`.

## 2026-12-18 — Session 3: frontend (Agent 7)
* Vite + React 18 + TS (strict) + react-router + recharts + lucide-react + Inter.
* Design system: tokens (`#101820` / `#27B6A3` / risk triad), global primitives,
  collapsible sidebar with 5 nav groups, toast system.
* 11 pages: Command Center, Live Monitoring (WS + MJPEG fallback, trajectory
  viz, risk panel, event drawer), Cameras, Conflict Intelligence, Analytics
  (7 real series), Calibration Studio (interactive 4-point canvas), Video
  Analysis (drag-drop + progress + history), Event History (table + filters +
  CSV), System Health (psutil only), Settings (thresholds/retention/theme),
  Project Memory (consistency dashboard).
* Verified: `tsc --noEmit` clean, `npm run build` clean, dev server serves index
  and proxies `/api` with real data (7 events visible through the proxy).
* Commit: `5210e16`.

## 2026-12-18 — Session 4: QA suite (Agent 8)
* 70-test pytest suite across 10 files (unit → integration → E2E), isolated test
  DB, honest skips for missing runtime artifacts.
* `tests/conftest.py` records `evaluation/last_test_run.json` from real counts.
* Result: **68 passed, 2 skipped, 0 failed** (before project_memory existed —
  memory API tests then enabled).
* Fixes made to tests only where expectations mismatched real contracts (route
  shapes, model callback signature, rounding) — production code unchanged to
  suit tests.
* Commit: `8c77413`.

## 2026-12-18 — Session 5: documentation, memory, Docker
* Wrote the 13 mandatory docs (README, AGENTS, ARCHITECTURE, API_DOCUMENTATION,
  DATABASE_SCHEMA, FEATURES, WORKFLOW, DEVELOPMENT_LOG, CHANGELOG, CONTRIBUTING,
  TESTING, ROADMAP, .env.example).
* Bootstrapped `project_memory/` (12 files) to the manager's parser contract;
  consistency checker **8/8, score 1.0** (`ok: true`, claimed 83% vs tracker 83%).
* Docker: image + compose (backend + frontend), health checks, volume for data.
* Final full-suite run: **69 passed, 1 skipped, 0 failed** (memory API tests now
  active); `evaluation/last_test_run.json` regenerated; checker 8/8 recorded;
  milestone commit.
