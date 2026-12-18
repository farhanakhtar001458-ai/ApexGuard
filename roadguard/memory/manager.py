"""Project Memory Manager — reads project_memory/ files and verifies them against reality.

Design rule (memory accuracy): progress displayed to the user is derived from
PROGRESS_TRACKER.md + independent repository/test/git checks — never from claims alone.
`consistency_report()` is the memory consistency checker required by the brief.
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from roadguard.config import settings
from roadguard.schemas import ConsistencyReport, MemoryOverview, ModuleProgress

MEMORY_DIR: Path = settings.project_memory_dir

ALLOWED_FILES = {
    "PROJECT_MEMORY.md", "CURRENT_STATE.md", "PROGRESS_TRACKER.md", "COMPLETED_WORK.md",
    "PENDING_WORK.md", "BUG_TRACKER.md", "TECHNICAL_DECISIONS.md", "AGENT_ACTIVITY.md",
    "SESSION_LOG.md", "NEXT_ACTIONS.md", "API_CHANGELOG.md", "FILE_CHANGELOG.md",
}

# module name (as in PROGRESS_TRACKER) → files that must exist if status == VERIFIED
VERIFIED_ARTIFACTS: dict[str, list[str]] = {
    "Research": ["research/README.md", "research/references.md"],
    "Object detection": ["roadguard/detection/detector.py", "tests/test_detection.py"],
    "Object tracking": ["roadguard/tracking/bytetrack.py", "tests/test_tracking.py"],
    "Camera calibration": ["roadguard/calibration/homography.py", "tests/test_calibration.py"],
    "TTC prediction": ["roadguard/analytics/ttc.py", "tests/test_ttc.py"],
    "PET prediction": ["roadguard/analytics/pet.py", "tests/test_pet.py"],
    "Risk scoring": ["roadguard/analytics/risk.py", "tests/test_risk.py"],
    "Backend APIs": ["roadguard/server/app.py", "tests/test_api.py"],
    "Database": ["roadguard/db/models.py", "tests/test_database.py"],
    "Frontend dashboard": ["frontend/src/App.tsx"],
    "Live monitoring": ["roadguard/routers/stream.py"],
    "Camera management": ["roadguard/routers/cameras.py"],
    "Conflict intelligence": ["roadguard/routers/events.py"],
    "Analytics": ["roadguard/routers/analytics.py"],
    "Event history": ["roadguard/routers/events.py"],
    "Calibration Studio": ["roadguard/routers/calibration.py"],
    "Video analysis": ["roadguard/routers/analysis.py"],
    "System health": ["roadguard/routers/system.py"],
    "Documentation": ["README.md", "ARCHITECTURE.md", "API_DOCUMENTATION.md"],
    "Integration testing": ["tests/test_pipeline_e2e.py"],
}

MANDATORY_DOCS = [
    "README.md", "AGENTS.md", "ARCHITECTURE.md", "API_DOCUMENTATION.md",
    "DATABASE_SCHEMA.md", "FEATURES.md", "WORKFLOW.md", "DEVELOPMENT_LOG.md",
    "CHANGELOG.md", "CONTRIBUTING.md", "TESTING.md", "ROADMAP.md", ".env.example",
]


def _read(name: str) -> str:
    p = MEMORY_DIR / name
    if not p.exists():
        return ""
    return p.read_text(encoding="utf-8", errors="replace")


def list_memory_files() -> list[dict[str, Any]]:
    out = []
    if not MEMORY_DIR.exists():
        return out
    for p in sorted(MEMORY_DIR.rglob("*.md")):
        out.append({
            "name": str(p.relative_to(MEMORY_DIR)),
            "size": p.stat().st_size,
            "modified": datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat(),
        })
    return out


def read_file(name: str) -> str:
    """Safe reader: only files inside project_memory/ (no traversal)."""
    if name not in ALLOWED_FILES and not name.startswith("memory_archive/"):
        if "/" in name and not name.startswith("memory_archive/"):
            raise ValueError("file not allowed")
    p = (MEMORY_DIR / name).resolve()
    if not str(p).startswith(str(MEMORY_DIR.resolve())):
        raise ValueError("path traversal rejected")
    if not p.exists():
        raise FileNotFoundError(name)
    return p.read_text(encoding="utf-8", errors="replace")


# --------------------------------------------------------------------------- parsing
def parse_progress(text: str) -> list[ModuleProgress]:
    """Parse the PROGRESS_TRACKER.md markdown table."""
    mods: list[ModuleProgress] = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 5:
            continue
        if cells[0].lower() in {"#", "no", "s.no"} or set(cells[0]) <= {"-"}:
            continue
        # accept both (num, module, agent, status, pct, updated) and (module, agent, status, pct, updated)
        try:
            if len(cells) >= 6 and cells[0].isdigit():
                module, agent, status, pct = cells[1], cells[2], cells[3], cells[4]
                updated = cells[5] if len(cells) > 5 else ""
            else:
                module, agent, status, pct = cells[0], cells[1], cells[2], cells[3]
                updated = cells[4] if len(cells) > 4 else ""
            if status.upper() not in {
                "NOT_STARTED", "RESEARCHING", "PLANNED", "IN_PROGRESS",
                "IMPLEMENTED", "TESTING", "VERIFIED", "BLOCKED", "PARTIAL",
            }:
                continue
            mods.append(ModuleProgress(
                module=module, agent=agent, status=status.upper(),
                pct=max(0, min(100, int(float(pct)))), updated=updated,
            ))
        except (ValueError, IndexError):
            continue
    return mods


def _field(text: str, key: str) -> str:
    """Extract `- **Key:** value` or `- Key: value`."""
    pat = re.compile(rf"^[-*]\s*\**{re.escape(key)}\**:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
    m = pat.search(text)
    return m.group(1).strip() if m else ""


def overview() -> MemoryOverview:
    progress_text = _read("PROGRESS_TRACKER.md")
    master = _read("PROJECT_MEMORY.md")
    modules = parse_progress(progress_text)
    overall = round(sum(m.pct for m in modules) / len(modules), 1) if modules else 0.0
    claimed = _field(master, "Overall completion")
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", claimed)
    if m:
        claimed_pct = float(m.group(1))
        # displayed value is the tracker-derived one; claims are exposed separately
        overall = overall  # tracker wins (evidence-based rule)
    completed = sum(1 for x in modules if x.status == "VERIFIED")
    pending = sum(1 for x in modules if x.status in {"NOT_STARTED", "PLANNED", "IN_PROGRESS",
                                                     "RESEARCHING", "BLOCKED", "PARTIAL", "TESTING",
                                                     "IMPLEMENTED"})
    bugs_text = _read("BUG_TRACKER.md")
    open_bugs = len(re.findall(r"\|\s*(OPEN|NEW|CONFIRMED)\s*\|", bugs_text, re.IGNORECASE))
    return MemoryOverview(
        overall_pct=overall,
        phase=_field(master, "Current development phase") or _field(master, "Phase") or "unknown",
        last_checkpoint=_field(master, "Last verified checkpoint") or "none recorded",
        last_session=_field(master, "Last session") or _latest_session_id(),
        modules=modules,
        completed_count=completed,
        pending_count=pending,
        open_bugs=open_bugs,
    )


def _latest_session_id() -> str:
    text = _read("SESSION_LOG.md")
    ids = re.findall(r"SESSION ID:\s*(.+)", text)
    return ids[-1].strip() if ids else "none"


def latest_session() -> dict[str, str]:
    text = _read("SESSION_LOG.md")
    blocks = re.split(r"(?m)^(?=SESSION ID:)", text)
    blocks = [b for b in blocks if b.strip().startswith("SESSION ID:")]
    if not blocks:
        return {}
    b = blocks[-1]
    return {
        "raw": b.strip()[:8000],
        "id": (_field(b, "SESSION ID") or b.splitlines()[0].split(":", 1)[-1].strip()),
    }


def agent_activity() -> list[dict[str, str]]:
    """Parse AGENT_ACTIVITY.md table rows."""
    text = _read("AGENT_ACTIVITY.md")
    rows: list[dict[str, str]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 3:
            continue
        if cells[0].lower() in {"agent", "#", "no"} or set(cells[0]) <= {"-"}:
            continue
        rows.append({"agent": cells[0], "task": cells[1], "status": cells[2],
                     "last_activity": cells[3] if len(cells) > 3 else ""})
    return rows


# --------------------------------------------------------------------------- consistency checker
def _git(*args: str) -> str:
    try:
        return subprocess.check_output(
            ["git", *args], cwd=settings.project_memory_dir.parent,
            text=True, timeout=10, stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:  # noqa: BLE001
        return ""


def consistency_report() -> ConsistencyReport:
    """Compare documented progress against the actual repository, tests and git history."""
    checks: list[dict[str, Any]] = []
    root = settings.project_memory_dir.parent

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": ok, "detail": detail})

    # 1) mandatory docs
    missing_docs = [d for d in MANDATORY_DOCS
                    if not (root / d).exists() or (root / d).stat().st_size < 40]
    add("mandatory_docs", not missing_docs,
        "all present" if not missing_docs else f"missing/empty: {missing_docs}")

    # 2) memory files
    missing_mem = [f for f in ALLOWED_FILES if not (MEMORY_DIR / f).exists()]
    add("memory_files", not missing_mem,
        "all present" if not missing_mem else f"missing: {missing_mem}")

    # 3) VERIFIED modules must have their artifacts
    mods = parse_progress(_read("PROGRESS_TRACKER.md"))
    bad: list[str] = []
    for m in mods:
        if m.status != "VERIFIED":
            continue
        for path in VERIFIED_ARTIFACTS.get(m.module, []):
            if not (root / path).exists():
                bad.append(f"{m.module}→{path}")
    add("verified_artifacts", not bad,
        "all VERIFIED modules have artifacts" if not bad else f"missing: {bad}")

    # 4) git reality
    commits = _git("rev-list", "--count", "HEAD")
    branch = _git("rev-parse", "--abbrev-ref", "HEAD")
    add("git_history", bool(commits and commits != "0"),
        f"branch={branch or '?'} commits={commits or '0'}")

    # 5) test evidence (written by the QA agent — never fabricated by this checker)
    test_json = root / "evaluation" / "last_test_run.json"
    if test_json.exists():
        try:
            data = json.loads(test_json.read_text())
            ok = bool(data.get("passed")) and int(data.get("failures", 1)) == 0
            add("test_evidence", ok,
                f"{data.get('passed', '?')} · {data.get('tests', '?')} tests · "
                f"{data.get('failures', '?')} failures · {data.get('ran_at', '?')}")
        except Exception as exc:  # noqa: BLE001
            add("test_evidence", False, f"unreadable: {exc}")
    else:
        add("test_evidence", False, "evaluation/last_test_run.json not found (tests not run)")

    # 6) progress claim vs tracker
    master = _read("PROJECT_MEMORY.md")
    claimed = _field(master, "Overall completion")
    m = re.search(r"(\d+(?:\.\d+)?)\s*%", claimed)
    if m and mods:
        claimed_pct = float(m.group(1))
        actual = sum(x.pct for x in mods) / len(mods)
        ok = abs(claimed_pct - actual) <= 10.0
        add("progress_claim", ok,
            f"claimed {claimed_pct:.0f}% vs tracker {actual:.0f}% (tolerance 10)")
    else:
        add("progress_claim", False, "Overall completion field missing or no tracker rows")

    # 7) model weights (or fetch path) present
    weights = settings.models_dir / settings.detector_weights
    fetch = root / "scripts" / "fetch_models.sh"
    add("model_artifacts", weights.exists() or fetch.exists(),
        "weights present" if weights.exists() else
        ("fetch script present (weights not installed)" if fetch.exists() else "no weights, no fetch script"))

    # 8) frontend build present (warn-level but counted)
    dist = root / "frontend" / "dist" / "index.html"
    add("frontend_build", dist.exists(),
        "dist present" if dist.exists() else "frontend/dist not built (npm run build)")

    passed = sum(1 for c in checks if c["ok"])
    return ConsistencyReport(
        checked_at=datetime.now(timezone.utc),
        ok=passed == len(checks),
        checks=checks,
        score=round(passed / len(checks), 3) if checks else 0.0,
    )
