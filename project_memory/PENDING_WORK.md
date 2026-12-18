# PENDING_WORK — honest open list

Priority order also mirrored in `NEXT_ACTIONS.md`.

## Must do before calling the platform "production-ready"
1. **Browser click-through QA** of all 11 pages against a live backend
   (routes render, WS frames flow, drawer/filters/export behave). Status: not started
   (row 24 in tracker).
2. **Docker image build + compose smoke** on a Docker-capable machine
   (files written here; sandbox has no daemon).
3. **WebSocket E2E test** (currently only REST is automated; MJPEG/WS verified
   manually at best).

## Quality gaps
4. Fine-tuned detector for auto-rickshaw / e-rickshaw (needs labelled data —
   research/dataset_analysis.md §4; IDD/ThirdEye are candidates).
5. Threshold validation study: label local near-miss clips, recalibrate TTC/PET
   windows and risk weights; record results in `research/`.
6. Frontend unit tests (component-level) — currently only typecheck + build.
7. Retention purge has no automated test (runs at startup, logged).

## Operational
8. **Neon connection:** set the Neon `roadguard` database connection string as Render secret `ROADGUARD_DATABASE_URL`; verify backend startup creates all ORM tables and `/api/health` reports database OK.
9. **Persistent footage storage:** Render free filesystem is ephemeral. Choose and configure a persistent disk or approved object-storage provider before relying on uploaded videos/evidence across restarts.
10. RTSP production hardening (reconnect budgets, credential store).
11. Structured logging audit (`log_json` exists; verify fields).
12. Performance pass: measure end-to-end FPS on target hardware and document
    (do NOT invent numbers — measure or don't claim).

## Process
13. Keep `CHANGELOG.md` and `FEATURES.md` status column in sync on every change.
14. Every session must end with memory updates (protocol in `AGENTS.md` §5).
