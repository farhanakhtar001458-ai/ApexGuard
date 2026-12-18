"""Calibration profiles: create/validate/update/delete; homography recomputed on save."""

from __future__ import annotations

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from roadguard.calibration.homography import fit_homography, h_to_list, validate_homography
from roadguard.db.database import get_db
from roadguard.db.models import CalibrationProfile
from roadguard.schemas import (
    CalibrationProfileIn,
    CalibrationProfileOut,
    CalibrationStatus,
    CalibrationValidation,
)

router = APIRouter()


def _out(row: CalibrationProfile) -> CalibrationProfileOut:
    return CalibrationProfileOut(
        id=row.id,
        name=row.name,
        camera_id=row.camera_id,
        status=CalibrationStatus(row.status),
        points=[p for p in (row.points_json or [])],
        homography=row.homography_json,
        validation=CalibrationValidation(**(row.validation_json or {"status": row.status})),
        notes=row.notes or "",
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _validate_body(body: CalibrationProfileIn) -> tuple[list, CalibrationValidation, list]:
    from roadguard.schemas import CalibPoint

    points = body.points if isinstance(body.points[0], CalibPoint) else [
        CalibPoint(**p) for p in body.points
    ]
    if len(points) < 4:
        raise HTTPException(422, "at least 4 ground-control points are required")
    try:
        H = fit_homography(points)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    val = validate_homography(H, points)
    return H, val, points


@router.post("/calibration/profiles", response_model=CalibrationProfileOut, status_code=201)
def create_profile(body: CalibrationProfileIn, db: Session = Depends(get_db)) -> CalibrationProfileOut:  # noqa: B008
    H, val, points = _validate_body(body)
    row = CalibrationProfile(
        name=body.name,
        camera_id=body.camera_id,
        status=val.status.value,
        points_json=[p.model_dump() for p in points],
        homography_json=h_to_list(H),
        validation_json=val.model_dump(mode="json"),
        notes=body.notes,
        image_width=body.image_width,
        image_height=body.image_height,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _out(row)


@router.get("/calibration/profiles", response_model=list[CalibrationProfileOut])
def list_profiles(db: Session = Depends(get_db)) -> list[CalibrationProfileOut]:  # noqa: B008
    rows = db.execute(select(CalibrationProfile).order_by(CalibrationProfile.id)).scalars().all()
    return [_out(r) for r in rows]


@router.get("/calibration/profiles/{profile_id}", response_model=CalibrationProfileOut)
def get_profile(profile_id: int, db: Session = Depends(get_db)) -> CalibrationProfileOut:  # noqa: B008
    row = db.get(CalibrationProfile, profile_id)
    if row is None:
        raise HTTPException(404, "profile not found")
    return _out(row)


@router.put("/calibration/profiles/{profile_id}/validate", response_model=CalibrationProfileOut)
def revalidate(profile_id: int, body: CalibrationProfileIn, db: Session = Depends(get_db)) -> CalibrationProfileOut:  # noqa: B008
    row = db.get(CalibrationProfile, profile_id)
    if row is None:
        raise HTTPException(404, "profile not found")
    H, val, points = _validate_body(body)
    row.name = body.name
    row.camera_id = body.camera_id
    row.status = val.status.value
    row.points_json = [p.model_dump() for p in points]
    row.homography_json = h_to_list(H)
    row.validation_json = val.model_dump(mode="json")
    row.notes = body.notes
    db.commit()
    db.refresh(row)
    return _out(row)


@router.delete("/calibration/profiles/{profile_id}", status_code=204)
def delete_profile(profile_id: int, db: Session = Depends(get_db)) -> None:  # noqa: B008
    row = db.get(CalibrationProfile, profile_id)
    if row is None:
        raise HTTPException(404, "profile not found")
    db.delete(row)
    db.commit()


@router.post("/calibration/preview")
def preview(body: CalibrationProfileIn) -> dict:
    """Fit + validate without saving (Calibration Studio live feedback)."""
    H, val, _ = _validate_body(body)
    return {"validation": val.model_dump(mode="json"), "homography": h_to_list(H)}
