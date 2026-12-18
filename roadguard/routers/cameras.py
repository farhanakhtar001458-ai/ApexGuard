"""Camera management: CRUD + connection diagnostics."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from roadguard.db.database import get_db
from roadguard.db.models import Camera
from roadguard.pipeline.sources import SourceError, open_source
from roadguard.schemas import CameraIn, CameraOut, CameraTestResult

router = APIRouter()


def _out(row: Camera) -> CameraOut:
    return CameraOut.model_validate(row)


@router.get("/cameras", response_model=list[CameraOut])
def list_cameras(db: Session = Depends(get_db)) -> list[CameraOut]:  # noqa: B008
    rows = db.execute(select(Camera).order_by(Camera.id)).scalars().all()
    return [_out(r) for r in rows]


@router.post("/cameras", response_model=CameraOut, status_code=201)
def create_camera(body: CameraIn, db: Session = Depends(get_db)) -> CameraOut:  # noqa: B008
    if body.source_type.value == "rtsp" and not body.source_uri.startswith("rtsp"):
        raise HTTPException(422, "RTSP camera requires an rtsp:// source_uri")
    if body.source_type.value == "file" and not body.source_uri:
        raise HTTPException(422, "file camera requires a source_uri (video path)")
    row = Camera(**body.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return _out(row)


@router.get("/cameras/{camera_id}", response_model=CameraOut)
def get_camera(camera_id: int, db: Session = Depends(get_db)) -> CameraOut:  # noqa: B008
    row = db.get(Camera, camera_id)
    if row is None:
        raise HTTPException(404, "camera not found")
    return _out(row)


@router.put("/cameras/{camera_id}", response_model=CameraOut)
def update_camera(camera_id: int, body: CameraIn, db: Session = Depends(get_db)) -> CameraOut:  # noqa: B008
    row = db.get(Camera, camera_id)
    if row is None:
        raise HTTPException(404, "camera not found")
    for k, v in body.model_dump().items():
        setattr(row, k, v)
    db.commit()
    db.refresh(row)
    return _out(row)


@router.delete("/cameras/{camera_id}", status_code=204)
def delete_camera(camera_id: int, db: Session = Depends(get_db)) -> None:  # noqa: B008
    row = db.get(Camera, camera_id)
    if row is None:
        raise HTTPException(404, "camera not found")
    db.delete(row)
    db.commit()


@router.post("/cameras/{camera_id}/test", response_model=CameraTestResult)
def test_camera(camera_id: int, db: Session = Depends(get_db)) -> CameraTestResult:  # noqa: B008
    """Open the source, grab one frame, report real diagnostics."""
    row = db.get(Camera, camera_id)
    if row is None:
        raise HTTPException(404, "camera not found")
    try:
        src = open_source(row.source_type, row.source_uri)
        try:
            frame = src.read()
            if frame is None:
                row.status = "error"
                row.status_detail = "connected but no frames"
                db.commit()
                return CameraTestResult(ok=False, detail="connected but no frames returned")
            row.status = "online"
            row.status_detail = "test ok"
            row.last_seen = datetime.now(timezone.utc)
            db.commit()
            return CameraTestResult(
                ok=True,
                detail=f"{src.describe()} — frame {frame.image.shape[1]}x{frame.image.shape[0]}",
                width=src.width or frame.image.shape[1],
                height=src.height or frame.image.shape[0],
                fps=src.fps,
            )
        finally:
            src.release()
    except SourceError as exc:
        row.status = "offline"
        row.status_detail = str(exc)
        db.commit()
        return CameraTestResult(ok=False, detail=str(exc))
    except Exception as exc:  # noqa: BLE001 — report, don't 500
        row.status = "error"
        row.status_detail = str(exc)[:300]
        db.commit()
        return CameraTestResult(ok=False, detail=str(exc))
