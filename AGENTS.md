# AGENTS.md — Rules for AI agents working on this repository

This file is binding for every agent session (root orchestrator and specialized
sub-agents). Non-compliance = work rejected at review.

## 0. Identity of this project

RoadGuard AI — traffic conflict / near-miss risk platform.
Non-negotiable: **near-miss detection is not collision prediction.** All output,
copy and docs must communicate observed evidence + uncertainty, never guarantees.

## 1. Research first, code second

* No coding until `research/` deliverables exist and the architecture (ADRs) is
  approved for that area.
* Cite sources in `research/references.md` style (`[R1]`…`[R27]`).
* Never fabricate research results, benchmark numbers, test results, completion
  percentages, or agent activity.

## 2. Evidence rules (highest priority)

* **Never** mark a feature BUILT/VERIFIED unless it is actually implemented **and**
  covered by passing tests. Evidence lives in `evaluation/last_test_run.json`
  (written by pytest itself — never hand-edited).
* No mock AI / fake functionality / hardcoded demo analytics in production paths.
  Dev fixtures are allowed only when clearly labelled and only in dev mode.
* Absent data must render as absent (empty states, `n/a`, omitted buckets) —
  never invented zeros, never fabricated GPU/CPU numbers.
* Risk thresholds/weights are **initial defaults** (TTC 50 / PET 30 / distance 10 /
  rel-speed 10; LOW 0–39, MEDIUM 40–69, HIGH 70–100) — always label them as
  requiring validation; never present them as scientifically validated.

## 3. Inspect reality before designing

* Read the actual backend (`roadguard/`) and its endpoints before designing any
  screen; never design features independent of the real architecture.
* Preserve useful existing functionality; never silently skip or remove features.
* Update docs + `CHANGELOG.md` whenever a feature changes.

## 4. UI/UX rules

* Not a generic AI SaaS dashboard. Fixed identity:
  `#101820` background, `#27B6A3` accent, risk colours `#27B77A / #E5A83B / #E45C61`
  reserved for actual risk states, Inter typography, tabular numerals, monospace
  for telemetry (`frontend/src/styles/tokens.css`).
* Every screen maps to real endpoints; every number shown is traceable to an API value.

## 5. Project memory protocol (every session)

* **Start**: read `project_memory/` (`PROJECT_MEMORY.md`, `CURRENT_STATE.md`,
  `PROGRESS_TRACKER.md`, `PENDING_WORK.md`, `NEXT_ACTIONS.md`) and run
  `scripts/check_memory_consistency.py`.
* **End**: update all relevant memory files + append a `SESSION ID:` block to
  `SESSION_LOG.md`; refresh `PROJECT_MEMORY.md` (completion within ±10 % of the
  tracker mean — the checker enforces it). No session without a memory update.

## 6. Testing protocol

* Run `.venv/bin/pytest` before claiming anything works; the suite must be green
  (`passed: true`, `failures: 0`).
* Frontend: `cd frontend && npx tsc --noEmit && npm run build` must pass.
* E2E fixture prerequisites: `scripts/fetch_models.sh`,
  `scripts/make_sample_video.py` (see `TESTING.md`).
* Report failures honestly; do not weaken assertions to make tests pass.

## 7. Honesty guardrails (from research/risks_and_limitations.md §7)

Never claim: guaranteed collision prediction; validated thresholds; platform-level
mAP/IDF1/precision-recall figures; auto/e-rickshaw detection with baseline
weights; multi-tenant security; benchmark parity. State limits plainly, cite
`research/risks_and_limitations.md` when unsure.

## 8. Session log format

```markdown
SESSION ID: <date>-<scope>
- **Objective:** …
- **Changes:** … (files, modules)
- **Evidence:** test counts, build output, checker score, commit ids
- **Open items:** …
- **Next session should:** …
```
