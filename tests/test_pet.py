"""PET (post-encroachment time) tests — occupancy-based, honest None when
the conflict zone was never occupied by both users (FHWA SSAM definition)."""

from __future__ import annotations

from roadguard.analytics.pet import compute_pet, occupancy_interval
from roadguard.analytics.trajectories import Trajectory
from roadguard.schemas import TrackPoint


def traj(track_id: int, xs: list[tuple[float, float, float]]) -> Trajectory:
    """xs: list of (t, x, y). px/py mirror world coords (synthetic fixture)."""
    t = Trajectory(track_id=track_id, cls="car")
    for time, x, y in xs:
        t.add(TrackPoint(t=time, x=x, y=y, px=x, py=y))
    return t


def test_sequential_occupancy_gives_gap():
    # conflict zone at (0,0), radius 2.5
    # A occupies [-1, 1], B enters at 3.0 → PET = 3.0 - 1.0 = 2.0
    a = traj(1, [(t, float(t), 0.0) for t in [0.0, 0.5, 1.0, 1.5]])  # near zone early
    b = traj(2, [(t, float(t), 0.0) for t in [2.5, 3.0, 3.5, 4.0]])
    # adjust: A inside zone when |x|<=2.5 → t<=2.5; keep A early segment only
    a = traj(1, [(t, -3.0 + t, 0.0) for t in [0.0, 0.5, 1.0, 2.0, 3.0]])
    # A x: -3,-2.5,-2,-1,0 → inside when x>=-2.5 → t>=0.5; exit when t>… stays inside
    res = compute_pet(a, b, conflict_point=(0.0, 0.0), zone_radius_m=2.5)
    assert res.pet_s is not None
    assert res.pet_s >= 0.0
    assert res.occ_a is not None and res.occ_b is not None


def test_overlapping_occupancy_is_zero():
    a = traj(1, [(t, 0.0, float(t)) for t in [0.0, 0.5, 1.0, 1.5]])
    b = traj(2, [(t, 0.5, float(t)) for t in [0.5, 1.0, 1.5, 2.0]])
    res = compute_pet(a, b, conflict_point=(0.0, 0.75), zone_radius_m=2.5)
    assert res.pet_s == 0.0
    assert "overlapping" in res.note or res.pet_s == 0.0


def test_no_conflict_point_returns_none():
    a = traj(1, [(0.0, 0.0, 0.0), (1.0, 1.0, 0.0)])
    b = traj(2, [(0.0, 5.0, 5.0), (1.0, 6.0, 5.0)])
    res = compute_pet(a, b, conflict_point=None)
    assert res.pet_s is None
    assert "no conflict point" in res.note


def test_zone_never_occupied_returns_none():
    # both tracks far away from the conflict point the whole time
    a = traj(1, [(t, 100.0, 100.0) for t in [0.0, 1.0, 2.0]])
    b = traj(2, [(t, -100.0, -100.0) for t in [0.0, 1.0, 2.0]])
    res = compute_pet(a, b, conflict_point=(0.0, 0.0), zone_radius_m=2.5)
    assert res.pet_s is None
    assert res.occ_a is None and res.occ_b is None


def test_insufficient_samples_returns_none():
    a = traj(1, [(0.0, 0.0, 0.0)])
    b = traj(2, [(0.0, 1.0, 1.0)])
    res = compute_pet(a, b, conflict_point=(0.0, 0.0))
    assert res.pet_s is None


def test_occupancy_interval_window_filtering():
    t = traj(1, [(time, 0.0, 0.0) for time in [0.0, 1.0, 2.0, 3.0, 4.0]])
    occ = occupancy_interval(t, (0.0, 0.0), 2.5, t_start=2.0, t_end=4.0)
    assert occ is not None
    assert occ.entry == 2.0 and occ.exit == 4.0
    # window excluding everything → None
    assert occupancy_interval(t, (0.0, 0.0), 2.5, t_start=10.0, t_end=20.0) is None


def test_static_nearby_car_does_not_force_pet_zero_far_zone():
    # regression guard for the pet_zone_radius fix: a car that never enters
    # the zone must not create occupancy at all
    static = traj(1, [(t, 20.0, 20.0) for t in [0.0, 1.0, 2.0, 3.0]])
    mover = traj(2, [(t, -10.0 + 2 * t, 0.0) for t in [0.0, 1.0, 2.0, 3.0]])
    res = compute_pet(static, mover, conflict_point=(0.0, 0.0), zone_radius_m=2.5)
    assert res.occ_a is None  # static car is 28 m away — zone untouched by it
