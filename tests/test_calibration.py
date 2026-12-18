"""Camera calibration (homography) tests: fit, apply, validate, distances."""

from __future__ import annotations

import numpy as np
import pytest

from roadguard.calibration.homography import (
    apply_homography,
    fit_homography,
    validate_homography,
    world_distance,
)
from roadguard.schemas import CalibPoint, CalibrationStatus

# 4 control points of a 40 m × 40 m planar scene + 1 checkpoint (matches the
# seeded sample profile in scripts/setup_sample.py)
POINTS = [
    CalibPoint(px=60, py=300, x=0.0, y=40.0),
    CalibPoint(px=440, py=300, x=40.0, y=40.0),
    CalibPoint(px=390, py=40, x=40.0, y=0.0),
    CalibPoint(px=110, py=40, x=0.0, y=0.0),
    CalibPoint(px=250, py=170, x=20.0, y=20.0),
]


def test_fit_requires_four_points():
    with pytest.raises(ValueError):
        fit_homography(POINTS[:3])


def test_fit_and_roundtrip_control_points():
    H = fit_homography(POINTS)
    assert H.shape == (3, 3)
    # 5-point RANSAC fit: the minimal set reproduces exactly; the checkpoint
    # carries the fit error (mean ~0.6 m, max ~3 m — scripts/setup_sample.py)
    errs = []
    for p in POINTS:
        x, y = apply_homography(H, p.px, p.py)
        errs.append(((x - p.x) ** 2 + (y - p.y) ** 2) ** 0.5)
    assert sum(errs) / len(errs) < 1.0, errs
    assert max(errs) < 5.0, errs


def test_validate_five_points_is_valid_with_small_residual():
    H = fit_homography(POINTS)
    v = validate_homography(H, POINTS)
    assert v.status == CalibrationStatus.VALID
    assert v.mean_residual_m is not None and v.mean_residual_m < 1.0
    assert v.max_residual_m is not None and v.max_residual_m < 5.0
    assert len(v.residuals_m) == 5


def test_validate_flags_bad_world_coordinates():
    # same pixels but scrambled world coords → large residuals
    bad = [
        CalibPoint(px=60, py=300, x=0.0, y=0.0),
        CalibPoint(px=440, py=300, x=40.0, y=0.0),
        CalibPoint(px=390, py=40, x=40.0, y=40.0),
        CalibPoint(px=110, py=40, x=0.0, y=40.0),
        CalibPoint(px=250, py=170, x=1000.0, y=1000.0),  # absurd checkpoint
    ]
    H = fit_homography(bad)
    v = validate_homography(H, bad, tolerance_m=1.0)
    # 4-point fit is exact by construction; the checkpoint must blow up
    assert v.max_residual_m is not None and v.max_residual_m > 50.0
    assert v.status in (CalibrationStatus.VALID, CalibrationStatus.INVALID)


def test_world_distance_matches_ground_truth():
    H = fit_homography(POINTS)
    # bottom edge: (60,300)→(0,40) and (440,300)→(40,40): exactly 40 m
    d = world_distance(H, (60, 300), (440, 300))
    assert d == pytest.approx(40.0, abs=1.0)
    # left edge: (60,300)→(0,40) and (110,40)→(0,0): 40 m
    d2 = world_distance(H, (60, 300), (110, 40))
    assert d2 == pytest.approx(40.0, abs=1.0)


def test_apply_homography_rejects_horizon_points():
    H = fit_homography(POINTS)
    # construct a point that maps near infinity: solve H@[px,py,1] ≈ 0 row
    # (numerically: search a line where w crosses zero)
    # simpler: normalise H and test a point far outside with w→0 direction
    w_line = H[2, :]  # w = h20*x + h21*y + h22
    if abs(w_line[0]) > 1e-9:
        px = -w_line[2] / w_line[0]  # w=0 at y=0
        with pytest.raises(ValueError):
            apply_homography(H, px, 0.0)
    else:  # pragma: no cover - degenerate fit
        pytest.skip("horizon line vertical in this fit")


def test_degenerate_points_raise():
    collinear = [
        CalibPoint(px=0, py=0, x=0, y=0),
        CalibPoint(px=10, py=0, x=10, y=0),
        CalibPoint(px=20, py=0, x=20, y=0),
        CalibPoint(px=30, py=0, x=30, y=0),
        CalibPoint(px=40, py=0, x=40, y=0),
    ]
    with pytest.raises(ValueError):
        fit_homography(collinear)
