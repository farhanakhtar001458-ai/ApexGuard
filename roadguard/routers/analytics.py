"""Analytics & insights — every number is computed from persisted RoadGuard data."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional

import numpy as np
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from roadguard.db.database import get_db
from roadguard.db.models import AnalysisJob, CalibrationProfile, Camera, ConflictEvent, TrackRecord
from roadguard.schemas import AnalyticsSummary, SeriesPoint, SeriesResponse
from roadguard.server.jobs import job_manager
from roadguard.server.live import hub

router = APIRouter()

RISK_CATS = ("HIGH", "MEDIUM", "LOW")


def _aware(dt: datetime | None) -> datetime | None:
    """SQLite returns naive datetimes — normalise to UTC for comparisons."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _risk_cat(row: ConflictEvent) -> str:
    return (row.risk_json or {}).get("category", "LOW")


def _risk_total(row: ConflictEvent) -> float:
    return float((row.risk_json or {}).get("total", 0.0))


@router.get("/analytics/summary", response_model=AnalyticsSummary)
def summary(
    days: int = 7,
    camera_id: Optional[int] = None,
    db: Session = Depends(get_db),
) -> AnalyticsSummary:  # noqa: B008
    cut = datetime.now(timezone.utc) - timedelta(days=days)
    q = select(ConflictEvent).where(ConflictEvent.created_at >= cut)
    if camera_id is not None:
        q = q.where(ConflictEvent.camera_id == camera_id)
    events = list(db.execute(q).scalars().all())

    ttc_vals = [e.metrics_json.get("min_ttc_s") for e in events
                if e.metrics_json and e.metrics_json.get("min_ttc_s") is not None]
    pet_vals = [e.metrics_json.get("min_pet_s") for e in events
                if e.metrics_json and e.metrics_json.get("min_pet_s") is not None]

    cams = db.execute(select(Camera).where(Camera.enabled.is_(True))).scalars().all()
    cam_active = sum(1 for c in cams if c.status == "online")

    tracks = db.execute(
        select(TrackRecord).where(TrackRecord.created_at >= cut)
    ).scalars().all()
    speeds = [t.median_speed_kmh for t in tracks if t.median_speed_kmh is not None]

    # current live road users (sum across running job stats)
    current_users = 0
    for jid in job_manager.list_running():
        st = hub.stats(jid) or {}
        current_users += int(st.get("active_now", 0) or 0)

    return AnalyticsSummary(
        events_total=len(events),
        events_high=sum(1 for e in events if _risk_cat(e) == "HIGH"),
        events_medium=sum(1 for e in events if _risk_cat(e) == "MEDIUM"),
        events_low=sum(1 for e in events if _risk_cat(e) == "LOW"),
        avg_risk=round(float(np.mean([_risk_total(e) for e in events])), 1) if events else 0.0,
        min_ttc_observed=round(min(ttc_vals), 2) if ttc_vals else None,
        min_pet_observed=round(min(pet_vals), 2) if pet_vals else None,
        cameras_active=cam_active,
        road_users_current=current_users,
        avg_speed_kmh=round(float(np.mean(speeds)), 1) if speeds else 0.0,
        period_start=cut,
        period_end=datetime.now(timezone.utc),
    )


