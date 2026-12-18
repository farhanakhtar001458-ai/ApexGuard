# TECHNICAL_DECISIONS

Condensed from `research/architecture_decisions.md` (ADR-001…011) plus decisions
made during implementation. Full rationale + alternatives there.

| id | decision | why | alternatives rejected |
|---|---|---|---|
| ADR-001 | onnxruntime + NumPy runtime (no PyTorch) | CPU-only sandbox, multi-GB torch deps, fast install | torch/torchvision (blocked downloads, heavy) |
| ADR-002 | YOLOv8n ONNX baseline (640², 80 COCO classes) | 3.2 M params, ~90 ms/frame CPU verified in-sandbox; AGPL provenance documented | YOLO11n (slightly better, upgrade path kept), RT-DETR (heavier) |
| ADR-003 | Own ByteTrack implementation (Kalman + 2-stage IoU, τ_high 0.5) | no SciPy dependency; MOT17-proven association scheme | BoT-SORT (needs ReID model), OC-SORT, deep ReID (out of scope) |
| ADR-004 | Homography from ≥4 coplanar points, RANSAC, leave-in residuals | standard planar scene model; 4-pt fit exact → checkpoint point required for honest validation | direct linear transform without validation, 3D reconstruction (overkill) |
| ADR-005 | TTC = dist/closing (Hayward); PET = zone occupancy gap (SSAM) | literature-backed definitions; both return `null` when not measurable | raw min-distance only (loses time dimension) |
| ADR-006 | Weighted risk score 50/30/10/10 + per-event confidence | brief-mandated, interpretable, tunable; confidence = data quality, never crash probability | black-box ML scorer (no data, unexplainable) |
| ADR-007 | SQLite (WAL) + in-process job threads | single-node, zero-ops, survives restart; jobs are CPU-bound anyway | Postgres+Celery (ops burden unjustified), in-memory only (no history) |
| ADR-008 | REST + WS frames + MJPEG fallback | WS for the dashboard, MJPEG for dumb clients/proxies; relative URLs behind Vite proxy | SSE (no binary frames), polling only (latency) |
| ADR-009 | React+Vite+TS+Recharts with custom tokens | brief's visual identity is bespoke; no generic SaaS kit | MUI/AntD (generic look, heavy) |
| ADR-010 | Evidence = annotated MP4 clip + thumb + trajectory JSON | auditable, human-reviewable, small (≤90-frame ring) | full video retention (storage/DPDP), screenshots only (no motion context) |
| ADR-011 | project_memory + consistency checker | progress must be verified against repo/tests/git, not prose | trust status files (drift, self-delusion) |

## Implementation-level decisions (post-ADR)

* **Conflict point for PET** = midpoint at closest approach (`close_pos`), median
  CPA votes only as fallback — median-CPA-first produced PET=None on the fixture.
* **PET zone radius 2.5 m** — larger radii flagged stationary vehicles as
  perpetual occupants (PET=0 false positives).
* **Persistence gate**: ≥3 qualifying frames AND ≥5 trajectory samples before an
  event may exist (anti-false-positive, aligned with research §6).
* **Fixture strategy**: crop-based real-pixel vehicles over a real aerial photo —
  real detector drives the E2E; production confidence thresholds untouched.
* **Live frame throttle**: WS/MJPEG publish at `live_stream_fps` (5) while
  inference runs at full rate — decouples viewer load from CPU budget.
