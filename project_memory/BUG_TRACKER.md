# BUG_TRACKER

Status values counted as OPEN by the memory checker: `OPEN`, `NEW`, `CONFIRMED`.
Everything else counts as closed. Every row has a real observation behind it.

| id | summary | severity | status | found_in | fixed_in / notes |
|---|---|---|---|---|---|
| BUG-001 | Conflict events never emitted: interaction dict keyed by `int` but looked up with `tuple`-set semantics — `key[0] not in set_of_tuple_keys` always True → every interaction finalised each frame → 0 events | critical | CLOSED | E2E debug run | `roadguard/analytics/conflicts.py` (`present_ids` fix), commit `a45a354` |
| BUG-002 | Evidence files written under runner-generated id, API served under jobs-event id → 404 on `/events/{id}/evidence` | high | CLOSED | E2E verification | `EmittedEvent.evidence_path` plumbed to jobs, commit `a45a354` |
| BUG-003 | PET=0 false positives from stationary vehicles near the conflict point (zone radius too large) | high | CLOSED | E2E run 3 | `pet_zone_radius_m` 2.5 m in config, commit `a45a354` |
| BUG-004 | PET=None for the designed crossing: conflict point from median CPA votes sat >2.5 m from both paths → occupancy test failed | high | CLOSED | E2E run 4 | `_Interaction.close_pos` (closest-approach midpoint) preferred, commit `a45a354` |
| BUG-005 | Worker threads calling `asyncio.get_event_loop()` → RuntimeError swallowed → WS frames never published from jobs | high | CLOSED | WS debugging | `set_loop`/`_schedule` bridge, commit `a45a354` |
| BUG-006 | Overview endpoint compared naive SQLite datetimes with aware `cut24` → TypeError | medium | CLOSED | API smoke | `_aware()` helper, commit `a45a354` |
| BUG-007 | `source_type.value` accessed on plain str column → AttributeError on camera test | medium | CLOSED | E2E run 1 | `str(cam.source_type)` fix, commit `a45a354` |
| BUG-008 | FastAPI `db: Session = get_db` (bare callable default) did NOT register a dependency → 500s on cameras/calibration | critical | CLOSED | first API smoke | `Depends(get_db)` sed-fix across routers, commit `a45a354` |
| BUG-009 | Vite dev server rejected the preview hostname (403 host allowlist) | medium | CLOSED | frontend preview | `server.allowedHosts: true` in `vite.config.ts`, commit `5210e16` |
| BUG-010 | System Health page mapped `/api/system/model` fields that don't exist (`supported_classes` vs `classes_supported`) → would crash the KV row | medium | CLOSED | test-writing pass | frontend key fixed, commit `5210e16` |
| BUG-011 | Full-frame detection on the 740×416 aerial image found only 2 cars (small objects) | medium | CLOSED | fixture generation | fixture cropped to (120,40,500,340) — production conf defaults deliberately NOT lowered, `scripts/make_sample_video.py` |

**Open bugs: 0** as of 2026-12-18 session 5.
Known non-bug limitations (documented, not bugs): baseline class coverage 6/8,
no browser automation yet, Docker unbuilt in sandbox — see PENDING_WORK.md.
