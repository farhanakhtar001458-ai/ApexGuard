"""Runtime settings: risk thresholds, detection thresholds, retention.

Values persist in the `settings` table and are applied to the live process on PUT.
Risk weights remain CONFIGURABLE but must be validated on labelled data before being
called calibrated (research/risks §1.3).
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from sqlalchemy.orm import Session
from fastapi import Depends

from roadguard.config import settings as cfg
from roadguard.db.database import get_db, session_scope
from roadguard.db.models import Setting
from roadguard.schemas import SettingsIn, SettingsOut

router = APIRouter()

STORE_KEY = "runtime"


def _stored() -> dict:
    with session_scope() as s:
        row = s.get(Setting, STORE_KEY)
        return dict(row.value_json) if row else {}


def _current() -> SettingsOut:
    st = _stored()
    return SettingsOut(
        risk_weights={
            "ttc": float(st.get("risk_weight_ttc", cfg.risk_weight_ttc)),
            "pet": float(st.get("risk_weight_pet", cfg.risk_weight_pet)),
            "distance": float(st.get("risk_weight_distance", cfg.risk_weight_distance)),
            "rel_speed": float(st.get("risk_weight_rel_speed", cfg.risk_weight_rel_speed)),
        },
        ttc_threshold_s=float(st.get("ttc_conflict_threshold_s", cfg.ttc_conflict_threshold_s)),
        pet_threshold_s=float(st.get("pet_conflict_threshold_s", cfg.pet_conflict_threshold_s)),
        risk_categories={
            "medium_min": float(st.get("risk_cat_medium_min", cfg.risk_cat_medium_min)),
            "high_min": float(st.get("risk_cat_high_min", cfg.risk_cat_high_min)),
        },
        det_conf_threshold=float(st.get("det_conf_threshold", cfg.det_conf_threshold)),
        det_iou_threshold=float(st.get("det_iou_threshold", cfg.det_iou_threshold)),
        upload_retention_days=int(st.get("upload_retention_days", cfg.upload_retention_days)),
        evidence_retention_days=int(st.get("evidence_retention_days", cfg.evidence_retention_days)),
        events_retention_days=int(st.get("events_retention_days", cfg.events_retention_days)),
        baseline_classes=list(cfg.baseline_classes),
        supported_classes=list(cfg.supported_classes),
        model_file=cfg.detector_weights,
        model_status="loaded" if _model_loaded() else "missing — run scripts/fetch_models.sh",
    )


def _model_loaded() -> bool:
    from roadguard.detection.detector import try_get_detector

    det, _ = try_get_detector()
    return det is not None


@router.get("/settings", response_model=SettingsOut)
def get_settings() -> SettingsOut:
    return _current()


@router.put("/settings", response_model=SettingsOut)
def update_settings(body: SettingsIn, db: Session = Depends(get_db)) -> SettingsOut:  # noqa: B008
    st = _stored()
    mapping: dict[str, Optional[float]] = {}
    if body.risk_weights is not None:
        allowed = {"ttc", "pet", "distance", "rel_speed"}
        unknown = set(body.risk_weights) - allowed
        if unknown:
            raise HTTPException(422, f"unknown risk weights: {sorted(unknown)}")
        if any(v < 0 for v in body.risk_weights.values()):
            raise HTTPException(422, "risk weights must be ≥ 0")
        mapping.update({
            "risk_weight_ttc": body.risk_weights.get("ttc"),
            "risk_weight_pet": body.risk_weights.get("pet"),
            "risk_weight_distance": body.risk_weights.get("distance"),
            "risk_weight_rel_speed": body.risk_weights.get("rel_speed"),
        })
    if body.ttc_threshold_s is not None:
        if not 0 < body.ttc_threshold_s <= 10:
            raise HTTPException(422, "ttc threshold must be in (0, 10] seconds")
        mapping["ttc_conflict_threshold_s"] = body.ttc_threshold_s
    if body.pet_threshold_s is not None:
        if not 0 < body.pet_threshold_s <= 15:
            raise HTTPException(422, "pet threshold must be in (0, 15] seconds")
        mapping["pet_conflict_threshold_s"] = body.pet_threshold_s
    if body.risk_categories is not None:
        med = body.risk_categories.get("medium_min")
        high = body.risk_categories.get("high_min")
        if med is not None:
            if not 0 < med < 100:
                raise HTTPException(422, "medium_min must be in (0,100)")
            mapping["risk_cat_medium_min"] = med
        if high is not None:
            if not 0 < high <= 100:
                raise HTTPException(422, "high_min must be in (0,100]")
            mapping["risk_cat_high_min"] = high
        if med is not None and high is not None and med >= high:
            raise HTTPException(422, "medium_min must be < high_min")
    if body.det_conf_threshold is not None:
        if not 0 < body.det_conf_threshold < 1:
            raise HTTPException(422, "confidence threshold must be in (0,1)")
        mapping["det_conf_threshold"] = body.det_conf_threshold
        cfg.det_conf_threshold = body.det_conf_threshold
    if body.det_iou_threshold is not None:
        if not 0 < body.det_iou_threshold < 1:
            raise HTTPException(422, "IoU threshold must be in (0,1)")
        mapping["det_iou_threshold"] = body.det_iou_threshold
        cfg.det_iou_threshold = body.det_iou_threshold
    if body.upload_retention_days is not None:
        mapping["upload_retention_days"] = float(body.upload_retention_days)
    if body.evidence_retention_days is not None:
        mapping["evidence_retention_days"] = float(body.evidence_retention_days)
    if body.events_retention_days is not None:
        mapping["events_retention_days"] = float(body.events_retention_days)

    st.update({k: v for k, v in mapping.items() if v is not None})
    with session_scope() as s:
        row = s.get(Setting, STORE_KEY)
        if row is None:
            row = Setting(key=STORE_KEY, value_json=st)
            s.add(row)
        else:
            row.value_json = st

    # apply to live process
    for k, v in mapping.items():
        if v is None:
            continue
        if k in {"upload_retention_days", "evidence_retention_days", "events_retention_days"}:
            setattr(cfg, k, int(v))
        else:
            setattr(cfg, k, v)

    return _current()
