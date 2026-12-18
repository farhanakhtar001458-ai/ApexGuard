# NEXT_ACTIONS — ordered queue for the next session

1. **Docker verification** (Agent-10): on a Docker-capable host run
   `docker compose up --build`; confirm backend `/api/health` 200, frontend 200,
   volume-mounted `data/`; then flip Deployment row in PROGRESS_TRACKER to
   VERIFIED with the evidence noted in SESSION_LOG.
2. **Browser click-through QA** (Agent-8): exercise all 11 pages against a live
   backend — record pass/fail per page in SESSION_LOG; then consider a
   Playwright smoke suite (tracker row 24).
3. **WS/MJPEG browser verification** (Agent-7/8): confirm frame cadence ≈
   `live_stream_fps`, end-of-job message, MJPEG fallback.
4. **Full-suite re-run + checker** before any status flips:
   `.venv/bin/pytest && .venv/bin/python scripts/check_memory_consistency.py`.
5. **Roadmap items** only after 1–4: fine-tuned detector data prep, threshold
   validation study plan (rows 23, 26).

Rules: no status change without evidence; update memory at session end
(`AGENTS.md` §5); never mark VERIFIED without the matching test passing.
