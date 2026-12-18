"""Calibration profile helpers: build, persist-ready serialization, ground-plane mapping."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from roadguard.calibration.homography import (
    apply_homography,
    fit_homography,
    h_to_list,
    validate_homography,
)
from roadguard.schemas import (
    CalibPoint,
    CalibrationProfileIn,
    CalibrationStatus,
    CalibrationValidation,
)


@dataclass
class Calibration:
    """In-memory calibration usable by the pipeline."""

    points: list[CalibPoint]
    H: np.ndarray
    validation: CalibrationValidation
    name: str = ""
    notes: str = ""
    image_width: Optional[int] = None
    image_height: Optional[int] = None

    @classmethod
    def from_points(cls, req: CalibrationProfileIn) -> "Calibration":
        H = fit_homography(req.points)
        val = validate_homography(H, req.points)
        return cls(
            points=list(req.points),
            H=H,
            validation=val,
            name=req.name,
            notes=req.notes,
            image_width=req.image_width,
            image_height=req.image_height,
        )

    @property
    def status(self) -> CalibrationStatus:
        return self.validation.status

    @property
    def usable(self) -> bool:
        return self.status == CalibrationStatus.VALID

    def to_world(self, px: float, py: float) -> Optional[tuple[float, float]]:
        """Image pixel → road-plane metres. None if the mapping is undefined."""
        try:
            return apply_homography(self.H, px, py)
        except ValueError:
            return None

    def bottom_center_world(self, bbox: tuple[float, float, float, float]) -> Optional[tuple[float, float]]:
        """Map the bottom-centre of a box (tyre contact patch proxy) to the road plane."""
        x1, y1, x2, y2 = bbox
        return self.to_world((x1 + x2) / 2.0, y2)

    def matrix(self) -> list[list[float]]:
        return h_to_list(self.H)
