# RoadGuard AI — Traffic Conflict / Near-Miss Risk Platform

RoadGuard AI analyses traffic video to detect **near-miss conflicts** between road
users and score them 0–100 with an interpretable risk model. It is a surrogate-safety
system: it measures *observed* dangerous situations (TTC, PET, separation distance,
relative speed) — it does **not** predict or guarantee collisions.

```
video → YOLOv8n (ONNX, CPU) → ByteTrack → homography calibration
      → speed/trajectory → TTC · PET · distance · relative speed
      → weighted 0–100 risk score → conflict events + evidence clips → dashboard
```

## Honest scope (read first)

* **Near-miss ≠ prediction.** Events are evidence from observed trajectories under a
  constant-velocity assumption — never a claim that a collision will occur.
* **Initial thresholds.** Risk weights (TTC 50 / PET 30 / distance 10 / relative speed 10)
  and category bands (LOW 0–39, MEDIUM 40–69, HIGH 70–100) are engineering defaults
  requiring validation on labelled local data before operational use.
* **Baseline detector.** The shipped YOLOv8n weights cover 6 of 8 platform classes
  (COCO). Auto-rickshaw / e-rickshaw need fine-tuning — the UI says "unsupported by
  current model", it never silently maps them. See `research/dataset_analysis.md`.
* **No guaranteed accuracy figures.** mAP/IDF1 from literature are model properties,
  not measured platform metrics; the test harness does not claim benchmark parity.
* **Single-node deployment.** SQLite (WAL) + in-process workers; not a multi-tenant
  hardened service. Video never leaves the host.

## Quick start

```bash
# 1) Python deps (3.11+)
python3 -m venv .venv && . .venv/bin/pip install -r requirements.txt

# 2) Model weights (~13 MB ONNX)
bash scripts/fetch_models.sh

# 3) Sample data: fixture video + camera + calibration profile
.venv/bin/python scripts/make_sample_video.py     # needs an intersection image (see docstring)
.venv/bin/python scripts/setup_sample.py

# 4) Backend  → http://localhost:8000/docs
.venv/bin/python -m uvicorn roadguard.server.app:app --host 0.0.0.0 --port 8000

# 5) Frontend → http://localhost:5173 (proxies /api to :8000)
cd frontend && npm install && npm run dev
```

Run an analysis: **Video Analysis** page → upload `data/fixtures/conflict_scenario.mp4`
→ *Start analysis* → watch progress → inspect the HIGH-risk crossing under
**Conflict Intelligence**.

## Tests

```bash
.venv/bin/pytest            # unit + API + end-to-end; writes evaluation/last_test_run.json
```

See `TESTING.md` for the suite layout and fixture prerequisites.

## Documentation map

| Doc | Contents |
|---|---|
| `ARCHITECTURE.md` | system components, data flow, ADR summary |
| `API_DOCUMENTATION.md` | REST + WebSocket + MJPEG surface |
| `DATABASE_SCHEMA.md` | SQLite tables and relationships |
| `FEATURES.md` | feature inventory with verification status |
| `WORKFLOW.md` | development & agent workflows |
| `DEVELOPMENT_LOG.md` | chronological build log |
| `TESTING.md` | test strategy and how to run |
| `ROADMAP.md` | what's next (fine-tuning, multi-camera, …) |
| `CONTRIBUTING.md` / `CHANGELOG.md` / `AGENTS.md` | process |
| `.env.example` | every configuration knob |
| `project_memory/` | live progress state (machine-checked) |
| `research/` | Phase-1 research package with citations [R1]–[R27] |

## Repository layout

```
roadguard/          Python package (detection, tracking, calibration, analytics,
                    pipeline, db, server, routers, memory)
frontend/           React + Vite + TypeScript dashboard (11 pages)
research/           literature review, tech comparison, ADRs, risks
scripts/            model fetch, fixture generation, sample seed, memory checker
tests/              pytest suite (unit → API → end-to-end)
project_memory/     PROJECT_MEMORY, progress tracker, session logs (verified state)
data/               runtime: SQLite db, uploads, evidence, fixtures (gitignored)
models/             ONNX weights (gitignored, fetched)
```

## License & data protection

YOLOv8 weights are **AGPL-3.0** (Ultralytics) — see `research/risks_and_limitations.md` §5
before shipping commercially. Road video can be personal data under India's DPDP Act 2023;
RoadGuard keeps footage on-host, supports retention windows, and never uploads video
anywhere. See `research/risks_and_limitations.md` §6.
