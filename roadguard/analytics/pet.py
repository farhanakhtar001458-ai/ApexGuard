"""Post-Encroachment Time (PET) from calibrated occupancy of a conflict zone.

Definition (research/literature_review.md §3.3, [R11][R13]):
  PET = time between road user A *leaving* a conflict point/area and road user B
  *arriving* at it (min over the interaction). PET = 0 ⇒ simultaneous occupancy
  (collision-scale event). PET is applicable even without evasive action, unlike TTC.

Implementation:
  * conflict point = CPA location of the pair (or geometric crossing estimate);
  * each track has an occupancy interval [entry, exit] = times its position is within
    `zone_radius` of the conflict point (first entry → last exit within the window);
  * sequential occupancy → PET = second_entry − first_exit (≥ 0);
  * overlapping occupancy → PET = 0.
  * missing/noisy trajectories → PET = None (never fabricated).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from roadguard.config import settings
from roadguard.analytics.trajectories import Trajectory


@dataclass(frozen=True)
class Occupancy:
    entry: float
    exit: float


@dataclass(frozen=True)
class PetResult:
    pet_s: Optional[float]
    zone_radius_m: float
    conflict_point: Optional[tuple[float, float]]
    occ_a: Optional[Occupancy]
    occ_b: Optional[Occupancy]
    note: str = ""


def occupancy_interval(
    traj: Trajectory, center: tuple[float, float], radius: float,
    t_start: Optional[float] = None, t_end: Optional[float] = None,
) -> Optional[Occupancy]:
    """First→last time the track's position lies within `radius` of `center`."""
    pts = [p for p in traj.points if (t_start is None or p.t >= t_start)
           and (t_end is None or p.t <= t_end)]
    inside = [p.t for p in pts
              if (p.x - center[0]) ** 2 + (p.y - center[1]) ** 2 <= radius * radius]
    if not inside:
        return None
    return Occupancy(entry=min(inside), exit=max(inside))


def compute_pet(
    traj_a: Trajectory,
    traj_b: Trajectory,
    conflict_point: Optional[tuple[float, float]],
    zone_radius_m: Optional[float] = None,
    window: Optional[tuple[float, float]] = None,
) -> PetResult:
    """Minimum PET for a pair w.r.t. a conflict point.

    Returns PetResult with pet_s=None when it cannot be computed honestly
    (no conflict point, no occupancy, insufficient data).
    """
    radius = zone_radius_m if zone_radius_m is not None else settings.pet_zone_radius_m
    if conflict_point is None:
        return PetResult(None, radius, None, None, None,
                         note="no conflict point (no CPA) — PET unavailable")
    if len(traj_a) < 2 or len(traj_b) < 2:
        return PetResult(None, radius, conflict_point, None, None,
                         note="insufficient trajectory samples — PET unavailable")

    occ_a = occupancy_interval(traj_a, conflict_point, radius,
                               window[0] if window else None, window[1] if window else None)
    occ_b = occupancy_interval(traj_b, conflict_point, radius,
                               window[0] if window else None, window[1] if window else None)
    if occ_a is None or occ_b is None:
        return PetResult(None, radius, conflict_point, occ_a, occ_b,
                         note="conflict zone never occupied by both users — PET unavailable")

    # simultaneous occupancy → 0; otherwise gap between exit of first and entry of second
    if occ_a.entry <= occ_b.exit and occ_b.entry <= occ_a.exit:
        pet = 0.0
        note = "overlapping occupancy of conflict zone"
    else:
        if occ_a.exit <= occ_b.entry:
            pet = occ_b.entry - occ_a.exit
        else:
            pet = occ_a.entry - occ_b.exit
        note = "sequential occupancy"
    return PetResult(
        pet_s=round(max(0.0, pet), 3),
        zone_radius_m=radius,
        conflict_point=conflict_point,
        occ_a=occ_a,
        occ_b=occ_b,
        note=note,
    )
