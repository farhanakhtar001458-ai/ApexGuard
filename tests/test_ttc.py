"""TTC (time-to-collision) geometry tests — Hayward definition, constant
velocity extrapolation, honest None on non-collision courses (research §4)."""

from __future__ import annotations

import pytest

from roadguard.analytics.ttc import pair_geometry


def test_head_on_collision_course():
    # A at origin driving +x, B 100 m ahead driving −x, closing 20 m/s
    g = pair_geometry((0.0, 0.0), (10.0, 0.0), (100.0, 0.0), (-10.0, 0.0))
    assert g.collision_course is True
    assert g.distance_m == pytest.approx(100.0)
    assert g.rel_speed_mps == pytest.approx(20.0)
    assert g.ttc_s == pytest.approx(5.0, abs=1e-6)
    assert g.tcpa_s == pytest.approx(5.0, abs=1e-6)
    assert g.dmin_m == pytest.approx(0.0, abs=1e-6)


def test_diverging_has_no_ttc():
    # moving apart → no collision course, TTC honestly None
    g = pair_geometry((0.0, 0.0), (-10.0, 0.0), (100.0, 0.0), (10.0, 0.0))
    assert g.collision_course is False
    assert g.ttc_s is None
    assert g.tcpa_s is None  # diverging → no future CPA


def test_parallel_tracks_no_collision_course():
    # same velocity, 10 m apart → no closing, no CPA collision
    g = pair_geometry((0.0, 0.0), (10.0, 0.0), (0.0, 10.0), (10.0, 0.0))
    assert g.collision_course is False
    assert g.ttc_s is None


def test_perpendicular_miss_outside_radius():
    # crossing paths but far apart at CPA (dmin > radius) → not a collision course
    # A at (0,0) moving +x; B at (50, 30) moving −y. CPA distance = 50 m? compute:
    # s=(50,30), vdiff=(0-10, -8-0)=(-10,-8)… use generous radius check below.
    g = pair_geometry((0.0, 0.0), (10.0, 0.0), (50.0, 30.0), (0.0, -8.0),
                      collision_radius_m=2.0)
    assert g.dmin_m is not None and g.dmin_m > 2.0
    assert g.collision_course is False
    assert g.ttc_s is None


def test_slow_rear_end_ttc_is_large_but_present():
    # B ahead, both +x, A faster → closing 2 m/s, dist 60 → TTC 30 s (> horizon?)
    g = pair_geometry((0.0, 0.0), (12.0, 0.0), (60.0, 0.0), (10.0, 0.0),
                      max_horizon_s=10.0)
    # tcpa positive & dmin 0 → collision course True, but TTC capped by horizon
    assert g.collision_course is True
    assert g.ttc_s is None or g.ttc_s <= 10.0 + 1e-9


def test_identical_positions_do_not_crash():
    g = pair_geometry((5.0, 5.0), (1.0, 0.0), (5.0, 5.0), (-1.0, 0.0))
    assert g.distance_m == pytest.approx(0.0)
    # degenerate geometry handled without exception
    assert g.rel_speed_mps == pytest.approx(2.0)


def test_conflict_point_is_on_a_trajectory():
    g = pair_geometry((0.0, 0.0), (10.0, 0.0), (100.0, 0.0), (-10.0, 0.0))
    assert g.conflict_point is not None
    cx, cy = g.conflict_point
    # both reach the conflict point at tcpa
    assert cx == pytest.approx(50.0, abs=1e-6)
    assert cy == pytest.approx(0.0, abs=1e-6)
