"""Road-plane calibration: image pixels → world metres via planar homography.

Method (research/literature_review.md §5, [R15][R16]):
  * operator supplies ≥4 coplanar ground-control points (image px + known world metres)
  * H (3x3) fitted by DLT (cv2.findHomography, RANSAC)
  * validation: extra points → residuals in metres; status VALID/INVALID vs tolerance
  * NEVER assume pixel distances equal real-world distances.
"""

from __future__ import annotations

from typing import Optional

import cv2
import numpy as np

from roadguard.config import settings
from roadguard.schemas import (
    CalibPoint,
    CalibrationStatus,
    CalibrationValidation,
)


def fit_homography(points: list[CalibPoint]) -> np.ndarray:
    """Fit 3x3 H mapping image (px) → world (m). Requires ≥4 points."""
    if len(points) < settings.min_calib_points:
        raise ValueError(f"need at least {settings.min_calib_points} points, got {len(points)}")
    src = np.array([[p.px, p.py] for p in points], dtype=np.float64)
    dst = np.array([[p.x, p.y] for p in points], dtype=np.float64)
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 3.0)
    if H is None:
        raise ValueError("homography estimation failed (degenerate point configuration?)")
    return H


def apply_homography(H: np.ndarray, px: float, py: float) -> tuple[float, float]:
    v = H @ np.array([px, py, 1.0], dtype=np.float64)
    w = v[2]
    if abs(w) < 1e-12:
        raise ValueError("point maps to infinity (on the horizon line)")
    return float(v[0] / w), float(v[1] / w)


def validate_homography(
    H: np.ndarray, points: list[CalibPoint], tolerance_m: Optional[float] = None
) -> CalibrationValidation:
    """Leave-in residuals: reproject every control point, measure error in metres.

    With ≥5 points this is a meaningful check; with exactly 4 the fit is exact by
    construction (residual≈ 0 does NOT prove correctness — operator discipline required,
    see research §5.2).
    """
    tol = tolerance_m if tolerance_m is not None else settings.calib_validation_tolerance_m
    residuals: list[float] = []
    for p in points:
        try:
            x, y = apply_homography(H, p.px, p.py)
        except ValueError:
            residuals.append(float("inf"))
            continue
        residuals.append(float(np.hypot(x - p.x, y - p.y)))
    finite = [r for r in residuals if np.isfinite(r)]
    if not finite:
        return CalibrationValidation(status=CalibrationStatus.INVALID,
                                     notes="all control points map to infinity")
    mean_r = float(np.mean(finite))
    max_r = float(np.max(finite))
    n = len(points)
    if n < 5:
        status = CalibrationStatus.VALID
        notes = ("exact fit on 4 points — residuals are not an accuracy proof; "
                 "add ≥1 extra checkpoint point for validation")
    elif mean_r <= tol:
        status = CalibrationStatus.VALID
        notes = f"mean residual {mean_r:.2f} m ≤ tolerance {tol} m"
    else:
        status = CalibrationStatus.INVALID
        notes = f"mean residual {mean_r:.2f} m > tolerance {tol} m — re-select points"
    return CalibrationValidation(
        status=status,
        mean_residual_m=round(mean_r, 3),
        max_residual_m=round(max_r, 3),
        residuals_m=[round(r, 3) for r in residuals],
        notes=notes,
    )


def world_distance(H: np.ndarray, p1: tuple[float, float], p2: tuple[float, float]) -> float:
    a = apply_homography(H, *p1)
    b = apply_homography(H, *p2)
    return float(np.hypot(a[0] - b[0], a[1] - b[1]))


def h_to_list(H: np.ndarray) -> list[list[float]]:
    return [[float(v) for v in row] for row in H]


def h_from_list(rows: list[list[float]]) -> np.ndarray:
    return np.array(rows, dtype=np.float64)
