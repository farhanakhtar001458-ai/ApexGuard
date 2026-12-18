"""Time-To-Collision (TTC) and Closest-Point-of-Approach geometry.

Definitions (research/literature_review.md §3.2, [R11][R12]):
  * separation vector  s  = p_B − p_A                     (road plane, metres)
  * closing rate        c  = −(s·ṡ)/|s|                   (ṡ = v_B − v_A); c > 0 ⇒ approaching
  * Hayward TTC        = |s| / c                          (distance ÷ closing rate)
  * CPA time           t* = −(s·ṡ)/|ṡ|²                   (constant-velocity extrapolation)
  * CPA distance       dmin = |s + ṡ·t*|
  * collision course   ⇔ closing AND dmin ≤ collision_radius (TTC is otherwise undefined —
                       reporting a number without a collision course would be wrong [R11][R14])

All outputs are estimates under the constant-velocity assumption; they are NOT predictions
of driver behaviour.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from roadguard.config import settings


@dataclass(frozen=True)
class PairGeometry:
    distance_m: float
    rel_speed_mps: float          # |v_A − v_B|
    closing_rate_mps: float       # >0 when approaching
    collision_course: bool
    ttc_s: Optional[float]        # None when not on a collision course
    tcpa_s: Optional[float]       # time to closest approach (None if diverging)
    dmin_m: Optional[float]       # closest distance under extrapolation
    conflict_point: Optional[tuple[float, float]] = None  # world coords of CPA


def pair_geometry(
    p_a: tuple[float, float],
    v_a: tuple[float, float],
    p_b: tuple[float, float],
    v_b: tuple[float, float],
    collision_radius_m: Optional[float] = None,
    max_horizon_s: Optional[float] = None,
) -> PairGeometry:
    radius = collision_radius_m if collision_radius_m is not None else settings.ttc_collision_radius_m
    horizon = max_horizon_s if max_horizon_s is not None else settings.ttc_max_horizon_s

    sx = p_b[0] - p_a[0]
    sy = p_b[1] - p_a[1]
    dist = float((sx * sx + sy * sy) ** 0.5)

    vdx = v_b[0] - v_a[0]
    vdy = v_b[1] - v_a[1]
    vdiff = float((vdx * vdx + vdy * vdy) ** 0.5)

    # rate of change of distance: (s·ṡ)/|s|
    if dist > 1e-9:
        closing = -(sx * vdx + sy * vdy) / dist
    else:
        closing = 0.0

    rel_speed = float(((v_a[0] - v_b[0]) ** 2 + (v_a[1] - v_b[1]) ** 2) ** 0.5)

    # closest point of approach under constant velocity
    tcpa: Optional[float] = None
    dmin: Optional[float] = None
    conflict: Optional[tuple[float, float]] = None
    if vdiff > 1e-9:
        t_star = -(sx * vdx + sy * vdy) / (vdiff * vdiff)
        if t_star > 0:
            tcpa = float(t_star)
            cx = sx + vdx * t_star
            cy = sy + vdy * t_star
            dmin = float((cx * cx + cy * cy) ** 0.5)
            conflict = (p_a[0] + v_a[0] * t_star, p_a[1] + v_a[1] * t_star)

    on_course = bool(closing > 1e-6 and tcpa is not None and dmin is not None and dmin <= radius)

    ttc: Optional[float] = None
    if on_course and closing > 1e-6:
        ttc = dist / closing
        if ttc > horizon:
            # too far out to be operationally meaningful — still a collision course
            ttc = horizon
    if not on_course:
        ttc = None

    return PairGeometry(
        distance_m=dist,
        rel_speed_mps=rel_speed,
        closing_rate_mps=float(max(0.0, closing)),
        collision_course=on_course,
        ttc_s=round(ttc, 3) if ttc is not None else None,
        tcpa_s=round(tcpa, 3) if tcpa is not None else None,
        dmin_m=round(dmin, 3) if dmin is not None else None,
        conflict_point=(round(conflict[0], 2), round(conflict[1], 2)) if conflict else None,
    )
