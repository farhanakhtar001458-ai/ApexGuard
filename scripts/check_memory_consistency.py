#!/usr/bin/env python3
"""Memory consistency checker CLI — compares documented progress against the repo.

Prints the ConsistencyReport as JSON. Exit code 0 = all checks pass, 1 = drift found.
Used by scripts and by tests/test_memory_consistency.py.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from roadguard.memory.manager import consistency_report  # noqa: E402


def main() -> int:
    report = consistency_report()
    print(json.dumps(report.model_dump(mode="json"), indent=2, default=str))
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
