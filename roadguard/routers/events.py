"""Conflict event history: filters, detail, status changes, evidence, CSV export."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from roadguard.db.database import get_db
from roadguard.db.models import ConflictEvent
from roadguard.schemas import (
    ConflictEventDetail,
    ConflictEventOut,
    EventListResponse,
    EventStatus,
    EventTrajectoryPoint,
    RiskBreakdown,
)

router = APIRouter()


def _event_out(row: ConflictEvent) -> ConflictEventOut:
    return ConflictEventOut(
        id=row.id,
        camera_id=row.camera_id,
        job_id=row.job_id,
        started_at=row.started_at,
        ended_at=row.ended_at,
        tracks=row.tracks_json or [],
        metrics=row.metrics_json or {},
        risk=RiskBreakdown(**(row.risk_json or {})),
        status=EventStatus(row.status),
        evidence_available=bool(row.evidence_path and Path(row.evidence_path).exists()),
        frame_start=row.frame_start or 0,
        frame_end=row.frame_end or 0,
        created_at=row.created_at,
    )


def _filtered(
    db: Session,
    camera_id: Optional[int] = None,
    risk: Optional[str] = None,
    status: Optional[str] = None,
    days: Optional[int] = None,
    job_id: Optional[str] = None,
    cls: Optional[str] = None,
):
    q = select(ConflictEvent)
    if camera_id is not None:
        q = q.where(ConflictEvent.camera_id == camera_id)
    if status:
        q = q.where(ConflictEvent.status == status)
    if job_id:
        q = q.where(ConflictEvent.job_id == job_id)
    if days:
        cut = datetime.now(timezone.utc) - timedelta(days=days)
        q = q.where(ConflictEvent.created_at >= cut)
    rows = list(db.execute(q.order_by(ConflictEvent.started_at.desc())).scalars().all())
    if risk:
        rows = [r for r in rows if (r.risk_json or {}).get("category") == risk.upper()]
    if cls:
        rows = [r for r in rows if any(t.get("cls") == cls for t in (r.tracks_json or []))]
    return rows


@router.get("/events", response_model=EventListResponse)
def list_events(
    camera_id: Optional[int] = None,
    risk: Optional[str] = None,
    status: Optional[str] = None,
    days: Optional[int] = None,
    job_id: Optional[str] = None,
    cls: Optional[str] = None,
    page: int = 1,
    page_size: int = 25,
    sort: str = "started_at",
    order: str = "desc",
    db: Session = Depends(get_db),
) -> EventListResponse:  # noqa: B008
    rows = _filtered(db, camera_id, risk, status, days, job_id, cls)
    reverse = order == "desc"
    if sort == "risk":
        rows.sort(key=lambda r: (r.risk_json or {}).get("total", 0), reverse=reverse)
    elif sort == "ttc":
        rows.sort(
            key=lambda r: (r.metrics_json or {}).get("min_ttc_s") is None,
            reverse=False,
        )
        rows.sort(
            key=lambda r: (r.metrics_json or {}).get("min_ttc_s") or 999, reverse=reverse
        )
    else:
        rows.sort(key=lambda r: r.started_at, reverse=reverse)
    total = len(rows)
    start = max(0, (max(1, page) - 1) * page_size)
    page_rows = rows[start:start + page_size]
    return EventListResponse(
        items=[_event_out(r) for r in page_rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/events/{event_id}", response_model=ConflictEventDetail)
def event_detail(event_id: str, db: Session = Depends(get_db)) -> ConflictEventDetail:  # noqa: B008
    row = db.get(ConflictEvent, event_id)
    if row is None:
        raise HTTPException(404, "event not found")
    base = _event_out(row)
    traj = [
        EventTrajectoryPoint(**p) for p in (row.trajectory_json or [])
    ]
    return ConflictEventDetail(
        **base.model_dump(),
        trajectory=traj,
        explanation=list(row.explanation_json or []),
    )


@router.patch("/events/{event_id}/status", response_model=ConflictEventOut)
def set_status(event_id: str, status: str, db: Session = Depends(get_db)) -> ConflictEventOut:  # noqa: B008
    if status not in {s.value for s in EventStatus}:
        raise HTTPException(422, f"invalid status '{status}'")
    row = db.get(ConflictEvent, event_id)
    if row is None:
        raise HTTPException(404, "event not found")
    row.status = status
    db.commit()
    db.refresh(row)
    return _event_out(row)


@router.get("/events/{event_id}/evidence")
def event_evidence(event_id: str, db: Session = Depends(get_db)) -> FileResponse:  # noqa: B008
    row = db.get(ConflictEvent, event_id)
    if row is None:
        raise HTTPException(404, "event not found")
    if not row.evidence_path or not Path(row.evidence_path).exists():
        raise HTTPException(404, "no evidence clip for this event")
    return FileResponse(row.evidence_path, media_type="video/mp4",
                        filename=f"roadguard_event_{event_id}.mp4")


@router.get("/events/{event_id}/thumb")
def event_thumb(event_id: str, db: Session = Depends(get_db)) -> Response:  # noqa: B008
    row = db.get(ConflictEvent, event_id)
    if row is None:
        raise HTTPException(404, "event not found")
    if not row.evidence_thumb or not Path(row.evidence_thumb).exists():
        raise HTTPException(404, "no thumbnail")
    return Response(content=Path(row.evidence_thumb).read_bytes(), media_type="image/jpeg")


@router.get("/export/events.csv")
def export_events_csv(
    camera_id: Optional[int] = None,
    risk: Optional[str] = None,
    status: Optional[str] = None,
    days: Optional[int] = None,
    db: Session = Depends(get_db),
) -> StreamingResponse:  # noqa: B008
    rows = list(reversed(_filtered(db, camera_id, risk, status, days)))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([
        "event_id", "started_at", "ended_at", "camera_id", "job_id",
        "track_ids", "classes", "min_ttc_s", "min_pet_s", "min_distance_m",
        "max_rel_speed_kmh", "risk_total", "risk_category", "risk_confidence",
        "ttc_points", "pet_points", "distance_points", "rel_speed_points",
        "status", "evidence_available",
    ])
    for r in rows:
        risk_j = r.risk_json or {}
        m = r.metrics_json or {}
        w.writerow([
            r.id,
            r.started_at.isoformat() if r.started_at else "",
            r.ended_at.isoformat() if r.ended_at else "",
            r.camera_id or "",
            r.job_id or "",
            ";".join(str(t.get("track_id")) for t in (r.tracks_json or [])),
            ";".join(t.get("cls", "") for t in (r.tracks_json or [])),
            m.get("min_ttc_s", ""),
            m.get("min_pet_s", ""),
            m.get("min_distance_m", ""),
            m.get("max_rel_speed_kmh", ""),
            risk_j.get("total", ""),
            risk_j.get("category", ""),
            risk_j.get("confidence", ""),
            risk_j.get("ttc_points", ""),
            risk_j.get("pet_points", ""),
            risk_j.get("distance_points", ""),
            risk_j.get("rel_speed_points", ""),
            r.status,
            bool(r.evidence_path and Path(r.evidence_path).exists()),
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=roadguard_events.csv"},
    )
