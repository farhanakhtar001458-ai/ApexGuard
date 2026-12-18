# PROJECT_MEMORY — RoadGuard AI (master state)

- **Project:** RoadGuard AI — traffic conflict / near-miss risk platform
- **Repository:** farhanakhtar001458-ai/ApexGuard · branch `arena/c685ba1b-apexguard`
- **Current development phase:** Phase 4 — documentation, project memory & Docker (core backend, frontend and QA suite already built and verified)
- **Overall completion:** 83%
- **Last verified checkpoint:** QA suite green after memory bootstrap (69 passed / 1 honest skip / 0 failed, `evaluation/last_test_run.json` written by pytest) + consistency checker 8/8 (score 1.0) + frontend strict typecheck & production build pass + docs set complete
- **Last session:** 2026-12-18 · session-5-docs-memory-docker
- **Memory protocol:** start every session here → `scripts/check_memory_consistency.py`; end every session with updated tracker + `SESSION_LOG.md`

## What this file is

The single entry point for session recovery. The numbers above are **checked**
against `PROGRESS_TRACKER.md`, the repository, tests and git history by
`roadguard/memory/manager.py::consistency_report()` (exposed at
`GET /api/memory/consistency` and `scripts/check_memory_consistency.py`).
A claim that drifts >10 points from the tracker fails the check.

## Reading order for a new session

1. `CURRENT_STATE.md` — what runs right now, how to start it
2. `PROGRESS_TRACKER.md` — module-by-module status (evidence-based)
3. `PENDING_WORK.md` + `NEXT_ACTIONS.md` — what to do next
4. `BUG_TRACKER.md` — known issues (open count is surfaced on the dashboard)
5. `SESSION_LOG.md` — last `SESSION ID:` block for continuity
6. Run `.venv/bin/pytest` if `evaluation/last_test_run.json` is stale

## Honesty rules (binding, see AGENTS.md)

* Near-miss ≠ collision prediction; thresholds are initial engineering values.
* VERIFIED requires implementation **and** passing tests — no exceptions.
* No fabricated metrics, no mock functionality in production paths.
