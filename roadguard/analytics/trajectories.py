"""Trajectory handling in the road plane: smoothing, velocity, heading.

Speed estimation follows research §5.2: per-step displacement over a sliding window,
**median** of per-step speeds (robust to outlier localisations), timestamps from the
video stream (frame time), never wall-clock.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from roadguard.schemas import TrackPoint


@dataclass
class Trajectory:
    """Accumulated world-plane observations for one track."""

    track_id: int
    cls: str
    points: list[TrackPoint] = field(default_factory=list)
    window_s: float = 1.0  # sliding window for velocity (literature: W ≈ 1 s [R17])

    def add(self, p: TrackPoint) -> None:
        if self.points and p.t <= self.points[-1].t:
            return  # ignore non-monotonic timestamps
        self.points.append(p)

    def __len__(self) -> int:
        return len(self.points)

    @property
    def last(self) -> Optional[TrackPoint]:
        return self.points[-1] if self.points else None

    def recent(self, horizon_s: float) -> list[TrackPoint]:
        if not self.points:
            return []
        t_end = self.points[-1].t
        t_start = t_end - horizon_s
        return [p for p in self.points if p.t >= t_start]

    def velocity(self, at: Optional[float] = None) -> Optional[tuple[float, float]]:
        """Least-squares velocity (m/s) over the trailing window. None if insufficient data."""
        pts = self.points if at is None else [p for p in self.points if p.t <= at]
        if len(pts) < 2:
            return None
        t_end = pts[-1].t
        win = [p for p in pts if p.t >= t_end - self.window_s]
        if len(win) < 2:
            win = pts[-2:]
        t = np.array([p.t for p in win], dtype=np.float64)
        x = np.array([p.x for p in win], dtype=np.float64)
        y = np.array([p.y for p in win], dtype=np.float64)
        if t[-1] - t[0] < 1e-6:
            return None
        # least squares: position = origin + v * t
        tc = t - t[0]
        vx = float(np.polyfit(tc, x, 1)[0])
        vy = float(np.polyfit(tc, y, 1)[0])
        return vx, vy

    def speed_kmh(self, at: Optional[float] = None) -> Optional[float]:
        v = self.velocity(at)
        if v is None:
            return None
        return float(np.hypot(v[0], v[1]) * 3.6)

    def median_step_speed_kmh(self) -> Optional[float]:
        """Median per-step speed — robust summary for analytics."""
        if len(self.points) < 2:
            return None
        speeds = []
        for a, b in zip(self.points[:-1], self.points[1:]):
            dt = b.t - a.t
            if dt <= 1e-6:
                continue
            speeds.append(np.hypot(b.x - a.x, b.y - a.y) / dt * 3.6)
        if not speeds:
            return None
        return float(np.median(speeds))

    def heading_deg(self, at: Optional[float] = None) -> Optional[float]:
        v = self.velocity(at)
        if v is None:
            return None
        return float(np.degrees(np.arctan2(v[1], v[0])))

    def position_at(self, t: float) -> Optional[tuple[float, float]]:
        """Linear interpolation of world position at time t (within observed span)."""
        if not self.points:
            return None
        if t <= self.points[0].t:
            return self.points[0].x, self.points[0].y
        if t >= self.points[-1].t:
            return self.points[-1].x, self.points[-1].y
        for a, b in zip(self.points[:-1], self.points[1:]):
            if a.t <= t <= b.t:
                frac = (t - a.t) / max(1e-9, b.t - a.t)
                return a.x + (b.x - a.x) * frac, a.y + (b.y - a.y) * frac
        return None

    def resample(self, n_max: int = 120) -> list[TrackPoint]:
        """Subsample evidence trajectory to at most n_max points (payload control)."""
        if len(self.points) <= n_max:
            return list(self.points)
        step = len(self.points) / n_max
        idx = sorted({int(i * step) for i in range(n_max)})
        return [self.points[i] for i in idx]
