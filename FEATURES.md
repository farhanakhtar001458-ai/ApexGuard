# Features

Status vocabulary (enforced — see `AGENTS.md`):
**VERIFIED** = implemented **and** covered by passing tests (`evaluation/last_test_run.json`);
**IMPLEMENTED** = implemented, build/runtime-checked, but no dedicated automated test;
**PLANNED** = specified, not built. No feature is marked VERIFIED without evidence.

## Feature inventory

### Ingestion & configuration
| Feature | Status | Evidence |
|---|---|---|
| Camera CRUD (file / RTSP / webcam) | VERIFIED | `tests/test_api.py::test_camera_crud` |
| Connection diagnostics (`POST /cameras/{id}/test`) | IMPLEMENTED | manual smoke |
| Video upload with validation (type/size/probe) | VERIFIED | `test_upload_missing_file_422` + upload path used in E2E |
| Per-camera conf override & calibration binding | VERIFIED | camera model tests + API round-trip |

### Perception & metrics
| Feature | Status | Evidence |
|---|---|---|
| YOLOv8n ONNX detection (letterbox → ORT → NMS) | VERIFIED | `tests/test_detection.py` (incl. real-weights smoke) |
| ByteTrack-style multi-object tracking (Kalman, 2-stage IoU) | VERIFIED | `tests/test_tracking.py` |
| Homography calibration (≥4 pts, RANSAC, validation) | VERIFIED | `tests/test_calibration.py` + `/calibration/preview` tests |
| Speed estimation (median-of-steps, stream timestamps) | VERIFIED | trajectory unit paths + E2E summary |
| TTC (Hayward, collision-course only, honest null) | VERIFIED | `tests/test_ttc.py` |
| PET (zone occupancy, SSAM semantics, honest null) | VERIFIED | `tests/test_pet.py` |
| Weighted risk score 0–100 + category + confidence | VERIFIED | `tests/test_risk.py` |
| Conflict engine (persistence gate, anti-FP) | VERIFIED | `tests/test_conflicts.py` |

### Processing & events
| Feature | Status | Evidence |
|---|---|---|
| Analysis jobs (queue, progress, cancel, failure handling) | VERIFIED | API job tests + E2E runs |
| Evidence clips (annotated MP4 + thumbnail) | VERIFIED | E2E fixture run writes clip; endpoints serve it |
| Event history (filters, pagination, status transitions) | VERIFIED | `test_events_*` |
| CSV export | VERIFIED | `test_csv_export` |
| End-to-end pipeline on fixture video → HIGH event | VERIFIED | `tests/test_pipeline_e2e.py` (2 tests) |

### Dashboard (11 pages)
| Page | Status | Evidence |
|---|---|---|
| Command Center (KPIs, risk split, trend, recent) | IMPLEMENTED | strict TS build + build pass; real API data verified through proxy |
| Live Monitoring (WS + MJPEG fallback, trajectory viz, risk panel, drawer) | IMPLEMENTED | WS/MJPEG endpoints exist; browser click-through not automated |
| Cameras | IMPLEMENTED | builds; CRUD covered by API tests |
| Conflict Intelligence | IMPLEMENTED | builds; backing endpoints tested |
| Analytics & Insights (7 real series) | IMPLEMENTED | builds; every series type tested in `test_analytics_series_metrics` |
| Calibration Studio (interactive 4-point UI) | IMPLEMENTED | builds; preview/validate endpoints tested |
| Video Analysis (drag-drop, progress, history) | IMPLEMENTED | builds; job API tested |
| Event History (table, filters, sort, export) | IMPLEMENTED | builds; endpoints tested |
| System Health (psutil metrics, model status) | IMPLEMENTED | builds; `/system/*` endpoints tested |
| Settings (thresholds, weights, retention, theme) | IMPLEMENTED | builds; settings GET/PUT tested |
| Project Memory (consistency dashboard) | IMPLEMENTED | builds; memory endpoints tested |

### Platform
| Feature | Status | Evidence |
|---|---|---|
| Project memory subsystem + consistency checker (8 checks) | VERIFIED | `GET /memory/consistency` + `scripts/check_memory_consistency.py` |
| Test evidence recording (`evaluation/last_test_run.json`) | VERIFIED | written by `tests/conftest.py` on every run |
| Research package with citations | VERIFIED | `research/` (8 docs, [R1]–[R27], ADR-001…011) |
| Full documentation set (13 docs) | VERIFIED | files exist ≥40 bytes; checker `mandatory_docs` |
| Retention purge (DPDP purpose limitation) | IMPLEMENTED | runs at startup (log line), no dedicated test |

### Explicitly NOT features (honesty guardrails)
* **No collision prediction** — surrogate safety only (near-miss evidence).
* **No auto-rickshaw/e-rickshaw detection** with baseline weights — reported as
  unsupported by the current model, never silently remapped.
* **No fabricated analytics** — empty periods are omitted; GPU shows "none detected"
  when absent; risk colours only on actual risk states.
* **No multi-tenant security**, no benchmark-accuracy claims, no validated thresholds.
