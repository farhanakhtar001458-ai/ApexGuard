"""Video upload + analysis job lifecycle."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import cv2
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy import select
from sqlalchemy.orm import Session

from roadguard.config import ensure_dirs, settings
from roadguard.db.database import get_db
from roadguard.db.models import AnalysisJob, Camera, ConflictEvent, TrackRecord
from roadguard.pipeline.sources import SourceError, open_source
from roadguard.schemas import (
    AnalysisJobCreate,
    AnalysisJobOut,
    ConflictEventOut,
    EventStatus,
    RiskBreakdown,
    RiskCategory,
)
from roadguard.server.jobs import job_manager
from roadguard.server.live import hub

router = APIRouter()

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def _job_out(job: AnalysisJob) -> AnalysisJobOut:
    return AnalysisJobOut(
        id=job.id,
        camera_id=job.camera_id,
        source=job.source,
        label=job.label,
        status=job.status,  # type: ignore[arg-type]
        progress=job.progress or 0.0,
        frames_total=job.frames_total or 0,
        frames_done=job.frames_done or 0,
        fps_processing=job.fps_processing,
        detections_total=job.detections_total or 0,
        tracks_total=job.tracks_total or 0,
        events_total=job.events_total or 0,
        error=job.error or "",
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        result=job.result_json,
    )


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


# --------------------------------------------------------------------------- upload
@router.post("/videos/upload")
async def upload_video(file: UploadFile = File(...)) -> dict:  # noqa: B008
    """Persist an uploaded video and probe its real metadata."""
    ensure_dirs()
    if not file.filename:
        raise HTTPException(422, "missing filename")
    ext = Path(file.filename).suffix.lower()
    if ext not in {".mp4", ".avi", ".mov", ".mkv", ".m4v", ".webm"}:
        raise HTTPException(415, f"unsupported video type '{ext}' (mp4/avi/mov/mkv/m4v/webm)")
    safe = _SAFE_NAME.sub("_", Path(file.filename).name)[:80]
    dest = settings.uploads_dir / f"{uuid.uuid4().hex[:8]}_{safe}"
    size = 0
    with dest.open("wb") as fh:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > 2 * 1024 * 1024 * 1024:
                fh.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(413, "video exceeds 2 GB limit")
            fh.write(chunk)
    if size == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(422, "empty file")

    meta: dict = {"path": str(dest), "filename": safe, "size_bytes": size}
    try:
        cap = cv2.VideoCapture(str(dest))
        if cap.isOpened():
            fps = cap.get(cv2.CAP_PROP_FPS)
            n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            meta.update({
                "fps": round(float(fps), 2) if fps and fps > 0 else None,
                "frames": max(0, n),
                "width": w,
                "height": h,
                "duration_s": round(n / fps, 2) if fps and fps > 0 and n else None,
            })
            cap.release()
    except Exception:  # noqa: BLE001 — metadata is best-effort
        pass
    return meta


# --------------------------------------------------------------------------- jobs
@router.post("/analysis/jobs", response_model=AnalysisJobOut, status_code=201)
def create_job(body: AnalysisJobCreate, db: Session = Depends(get_db)) -> AnalysisJobOut:  # noqa: B008
    source_kind = "file"
    source_uri = body.video_path or ""
    label = body.label

    if body.camera_id is not None:
        cam = db.get(Camera, body.camera_id)
        if cam is None:
            raise HTTPException(404, "camera not found")
        if not cam.enabled:
            raise HTTPException(409, "camera is disabled")
        source_kind = str(cam.source_type)  # plain string column (file|rtsp|webcam)
        source_uri = cam.source_uri
        label = label or f"camera:{cam.name}"
        if body.config.calibration_profile_id is None:
            body.config.calibration_profile_id = cam.calibration_profile_id
    else:
        if not source_uri:
            raise HTTPException(422, "provide camera_id or video_path")
        p = Path(source_uri)
        if not p.is_absolute():
            p = (settings.uploads_dir / p.name) if (settings.uploads_dir / p.name).exists() else p
        if not p.exists():
            raise HTTPException(404, f"video not found: {source_uri}")
        source_uri = str(p)
        label = label or f"upload:{p.name}"

    job_id = job_manager.submit(source_kind, source_uri, body.camera_id, body.config, label)
    job = db.get(AnalysisJob, job_id)
    assert job is not None
    return _job_out(job)


@router.get("/analysis/jobs", response_model=list[AnalysisJobOut])
def list_jobs(
    status: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db),
) -> list[AnalysisJobOut]:  # noqa: B008
    q = select(AnalysisJob).order_by(AnalysisJob.created_at.desc()).limit(min(limit, 200))
    if status:
        q = q.where(AnalysisJob.status == status)
    rows = db.execute(q).scalars().all()
    return [_job_out(r) for r in rows]


@router.get("/analysis/jobs/{job_id}", response_model=AnalysisJobOut)
def get_job(job_id: str, db: Session = Depends(get_db)) -> AnalysisJobOut:  # noqa: B008
    job = db.get(AnalysisJob, job_id)
    if job is None:
        raise HTTPException(404, "job not found")
    # live overlay: merge freshest hub stats
    out = _job_out(job)
    live = hub.stats(job_id)
    if live and job.status == "running":
        out.progress = live.get("progress", out.progress)
        out.frames_done = live.get("frames_done", out.frames_done)
        out.events_total = live.get("events_total", out.events_total)
    return out


@router.post("/analysis/jobs/{job_id}/cancel", response_model=AnalysisJobOut)
def cancel_job(job_id: str, db: Session = Depends(get_db)) -> AnalysisJobOut:  # noqa: B008
    job = db.get(AnalysisJob, job_id)
    if job is None:
        raise HTTPException(404, "job not found")
    if job.status in {"completed", "failed", "cancelled"}:
        raise HTTPException(409, f"job already {job.status}")
    job_manager.cancel(job_id)
    job = db.get(AnalysisJob, job_id)
    assert job is not None
    return _job_out(job)


@router.get("/analysis/jobs/{job_id}/events", response_model=list[ConflictEventOut])
def job_events(job_id: str, db: Session = Depends(get_db)) -> list[ConflictEventOut]:  # noqa: B008
    if db.get(AnalysisJob, job_id) is None:
        raise HTTPException(404, "job not found")
    rows = db.execute(
        select(ConflictEvent).where(ConflictEvent.job_id == job_id)
        .order_by(ConflictEvent.started_at)
    ).scalars().all()
    return [_event_out(r) for r in rows]


@router.get("/analysis/jobs/{job_id}/tracks")
def job_tracks(job_id: str, db: Session = Depends(get_db)) -> list[dict]:  # noqa: B008
    rows = db.execute(
        select(TrackRecord).where(TrackRecord.job_id == job_id).order_by(TrackRecord.track_id)
    ).scalars().all()
    return [
        {
            "track_id": r.track_id,
            "cls": r.cls,
            "t_start": r.t_start,
            "t_end": r.t_end,
            "samples": r.samples,
            "median_speed_kmh": r.median_speed_kmh,
            "max_speed_kmh": r.max_speed_kmh,
        }
        for r in rows
    ]


@router.get("/analysis/jobs/{job_id}/frame")
def job_latest_frame(job_id: str) -> dict:
    """Latest annotated frame (base64) — used by the UI before WS connects."""
    b64 = hub.latest_jpeg_b64(job_id)
    if b64 is None:
        raise HTTPException(404, "no frame yet")
    return {"jpeg_b64": b64, "stats": hub.stats(job_id)}


@router.get("/analysis/live-jobs")
def live_jobs() -> list[dict]:
    """Running/queued jobs with camera binding — Live Monitoring picker."""
    ids = job_manager.list_running()
    return [{"job_id": j, "channel": j} for j in ids]
