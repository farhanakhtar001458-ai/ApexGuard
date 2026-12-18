# Testing

## Quick run

```bash
.venv/bin/pytest                # full suite
.venv/bin/pytest tests/test_risk.py -q   # single module
```

Every run rewrites **`evaluation/last_test_run.json`** from pytest's own counts
(`tests/conftest.py::pytest_sessionfinish`). The project-memory consistency
checker consumes this file — it is generated evidence, never hand-written.

Latest recorded run (see file for the authoritative values):
`passed: true · 70 tests · 0 failures` — latest run after memory bootstrap: 69 passed, 1 conditional skip.

## Suite layout

| File | Layer | What it proves |
|---|---|---|
| `tests/test_detection.py` | unit | letterbox geometry, pure-numpy NMS, YOLOv8 decode; real-weights smoke (skipped when `models/*.onnx` absent) |
| `tests/test_tracking.py` | unit | ByteTrack ID stability, distinct IDs, lost-track expiry, low-score second association, velocity |
| `tests/test_calibration.py` | unit | homography fit/round-trip, validation residuals, ground-truth distances, degenerate rejection |
| `tests/test_ttc.py` | unit | Hayward TTC on head-on/diverging/parallel/miss cases; honest `None`; horizon cap |
| `tests/test_pet.py` | unit | occupancy intervals, sequential/overlapping PET, `None` when unmeasurable, zone-radius regression |
| `tests/test_risk.py` | unit | fixed weights, category bounds 39/40/69/70, monotonicity, confidence, custom weights |
| `tests/test_conflicts.py` | integration | synthetic crossing → HIGH event; parallel pass → no event; persistence anti-FP gate; uncalibrated warning |
| `tests/test_database.py` | integration | CRUD round-trips for camera/event/job/settings on the test DB |
| `tests/test_api.py` | integration | FastAPI contracts: health, model honesty, settings, cameras CRUD, calibration preview, events, analytics series, CSV, upload/job validation, memory endpoints |
| `tests/test_pipeline_e2e.py` | E2E | **real ONNX detector + tracker + calibration + risk** on the fixture video → asserts a HIGH-risk event with honest explanation |

## Test database & data isolation

* `tests/conftest.py` points `ROADGUARD_DB_PATH` at `data/test_roadguard.db`
  (fresh file each session) — tests never touch the runtime database.
* Model weights and fixture video are runtime artifacts (gitignored):
  * weights: `bash scripts/fetch_models.sh`
  * fixture: `python scripts/make_sample_video.py` (needs an intersection image
    in `image-search/` — see script docstring)
* E2E tests **skip automatically** when either is missing — a skip is reported
  honestly, never faked as a pass.

## Fixtures & honesty

* Unit tests use **synthetic** detections/trajectories — clearly marked as
  fixtures; they validate logic, not model accuracy.
* The E2E test uses the generated conflict video whose moving vehicles are
  real detector-visible cut-outs over a real aerial intersection; it asserts
  pipeline behaviour (events, risk ≥ 70, honest explanation), not benchmark scores.
* Anti-patterns forbidden: weakening assertions to go green, hard-coding expected
  outputs that bypass the code under test, marking skips as passes.

## Frontend checks

```bash
cd frontend
npx tsc --noEmit     # strict type check
npm run build        # tsc -b + vite production build
```

## Memory consistency check

```bash
.venv/bin/python scripts/check_memory_consistency.py
# 8 checks: mandatory_docs · memory_files · verified_artifacts · git_history
#           test_evidence · progress_claim · model_artifacts · frontend_build
```

## Adding tests

1. Put the test in the matching layer file (unit before integration before E2E).
2. Use the test DB session fixture pattern (`get_session_factory()`).
3. Any new VERIFIED module must add its artifacts to `VERIFIED_ARTIFACTS` in
   `roadguard/memory/manager.py` **and** ship the test file listed there.
4. Run the full suite; commit only with a green `evaluation/last_test_run.json`.