@router.get("/analytics/overview")
def overview(db: Session = Depends(get_db)) -> dict:
    """Command Center payload — real values only."""
    now = datetime.now(timezone.utc)
    cut24 = now - timedelta(hours=24)
    cut7 = now - timedelta(days=7)

    events = list(db.execute(
        select(ConflictEvent).where(ConflictEvent.created_at >= cut7)
    ).scalars().all())
    events_24 = [e for e in events if _aware(e.created_at) and _aware(e.created_at) >= cut24]

    cams = list(db.execute(select(Camera)).scalars().all())
    jobs = list(db.execute(
        select(AnalysisJob).order_by(AnalysisJob.created_at.desc()).limit(10)
    ).scalars().all())

    # live state from running jobs
    live_users = 0
    live_fps: list[float] = []
    for jid in job_manager.list_running():
        st = hub.stats(jid) or {}
        live_users += int(st.get("active_now", 0) or 0)
        if st.get("proc_fps"):
            live_fps.append(float(st["proc_fps"]))

    # traffic activity trend (frames processed per day, last 7 days) — from jobs
    trend: dict[str, int] = defaultdict(int)
    for j in db.execute(
        select(AnalysisJob).where(AnalysisJob.created_at >= cut7,
                                  AnalysisJob.status.in_(["completed", "running"]))
    ).scalars().all():
        trend[j.created_at.strftime("%Y-%m-%d")] += int(j.frames_done or 0)

    # risk distribution (7d)
    dist = {c: 0 for c in RISK_CATS}
    for e in events:
        dist[_risk_cat(e)] = dist.get(_risk_cat(e), 0) + 1

    recent = events[:6] if events else list(db.execute(
        select(ConflictEvent).order_by(ConflictEvent.created_at.desc()).limit(6)
    ).scalars().all())

    high_open = sum(1 for e in events_24 if _risk_cat(e) == "HIGH" and e.status == "open")

    return {
        "system": {
            "cameras_total": len(cams),
            "cameras_online": sum(1 for c in cams if c.status == "online"),
            "jobs_running": job_manager.active_count(),
            "processing_fps": round(float(np.mean(live_fps)), 1) if live_fps else None,
        },
        "traffic": {
            "road_users_current": live_users,
            "avg_speed_kmh": summary(db=db).avg_speed_kmh,
            "frames_processed_7d": sum(trend.values()),
            "activity_trend": [{"bucket": k, "value": v} for k, v in sorted(trend.items())],
        },
        "risk": {
            "high_risk_24h": high_open,
            "events_7d": len(events),
            "distribution": [{"bucket": k, "value": v} for k, v in dist.items()],
            "avg_risk_7d": round(float(np.mean([_risk_total(e) for e in events])), 1)
            if events else 0.0,
        },
        "recent_events": [
            {
                "id": e.id,
                "started_at": e.started_at.isoformat(),
                "camera_id": e.camera_id,
                "classes": [t.get("cls") for t in (e.tracks_json or [])],
                "risk": e.risk_json,
                "metrics": {k: (e.metrics_json or {}).get(k)
                            for k in ("min_ttc_s", "min_pet_s", "min_distance_m")},
                "status": e.status,
            }
            for e in recent
        ],
        "recent_jobs": [
            {"id": j.id, "label": j.label, "status": j.status,
             "progress": j.progress, "events": j.events_total,
             "created_at": j.created_at.isoformat()}
            for j in jobs
        ],
        "camera_availability": [
            {"id": c.id, "name": c.name, "status": c.status, "enabled": c.enabled,
             "detail": c.status_detail}
            for c in cams
        ],
        "generated_at": now.isoformat(),
    }


def _parse_days(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=max(1, min(days, 365)))


