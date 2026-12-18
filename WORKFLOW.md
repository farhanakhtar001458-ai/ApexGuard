# Workflow

## Development workflow

```
research/ (done: literature → ADRs → risks)
   │  architecture approved before any code
   ▼
backend core ──► unit+API tests ──► E2E fixture verification
   │                                      │
   ▼                                      ▼
frontend (pages against real APIs) ── typecheck + production build
   │
   ▼
docs + project_memory update ──► consistency checker 8/8 ──► milestone commit
```

1. **Inspect before designing.** Every screen must map to real endpoints and real
   backend behaviour (no invented features).
2. **Code against the ADRs.** Deviations require a new ADR entry.
3. **Test with the evidence rule.** A module may only be marked VERIFIED in
   `project_memory/PROGRESS_TRACKER.md` when its artifacts exist **and** the suite
   passes (`evaluation/last_test_run.json` shows `passed: true`, `failures: 0`).
4. **Update docs on change.** Any behaviour change updates `CHANGELOG.md` +
   relevant doc; the memory checker compares claims to reality.
5. **Commit in milestones** with evidence in the message (e.g. test counts).

## Session workflow (project-memory protocol)

**Start of session**
1. Read `project_memory/PROJECT_MEMORY.md`, `CURRENT_STATE.md`,
   `PROGRESS_TRACKER.md`, `PENDING_WORK.md`, `NEXT_ACTIONS.md`.
2. Run `.venv/bin/python scripts/check_memory_consistency.py` — resolve BLOCKED items.
3. Confirm `evaluation/last_test_run.json` freshness; rerun `pytest` if stale.

**During session**
4. Work only from `NEXT_ACTIONS.md` priorities; keep `BUG_TRACKER.md` current
   (new bugs → OPEN, fixes → CLOSED with commit id).
5. Never mark a row VERIFIED without implementation + passing tests.

**End of session (mandatory)**
6. Run the full test suite; ensure `evaluation/last_test_run.json` is written.
7. Update memory files: `PROGRESS_TRACKER.md`, `CURRENT_STATE.md`,
   `COMPLETED_WORK.md`, `PENDING_WORK.md`, `NEXT_ACTIONS.md`, `BUG_TRACKER.md`,
   `TECHNICAL_DECISIONS.md`, `AGENT_ACTIVITY.md`, `API_CHANGELOG.md`,
   `FILE_CHANGELOG.md`.
8. Append a `SESSION ID:` block to `SESSION_LOG.md` (what changed, evidence,
   open items).
9. Update `PROJECT_MEMORY.md`: current phase, overall completion (±10 of tracker
   mean — the checker enforces this), last verified checkpoint, last session.
10. Re-run the consistency checker → target 8/8 → commit.

## Agent orchestration workflow (10 specialized agents)

| # | Agent | Responsibility |
|---|---|---|
| 1 | Orchestrator / PM | plan, assign, integrate, memory protocol |
| 2 | Researcher | literature, citations, benchmarks (research/) |
| 3 | Architect | ADRs, module boundaries, API contracts |
| 4 | Backend engineer | detection, tracking, calibration, analytics, pipeline |
| 5 | API engineer | FastAPI routers, WS/MJPEG, job manager |
| 6 | Data engineer | schema, migrations, retention, fixtures |
| 7 | Frontend engineer | design tokens, pages, charts, streams |
| 8 | QA engineer | pytest suites, E2E fixture, evidence file |
| 9 | Technical writer | the 13-doc set, README, changelog |
| 10 | DevOps | Docker, env config, health checks |

Rules for every agent (from `AGENTS.md`): research first, no fabricated numbers,
no mock functionality in production paths, honest uncertainty, update memory at
session end.

## Release workflow

1. `pytest` green → `evaluation/last_test_run.json` written.
2. `npm run build` green (strict `tsc` + Vite).
3. `scripts/check_memory_consistency.py` → 8/8.
4. Bump `CHANGELOG.md`; commit; tag.
