"""Interpretable 0–100 risk scoring from surrogate safety measures.

Model (ADR-009): weighted sum of normalised components with the brief's initial weights
  TTC 50 / PET 30 / distance 10 / relative speed 10  (configurable, unvalidated).

Honesty rules enforced here:
  * a component whose metric is unavailable contributes 0 points AND an explicit factor
    string saying it was unavailable (no silent fabrication);
  * `confidence` measures DATA QUALITY (metric availability, track support, calibration),
    it is NOT a probability of collision;
  * categories LOW/MEDIUM/HIGH are initial thresholds (config), labelled as such in UI/docs.
"""

from __future__ import annotations

from typing import Optional

from roadguard.config import settings
from roadguard.schemas import RiskBreakdown, RiskCategory


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def category_for(total: float) -> RiskCategory:
    if total >= settings.risk_cat_high_min:
        return RiskCategory.HIGH
    if total >= settings.risk_cat_medium_min:
        return RiskCategory.MEDIUM
    return RiskCategory.LOW


def score_risk(
    min_ttc_s: Optional[float],
    min_pet_s: Optional[float],
    min_distance_m: Optional[float],
    max_rel_speed_kmh: Optional[float],
    weights: Optional[dict[str, float]] = None,
    ttc_threshold_s: Optional[float] = None,
    pet_threshold_s: Optional[float] = None,
    confidence_inputs: Optional[dict[str, float]] = None,
) -> RiskBreakdown:
    """Compute the risk breakdown. All inputs are measured minima/maxima from an interaction."""
    w = {
        "ttc": settings.risk_weight_ttc,
        "pet": settings.risk_weight_pet,
        "distance": settings.risk_weight_distance,
        "rel_speed": settings.risk_weight_rel_speed,
    }
    if weights:
        w.update({k: float(v) for k, v in weights.items() if k in w})
    w_total = sum(w.values()) or 1.0

    ttc_thr = ttc_threshold_s if ttc_threshold_s is not None else settings.ttc_conflict_threshold_s
    pet_thr = pet_threshold_s if pet_threshold_s is not None else settings.pet_conflict_threshold_s

    factors: list[str] = []

    # --- TTC component (lower TTC ⇒ more points) ---
    if min_ttc_s is None:
        ttc_pts = 0.0
        factors.append("TTC unavailable (no collision course under constant-velocity extrapolation) → 0 pts")
    else:
        s_ttc = _clamp01((ttc_thr - min_ttc_s) / ttc_thr)
        ttc_pts = w["ttc"] * s_ttc
        factors.append(f"TTC {min_ttc_s:.2f}s vs threshold {ttc_thr:.2f}s → {ttc_pts:.1f}/{w['ttc']:.0f} pts")

    # --- PET component ---
    if min_pet_s is None:
        pet_pts = 0.0
        factors.append("PET unavailable (conflict-zone occupancy not observed) → 0 pts")
    else:
        s_pet = _clamp01((pet_thr - min_pet_s) / pet_thr)
        pet_pts = w["pet"] * s_pet
        factors.append(f"PET {min_pet_s:.2f}s vs threshold {pet_thr:.2f}s → {pet_pts:.1f}/{w['pet']:.0f} pts")

    # --- distance component (smaller min separation ⇒ more points) ---
    ref_dist = settings.conflict_distance_threshold_m
    if min_distance_m is None:
        dist_pts = 0.0
        factors.append("minimum distance unavailable → 0 pts")
    else:
        s_dist = _clamp01((ref_dist - min_distance_m) / ref_dist)
        dist_pts = w["distance"] * s_dist
        factors.append(f"min separation {min_distance_m:.1f}m vs reference {ref_dist:.0f}m → "
                       f"{dist_pts:.1f}/{w['distance']:.0f} pts")

    # --- relative speed component ---
    ref_rel = settings.rel_speed_ref_kmh
    if max_rel_speed_kmh is None:
        rel_pts = 0.0
        factors.append("relative speed unavailable → 0 pts")
    else:
        s_rel = _clamp01(max_rel_speed_kmh / ref_rel)
        rel_pts = w["rel_speed"] * s_rel
        factors.append(f"relative speed {max_rel_speed_kmh:.1f} km/h vs reference {ref_rel:.0f} km/h → "
                       f"{rel_pts:.1f}/{w['rel_speed']:.0f} pts")

    total = (ttc_pts + pet_pts + dist_pts + rel_pts) / w_total * 100.0
    total = round(max(0.0, min(100.0, total)), 1)

    # --- data-quality confidence (NOT crash probability) ---
    ci = confidence_inputs or {}
    availability = [
        1.0 if min_ttc_s is not None else 0.0,
        1.0 if min_pet_s is not None else 0.0,
        1.0 if min_distance_m is not None else 0.0,
        1.0 if max_rel_speed_kmh is not None else 0.0,
    ]
    avail_score = sum(availability) / len(availability)
    track_support = _clamp01(ci.get("track_support", 0.5))       # avg track length factor
    calibration = _clamp01(ci.get("calibration", 1.0))           # 1.0 if calibrated
    persistence = _clamp01(ci.get("persistence", 0.5))           # frames of evidence factor
    confidence = round(0.4 * avail_score + 0.25 * track_support
                       + 0.2 * calibration + 0.15 * persistence, 3)

    return RiskBreakdown(
        total=total,
        category=category_for(total),
        ttc_points=round(ttc_pts, 1),
        pet_points=round(pet_pts, 1),
        distance_points=round(dist_pts, 1),
        rel_speed_points=round(rel_pts, 1),
        weights={k: round(v, 1) for k, v in w.items()},
        confidence=confidence,
        factors=factors,
    )
