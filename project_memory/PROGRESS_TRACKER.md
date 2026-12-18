# PROGRESS_TRACKER — module status (evidence-based)

Status values: `NOT_STARTED · RESEARCHING · PLANNED · IN_PROGRESS · IMPLEMENTED · TESTING · VERIFIED · BLOCKED · PARTIAL`
Rule: **VERIFIED only with implementation + passing tests** (artifacts enforced by
`roadguard/memory/manager.py::VERIFIED_ARTIFACTS`).

| # | module | agent | status | pct | updated |
|---|---|---|---|---|---|
| 1 | Research | Agent-2-Research | VERIFIED | 100 | 2026-12-18 |
| 2 | Object detection | Agent-4-Backend | VERIFIED | 100 | 2026-12-18 |
| 3 | Object tracking | Agent-4-Backend | VERIFIED | 100 | 2026-12-18 |
| 4 | Camera calibration | Agent-4-Backend | VERIFIED | 100 | 2026-12-18 |
| 5 | TTC prediction | Agent-4-Backend | VERIFIED | 100 | 2026-12-18 |
| 6 | PET prediction | Agent-4-Backend | VERIFIED | 100 | 2026-12-18 |
| 7 | Risk scoring | Agent-4-Backend | VERIFIED | 100 | 2026-12-18 |
| 8 | Backend APIs | Agent-5-API | VERIFIED | 100 | 2026-12-18 |
| 9 | Database | Agent-6-Data | VERIFIED | 100 | 2026-12-18 |
| 10 | Frontend dashboard | Agent-7-Frontend | IMPLEMENTED | 95 | 2026-12-18 |
| 11 | Live monitoring | Agent-7-Frontend | IMPLEMENTED | 90 | 2026-12-18 |
| 12 | Camera management | Agent-5-API | VERIFIED | 100 | 2026-12-18 |
| 13 | Conflict intelligence | Agent-5-API | VERIFIED | 100 | 2026-12-18 |
| 14 | Analytics | Agent-5-API | VERIFIED | 100 | 2026-12-18 |
| 15 | Event history | Agent-5-API | VERIFIED | 100 | 2026-12-18 |
| 16 | Calibration Studio | Agent-7-Frontend | IMPLEMENTED | 90 | 2026-12-18 |
| 17 | Video analysis | Agent-5-API | VERIFIED | 100 | 2026-12-18 |
| 18 | System health | Agent-5-API | VERIFIED | 100 | 2026-12-18 |
| 19 | Documentation | Agent-9-Writer | VERIFIED | 100 | 2026-12-18 |
| 20 | Integration testing | Agent-8-QA | VERIFIED | 100 | 2026-12-18 |
| 21 | Memory system | Agent-4-Backend | VERIFIED | 100 | 2026-12-18 |
| 22 | Deployment | Agent-10-DevOps | IN_PROGRESS | 80 | 2026-12-18 |
| 23 | Fine-tuned detection (auto/e-rickshaw) | Agent-4-Backend | PLANNED | 0 | 2026-12-18 |
| 24 | Browser E2E QA (Playwright) | Agent-8-QA | NOT_STARTED | 0 | 2026-12-18 |
| 25 | Multi-camera live matrix | Agent-7-Frontend | PLANNED | 0 | 2026-12-18 |
| 26 | Threshold validation study | Agent-2-Research | NOT_STARTED | 0 | 2026-12-18 |

**Tracker mean: 83%** (22 rows built, 4 roadmap rows at 0 — PROJECT_MEMORY.md claims 83%).

## Status evidence (VERIFIED rows)

| module | tests proving it |
|---|---|
| Object detection | `tests/test_detection.py` (incl. real-weights smoke) |
| Object tracking | `tests/test_tracking.py` |
| Camera calibration | `tests/test_calibration.py` + API preview tests |
| TTC / PET / Risk scoring | `tests/test_ttc.py`, `test_pet.py`, `test_risk.py` |
| Conflict engine paths | `tests/test_conflicts.py` |
| Backend APIs | `tests/test_api.py` |
| Database | `tests/test_database.py` |
| Camera/Conflict/Analytics/Event/Video/System modules | `tests/test_api.py` (endpoint contracts) |
| Integration testing | `tests/test_pipeline_e2e.py` (real ONNX on fixture → HIGH event) |
| Documentation | 13 mandatory docs exist (checker `mandatory_docs`) |
| Memory system | `tests/test_api.py::test_memory_endpoints` |

## Why rows 10/11/16/22 are not VERIFIED

* **Frontend dashboard / Live monitoring / Calibration Studio** — code builds
  clean (strict TS + Vite) and every backing endpoint is API-tested, but no
  automated browser click-through exists yet (row 24). IMPLEMENTED is the honest
  status until then.
* **Deployment** — Neon/Render/Vercel resources and PostgreSQL adapter are being configured on an isolated branch. Vercel staging reached READY; Render Docker deploy and Neon runtime connection remain unverified. Persistent video/evidence storage is unresolved.