@router.get("/analytics/series", response_model=SeriesResponse)
def series(
    type: str,  # noqa: A002
    days: int = 7,
    camera_id: Optional[int] = None,
    db: Session = Depends(get_db),
) -> SeriesResponse:  # noqa: B008
    cut = _parse_days(days)

    if type == "risk_trend":
        events = list(db.execute(
            select(ConflictEvent).where(ConflictEvent.created_at >= cut)
        ).scalars().all())
        if camera_id is not None:
            events = [e for e in events if e.camera_id == camera_id]
        buckets: dict[str, list[float]] = defaultdict(list)
        for e in events:
            buckets[e.created_at.strftime("%Y-%m-%d")].append(_risk_total(e))
        pts = [SeriesPoint(bucket=k, value=round(float(np.mean(v)), 1))
               for k, v in sorted(buckets.items())]
        return SeriesResponse(series="risk_trend", unit="avg risk score", points=pts)

    if type == "hourly":
        events = list(db.execute(
            select(ConflictEvent).where(ConflictEvent.created_at >= cut)
        ).scalars().all())
        if camera_id is not None:
            events = [e for e in events if e.camera_id == camera_id]
        hours = defaultdict(int)
        for e in events:
            hours[e.started_at.hour if e.started_at else 0] += 1
        pts = [SeriesPoint(bucket=f"{h:02d}:00", value=hours.get(h, 0)) for h in range(24)]
        return SeriesResponse(series="hourly", unit="events", points=pts)

    if type == "class_dist":
        q = select(TrackRecord).where(TrackRecord.created_at >= cut)
        if camera_id is not None:
            q = q.where(TrackRecord.camera_id == camera_id)
        rows = db.execute(q).scalars().all()
        counts: dict[str, int] = defaultdict(int)
        for r in rows:
            counts[r.cls] += 1
        pts = [SeriesPoint(bucket=k, value=v) for k, v in sorted(counts.items(),
                                                                 key=lambda x: -x[1])]
        return SeriesResponse(series="class_dist", unit="tracks", points=pts)

    if type == "speed_dist":
        q = select(TrackRecord).where(TrackRecord.created_at >= cut,
                                      TrackRecord.median_speed_kmh.is_not(None))
        if camera_id is not None:
            q = q.where(TrackRecord.camera_id == camera_id)
        rows = db.execute(q).scalars().all()
        edges = [0, 10, 20, 30, 40, 50, 60, 80, 200]
        labels = ["0-10", "10-20", "20-30", "30-40", "40-50", "50-60", "60-80", "80+"]
        hist = [0] * len(labels)
        for r in rows:
            v = r.median_speed_kmh or 0
            for i in range(len(labels)):
                if edges[i] <= v < edges[i + 1]:
                    hist[i] += 1
                    break
        pts = [SeriesPoint(bucket=labels[i], value=hist[i]) for i in range(len(labels))]
        return SeriesResponse(series="speed_dist", unit="tracks", points=pts)

    if type in ("ttc_dist", "pet_dist"):
        events = list(db.execute(
            select(ConflictEvent).where(ConflictEvent.created_at >= cut)
        ).scalars().all())
        if camera_id is not None:
            events = [e for e in events if e.camera_id == camera_id]
        key = "min_ttc_s" if type == "ttc_dist" else "min_pet_s"
        edges = [0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 5.0]
        labels = ["0-0.5", "0.5-1", "1-1.5", "1.5-2", "2-3", "3-5"]
        hist = [0] * len(labels)
        missing = 0
        for e in events:
            v = (e.metrics_json or {}).get(key)
            if v is None:
                missing += 1
                continue
            for i in range(len(labels)):
                if edges[i] <= v < edges[i + 1]:
                    hist[i] += 1
                    break
        pts = [SeriesPoint(bucket=labels[i], value=hist[i]) for i in range(len(labels))]
        if missing:
            pts.append(SeriesPoint(bucket="n/a", value=missing))
        return SeriesResponse(series=type, unit="events", points=pts)

    if type == "camera_compare":
        events = list(db.execute(
            select(ConflictEvent).where(ConflictEvent.created_at >= cut)
        ).scalars().all())
        cams = list(db.execute(select(Camera)).scalars().all())
        by_cam: dict[Optional[int], list[ConflictEvent]] = defaultdict(list)
        for e in events:
            by_cam[e.camera_id].append(e)
        pts = []
        for c in cams:
            evs = by_cam.get(c.id, [])
            avg = round(float(np.mean([_risk_total(e) for e in evs])), 1) if evs else 0.0
            pts.append(SeriesPoint(bucket=c.name, value=avg))
        return SeriesResponse(series="camera_compare", unit="avg risk", points=pts)

    from fastapi import HTTPException

    raise HTTPException(422, f"unknown series type '{type}'")
