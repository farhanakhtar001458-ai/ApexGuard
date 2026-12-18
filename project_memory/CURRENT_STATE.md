# CURRENT_STATE — what works right now

**As of:** 2026-12-18 (session 5)

## Running system

| Piece | State | How to start |
|---|---|---|
| Backend API | ✅ verified | `.venv/bin/python -m uvicorn roadguard.server.app:app --host 0.0.0.0 --port 8000` |
| Frontend dev server | ✅ builds & serves | `cd frontend && npm install && npm run dev` (proxies `/api` → `:8000`) |
| Database | ✅ WAL SQLite | auto-created at `data/roadguard.db` (re-seed: `rm -f data/roadguard.db* data/evidence/* && .venv/bin/python scripts/setup_sample.py`) |
| Model weights | ✅ present | `models/yolov8n.onnx` (fetch: `scripts/fetch_models.sh`) |
| Fixture video | ✅ present | `data/fixtures/conflict_scenario.mp4` (regen: `scripts/make_sample_video.py`) |
| Tests | ✅ green | `.venv/bin/pytest` → `evaluation/last_test_run.json` |
| Frontend build | ✅ green | `cd frontend && npm run build` |
| Memory checker | ✅ target 8/8 | `.venv/bin/python scripts/check_memory_consistency.py` |

## Verified end-to-end result (fixture, 90 frames @ 15 fps)

* 635 detections · 9 tracks · 7 conflict events
* Designed crossing (tracks 4 & 6): TTC 0.541 s · PET 0.0 s · min distance 4.1 m
  → **risk 74.6 HIGH** · evidence clip written (mp4 + thumb + CSV export all 200)
* Distribution: 1 HIGH / 2 MEDIUM / 4 LOW · average risk 42.5

## Known limitations in the running system

* Baseline detector covers 6/8 classes (no auto/e-rickshaw — reported honestly in UI).
* Browser click-through QA of the 11 pages is pending (pages typecheck/build;
  all backing endpoints are API-tested).
* Docker files exist but the image has not been built in this environment
  (no Docker daemon in the sandbox) — status IMPLEMENTED, not VERIFIED.
* Thresholds/weights are initial defaults, not calibrated on labelled data.

## Environment facts

* Python 3.11.2 (`.venv`), Node 22 / npm 10, 2 CPUs, no GPU, **no ffmpeg** (OpenCV only).
* Outbound network limited to github.com / codeload / npm / pypi (release-asset
  and raw.githubusercontent downloads are blocked — use `scripts/fetch_models.sh`).
