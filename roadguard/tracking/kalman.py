"""Kalman filter for bounding-box state (SORT/ByteTrack convention).

State (8): [cx, cy, w, h, vx, cy_dot? → actually: cx, cy, w, h, vcx, vcy, vw, vh]
We use the standard 7-state variant (w,h velocities fixed at 0-process-noise in SORT) —
here a full 8-state with per-dimension velocities for simplicity and testability.
Measurements: [cx, cy, w, h].
"""

from __future__ import annotations

import numpy as np


class KalmanBoxFilter:
    """Constant-velocity Kalman filter over box (cx, cy, w, h)."""

    def __init__(self, box_xyxy: np.ndarray) -> None:
        cx = (box_xyxy[0] + box_xyxy[2]) / 2.0
        cy = (box_xyxy[1] + box_xyxy[3]) / 2.0
        w = max(1.0, box_xyxy[2] - box_xyxy[0])
        h = max(1.0, box_xyxy[3] - box_xyxy[1])
        self.x = np.array([cx, cy, w, h, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)

        # state transition (dt = 1 frame)
        self.F = np.eye(8)
        for i in range(4):
            self.F[i, i + 4] = 1.0

        # measurement matrix
        self.H = np.zeros((4, 8))
        self.H[:, :4] = np.eye(4)

        # noise (tuned to SORT-like defaults, scaled by frame rate)
        self.P = np.eye(8)
        self.P[4:, 4:] *= 1000.0
        self.Q = np.eye(8)
        self.Q[4:, 4:] *= 0.01
        self.R = np.eye(4)
        self.R[2:, 2:] *= 10.0  # width/height noisier than position

    def predict(self) -> np.ndarray:
        if self.x[4 + 2] + self.x[2] <= 0:  # guard against non-positive size
            self.x[2:] = np.maximum(self.x[2:], 1.0)
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q
        return self.box_xyxy

    def update(self, box_xyxy: np.ndarray) -> None:
        cx = (box_xyxy[0] + box_xyxy[2]) / 2.0
        cy = (box_xyxy[1] + box_xyxy[3]) / 2.0
        w = max(1.0, box_xyxy[2] - box_xyxy[0])
        h = max(1.0, box_xyxy[3] - box_xyxy[1])
        z = np.array([cx, cy, w, h], dtype=np.float64)
        y = z - self.H @ self.x
        S = self.H @ self.P @ self.H.T + self.R
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        self.P = (np.eye(8) - K @ self.H) @ self.P

    @property
    def box_xyxy(self) -> np.ndarray:
        cx, cy, w, h = self.x[:4]
        w, h = max(1.0, w), max(1.0, h)
        return np.array([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], dtype=np.float64)

    @property
    def velocity(self) -> tuple[float, float]:
        return float(self.x[4]), float(self.x[5])
