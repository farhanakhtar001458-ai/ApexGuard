# COMPLETED_WORK — what has been delivered (with evidence)

All entries below have evidence; nothing here is claimed without it.

## Phase 1 — Research (commit `74bd98d`)
* `research/literature_review.md`, `technology_comparison.md`, `dataset_analysis.md`,
  `model_selection.md`, `architecture_decisions.md` (ADR-001…011),
  `references.md` ([R1]–[R27]), `risks_and_limitations.md` (binding honesty rules),
  `README.md`.
* Evidence: files committed; citations verified during fetching.

## Backend core (commit `a45a354`)
* `roadguard/` package: detection (letterbox/NMS/decode), ByteTrack-style tracking,
  homography calibration + validation, trajectories, TTC/PET/risk, conflict engine,
  pipeline runner + sources + annotation + evidence, DB layer, FastAPI 9 routers,
  WebSocket + MJPEG, job manager, memory manager + API.
* Scripts: `fetch_models.sh`, `make_sample_video.py`, `setup_sample.py`,
  `check_memory_consistency.py`.
* Evidence: E2E fixture run — 90 frames, 635 detections, 9 tracks, 7 events,
  designed crossing TTC 0.541 s / PET 0.0 → **risk 74.6 HIGH**, evidence mp4 +
  thumb + CSV all HTTP 200.

## Frontend dashboard (commit `5210e16`)
* Vite + React + TS app: design tokens, layout chrome, API layer (typed client,
  polling hooks), 11 pages, WS + MJPEG video pane, trajectory canvas, risk panel,
  event drawer, toasts.
* Evidence: `npx tsc --noEmit` clean; `npm run build` clean (751 kB / 207 kB gz);
  dev server serves index and proxies `/api` returning the real 7-event dataset.

## QA suite (commit `8c77413`)
* 70 tests in 10 files (unit → integration → E2E); isolated test DB; generated
  evidence file.
* Evidence: `evaluation/last_test_run.json` → `passed: true, tests: 70, failures: 0`
  (2 honest skips for environment-dependent cases).

## Documentation, memory & Docker (this session)
* 13 mandatory docs + rewritten README + `.env.example`.
* `project_memory/` (12 files) on the parser contract; checker target 8/8.
* `Dockerfile` + `docker-compose.yml` + `.dockerignore`.
* Evidence: `scripts/check_memory_consistency.py` output recorded in SESSION_LOG.

## Bug fixes worth remembering (all closed — see BUG_TRACKER)
* pair-key type mismatch that suppressed all conflict events
* evidence path mismatch runner↔jobs
* PET false positives from stationary vehicles (zone radius 2.5 m)
* PET conflict point = closest-approach midpoint (median-CPA-first was wrong)
* worker-thread asyncio bridge; naive/aware datetime comparison
