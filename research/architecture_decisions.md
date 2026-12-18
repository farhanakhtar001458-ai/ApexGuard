# RoadGuard AI — Architecture Decision Records (ADR)

Format: ID · Date · Problem · Alternatives · Decision · Rationale · Trade-offs · Affected modules.

---

## ADR-001 — ONNX Runtime instead of PyTorch/ultralytics
- **Date:** 2026-12-18 · **Status:** Accepted
- **Problem:** run YOLOv8n on CPU-only hosts with small install footprint.
- **Alternatives:** (a) ultralytics pip package + torch (multi-GB CUDA wheels), (b) OpenCV DNN,
  (c) ONNX Runtime with explicit pre/post-processing.
- **Decision:** (c). Detector loads `models/yolov8n.onnx`; letterbox + NMS implemented in
  NumPy/OpenCV and unit-tested.
- **Trade-offs:** we own ~150 lines of YOLO post-processing (mitigated by tests) vs. huge
  dependency footprint and hidden framework behavior.
- **Modules:** detection/, requirements.txt.

## ADR-002 — Baseline model source & licensing
- **Date:** 2026-12-18 · **Status:** Accepted
- **Problem:** model weights cannot be fabricated; the sandbox can only reach github.com,
  codeload, api.github, npm and PyPI hosts.
- **Decision:** mirror the public `yolov8.onnx` YOLOv8n COCO export from GitHub repo
  `BotHunting/webcam` via `scripts/fetch_models.sh` (codeload tarball), record provenance and
  AGPL-3.0 license in risks §5. Weights are git-ignored; the fetch script is committed.
- **Trade-offs:** fresh clones must run the fetch script; third-party mirror could disappear
  (mitigation: script documents multiple sources; Ultralytics official release is primary
  source when unrestricted internet is available).

## ADR-003 — ByteTrack as baseline tracker
- See model_selection.md §2. Accepted as stated.

## ADR-004 — Hungarian assignment without SciPy
- **Date:** 2026-12-18 · **Status:** Accepted
- **Problem:** IoU matching needs linear assignment; SciPy is a heavy dependency.
- **Decision:** implement Jonker-Volgenant-style Hungarian algorithm (~80 lines, tested
  against brute force for small matrices) in `tracking/assignment.py`.
- **Trade-offs:** small maintenance cost; zero extra dependency.

## ADR-005 — In-process job workers, no Celery/Redis
- **Date:** 2026-12-18 · **Status:** Accepted
- **Decision:** video analysis runs in daemon worker threads; job state in SQLite; the API
  polls job rows for progress and pushes live frames over WebSocket.
- **Rationale:** single-node deployment; restart-safety comes from DB persistence, not a broker.
- **Trade-offs:** no horizontal scale-out (documented upgrade path: external queue).

## ADR-006 — SQLite via SQLAlchemy, WAL mode
- **Date:** 2026-12-18 · **Status:** Accepted
- **Rationale:** zero-ops persistence satisfying "restart without losing historical data";
  portable schema for PostgreSQL upgrade (deployment/).
- **Trade-offs:** single-writer concurrency (adequate: one analysis writer + web readers).

## ADR-007 — REST for CRUD/analytics, WebSocket for live frames/events
- **Date:** 2026-12-18 · **Status:** Accepted · Rationale: official FastAPI support [R21],
  testable REST surface, MJPEG fallback endpoint for `<img>` playback.

## ADR-008 — React + Vite + TS frontend, Recharts, design tokens
- **Date:** 2026-12-18 · **Status:** Accepted · Rationale: 11-page operations UI with a
  shared design system (design/tokens.css); Recharts for declarative accessible charts.

## ADR-009 — Risk score = weighted, configurable, confidence-carrying
- **Date:** 2026-12-18 · **Status:** Accepted
- **Decision:** initial weights TTC 50 / PET 30 / distance 10 / relative speed 10 (per brief);
  thresholds configurable via Settings API; every score carries `confidence` (0–1) derived from
  data quality (track length, calibration status, metric availability). Categories LOW/MEDIUM/HIGH
  are labelled *initial, unvalidated* everywhere they appear.
- **Trade-offs:** simple, interpretable, testable — vs. learned risk models (rejected: no
  labelled data; would violate no-fabrication rule).

## ADR-010 — Evidence = annotated clip segment + trajectory JSON, not raw footage archive
- **Date:** 2026-12-18 · **Status:** Accepted
- **Rationale:** minimises personal-data retention (DPDP) while preserving reviewability.
  Raw uploaded video retention is configurable (default: keep analysis input N days).

## ADR-011 — Project memory as a first-class subsystem
- **Date:** 2026-12-18 · **Status:** Accepted
- **Decision:** `project_memory/` files + `roadguard/memory` reader API +
  `scripts/check_memory_consistency.py` (verifies documented status against repo/tests/git) +
  a dashboard page that renders only what the checker can verify.
- **Rationale:** resumability across sessions; prevents unverified completion claims.
