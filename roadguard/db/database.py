"""Database engine, session management, retention purge.

SQLite in WAL mode: concurrent readers (API) + single writer (analysis jobs).
The database file lives in data/ — restarting the app never loses history.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from roadguard.config import ensure_dirs, settings
from roadguard.db.models import Base, ConflictEvent, TrackRecord

log = logging.getLogger("roadguard.db")

_engine: Engine | None = None
_SessionFactory: sessionmaker | None = None


def get_engine() -> Engine:
    global _engine, _SessionFactory
    if _engine is None:
        ensure_dirs()
        url = f"sqlite:///{settings.db_path}"
        _engine = create_engine(
            url,
            connect_args={"check_same_thread": False, "timeout": 30},
            future=True,
        )

        @event.listens_for(_engine, "connect")
        def _set_pragmas(dbapi_conn, _rec):  # noqa: ANN001
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

        _SessionFactory = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)
    return _engine


def get_session_factory() -> sessionmaker:
    get_engine()
    assert _SessionFactory is not None
    return _SessionFactory


def init_db() -> None:
    """Create tables if they don't exist (idempotent)."""
    Base.metadata.create_all(get_engine())
    log.info("database ready: %s", settings.db_path)


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional scope; commits on success, rolls back on error."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Iterator[Session]:
    """FastAPI dependency."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def db_ok() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False


def db_size_mb() -> float:
    p: Path = settings.db_path
    if not p.exists():
        return 0.0
    total = p.stat().st_size
    for suffix in ("-wal", "-shm"):
        q = Path(str(p) + suffix)
        if q.exists():
            total += q.stat().st_size
    return round(total / (1024 * 1024), 2)


def purge_retention(now: datetime | None = None) -> dict[str, int]:
    """Delete rows/files beyond configured retention (DPDP purpose limitation)."""
    now = now or datetime.now(timezone.utc)
    purged = {"events": 0, "tracks": 0, "uploads": 0, "evidence": 0}
    try:
        with session_scope() as s:
            ev_cut = now - timedelta(days=settings.events_retention_days)
            purged["events"] = s.query(ConflictEvent).filter(
                ConflictEvent.created_at < ev_cut).delete()
            tr_cut = now - timedelta(days=settings.events_retention_days)
            purged["tracks"] = s.query(TrackRecord).filter(
                TrackRecord.created_at < tr_cut).delete()
        # files
        for folder, days, key in (
            (settings.uploads_dir, settings.upload_retention_days, "uploads"),
            (settings.evidence_dir, settings.evidence_retention_days, "evidence"),
        ):
            if not folder.exists():
                continue
            cut = now.timestamp() - days * 86400
            for f in folder.iterdir():
                try:
                    if f.is_file() and f.stat().st_mtime < cut:
                        f.unlink()
                        purged[key] += 1
                except OSError:
                    continue
    except Exception as exc:  # noqa: BLE001 — retention must never crash startup
        log.warning("retention purge failed: %s", exc)
    return purged
