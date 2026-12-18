"""Pytest configuration.

- Puts the repo root on sys.path (tests import `roadguard` directly).
- Redirects the database to a dedicated test file so tests never touch the
  developer's runtime data (`data/roadguard.db` is used by the live server).
- Records REAL test results into `evaluation/last_test_run.json` after every
  run — this file is the evidence consumed by the project-memory consistency
  checker. Numbers come from pytest itself; nothing is fabricated.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Must be set before any roadguard import (config singleton reads it once).
TEST_DB = ROOT / "data" / "test_roadguard.db"
os.environ["ROADGUARD_DB_PATH"] = str(TEST_DB)
os.environ.setdefault("ROADGUARD_DATA_DIR", str(ROOT / "data"))


def pytest_sessionstart(session) -> None:  # noqa: ARG001
    """Fresh test database + schema for every session."""
    for suffix in ("", "-wal", "-shm", "-journal"):
        p = Path(str(TEST_DB) + suffix)
        if p.exists():
            p.unlink()
    # create tables (the FastAPI lifespan only runs inside a `with TestClient`
    # block, so tests must ensure the schema exists themselves)
    from roadguard.db.database import init_db  # noqa: PLC0415

    init_db()


def pytest_sessionfinish(session, exitstatus) -> None:  # noqa: ARG001
    """Write evaluation/last_test_run.json from this session's real counts."""
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    tests = getattr(session, "testscollected", None)
    passed = failures = errors = 0
    if reporter is not None:
        stats = reporter.stats
        passed = len(stats.get("passed", []))
        failures = len(stats.get("failed", []))
        errors = len(stats.get("error", []))
    # fall back: count from terminal phases if reporter missing
    if reporter is None:
        passed = getattr(session, "testspassed", 0) or 0
        failures = getattr(session, "testsfailed", 0) or 0

    payload = {
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "command": "pytest",
        "tests": int(tests) if tests is not None else passed + failures + errors,
        "passed": passed,
        "failures": failures,
        "errors": errors,
        "exit_code": int(exitstatus),
        "passed_flag": bool(exitstatus == 0 and failures == 0 and errors == 0),
        # `passed` key required by the memory consistency checker:
        # it reads data["passed"] as a BOOLEAN and data["failures"] as int.
    }
    # NOTE: checker does: ok = bool(data.get("passed")) and int(data.get("failures", 1)) == 0
    # → store boolean in `passed`, integer counts under `tests`/`failures`.
    out = {
        "ran_at": payload["ran_at"],
        "command": payload["command"],
        "passed": payload["passed_flag"],
        "tests": payload["tests"] if payload["tests"] else passed,
        "passed_count": passed,
        "failures": failures,
        "errors": errors,
        "exit_code": payload["exit_code"],
    }
    eval_dir = ROOT / "evaluation"
    eval_dir.mkdir(parents=True, exist_ok=True)
    (eval_dir / "last_test_run.json").write_text(
        json.dumps(out, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"\n[conftest] evaluation/last_test_run.json written: "
        f"{out['tests']} tests, {out['passed_count']} passed, "
        f"{out['failures']} failures, {out['errors']} errors"
    )
