# Roadmap

Honest status: platform core is built and E2E-verified; the items below are the
gap between this milestone and a production-deployable system. Nothing here is
claimed as done.

## Now (0.4.x)
- [x] Research package with citations and ADRs
- [x] Backend pipeline E2E-verified on the conflict fixture (HIGH event, evidence, CSV)
- [x] 11-page dashboard, typecheck + production build green
- [x] 70-test suite with generated evidence file
- [x] Docs set + project memory with consistency checker
- [ ] Browser click-through QA of every page against a live backend (manual pass
      pending — pages build and endpoints are tested, but no automated browser
      tests exist yet)

## Next (0.5)
- **Fine-tuned detector for Indian road users**: fine-tune YOLOv8n on IDD /
  ThirdEye (research/dataset_analysis.md) for auto-rickshaw & e-rickshaw;
  only then can the UI show those classes as supported.
- **Playwright smoke suite** for the frontend (route render + API contract).
- **WebSocket E2E test** (frame cadence, end messages) using a test client.
- **Threshold calibration study**: label local near-miss clips, tune TTC/PET
  windows and risk weights, record the study in `research/`.
- **Event review workflow**: assignee, notes, export of reviewed subsets.

## Later (0.6+)
- Multi-camera live view matrix; camera health polling with backoff.
- RTSP production hardening (reconnect budgets, credential store).
- Upgrade path: YOLO11n weights (ADR-002), BoT-SORT + ReID (ADR-003) — both are
  drop-in research-validated options, not requirements.
- Postgres option for multi-site deployments (schema already portable via ORM).
- Role-based access control + audit log (needed before any shared deployment;
  DPDP alignment).
- Push notifications (webhook/email) for HIGH-risk events.
- Docker image hardening: non-root user, read-only rootfs, signed images.

## Out of scope (explicit)
- Guaranteed collision prediction (surrogate safety only).
- Cloud video upload / SaaS multi-tenancy.
- Claiming benchmark-level accuracy without a measured benchmark.
