"""ByteTrack multi-object tracker (faithful core: two-stage IoU association + Kalman).

Paper: Zhang et al., ECCV 2022 — "ByteTrack: Multi-Object Tracking by Associating Every
Detection Box" (research/references.md [R5]):
  1st association: high-score detections (score ≥ track_thresh) ↔ all tracks (IoU, Hungarian)
  2nd association: low-score detections (0.1 ≤ score < track_thresh) ↔ remaining tracks
  unmatched high-score detections → new tracks; low-score matches never spawn tracks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from roadguard.config import settings
from roadguard.tracking.assignment import hungarian, iou_matrix
from roadguard.tracking.kalman import KalmanBoxFilter
from roadguard.schemas import Detection


LOW_SCORE_MIN = 0.1  # ByteTrack's lower bound for usable low-score detections


@dataclass
class Track:
    track_id: int
    cls: str
    kalman: KalmanBoxFilter
    score: float
    frame_id: int = 0          # last matched frame
    start_frame: int = 0
    hits: int = 1
    age: int = 1               # frames since creation
    time_since_update: int = 0
    confirmed: bool = False
    history: list[tuple[int, float, float, float, float, float]] = field(default_factory=list)
    # history entries: (frame_idx, x1, y1, x2, y2, score)

    @property
    def box(self) -> np.ndarray:
        return self.kalman.box_xyxy

    @property
    def velocity(self) -> tuple[float, float]:
        return self.kalman.velocity


class ByteTrack:
    def __init__(
        self,
        track_buffer: Optional[int] = None,
        track_thresh: Optional[float] = None,
        match_thresh: Optional[float] = None,
        min_hits: Optional[int] = None,
    ) -> None:
        self.track_buffer = track_buffer if track_buffer is not None else settings.track_buf
        self.track_thresh = track_thresh if track_thresh is not None else settings.track_thresh
        self.match_thresh = match_thresh if match_thresh is not None else settings.match_thresh
        self.min_hits = min_hits if min_hits is not None else settings.min_hits
        self.tracks: list[Track] = []
        self._next_id = 1
        self.frame_count = 0

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _det_box(d: Detection) -> np.ndarray:
        return np.array([d.x1, d.y1, d.x2, d.y2], dtype=np.float64)

    def _new_track(self, d: Detection, frame_idx: int) -> Track:
        t = Track(
            track_id=self._next_id,
            cls=d.cls,
            kalman=KalmanBoxFilter(self._det_box(d)),
            score=d.conf,
            frame_id=frame_idx,
            start_frame=frame_idx,
        )
        self._next_id += 1
        return t

    # ------------------------------------------------------------------ main step
    def update(self, detections: list[Detection], frame_idx: int) -> list[Track]:
        """Advance the tracker one frame; returns currently confirmed active tracks."""
        self.frame_count = frame_idx

        # 0) predict all tracks
        for tr in self.tracks:
            tr.kalman.predict()
            tr.age += 1
            tr.time_since_update += 1

        high = [d for d in detections if d.conf >= self.track_thresh]
        low = [d for d in detections if LOW_SCORE_MIN <= d.conf < self.track_thresh]

        # 1) first association: high-score dets ↔ all tracks
        matched_pairs, unmatched_tracks, unmatched_high = self._associate(high, self.tracks)

        for ti, di in matched_pairs:
            tr, d = self.tracks[ti], high[di]
            tr.kalman.update(self._det_box(d))
            tr.score = d.conf
            tr.frame_id = frame_idx
            tr.hits += 1
            tr.time_since_update = 0
            tr.history.append((frame_idx, d.x1, d.y1, d.x2, d.y2, d.conf))
            if tr.hits >= self.min_hits:
                tr.confirmed = True

        # 2) second association: low-score dets ↔ remaining tracks
        remaining = [self.tracks[i] for i in unmatched_tracks]
        rem_idx = list(unmatched_tracks)
        m2, rem_left, _ = self._associate(low, remaining)
        for ti_in_rem, di in m2:
            tr = remaining[ti_in_rem]
            d = low[di]
            tr.kalman.update(self._det_box(d))
            tr.score = d.conf
            tr.frame_id = frame_idx
            tr.hits += 1
            tr.time_since_update = 0
            tr.history.append((frame_idx, d.x1, d.y1, d.x2, d.y2, d.conf))
            if tr.hits >= self.min_hits:
                tr.confirmed = True
        # tracks still unmatched after stage 2 stay lost (rem_left is implicit: time_since_update>0)

        # 3) unmatched high-score detections → new tracks
        for di in unmatched_high:
            tr = self._new_track(high[di], frame_idx)
            tr.history.append((frame_idx, high[di].x1, high[di].y1,
                               high[di].x2, high[di].y2, high[di].conf))
            self.tracks.append(tr)

        # 4) remove stale lost tracks
        self.tracks = [
            t for t in self.tracks
            if t.time_since_update <= self.track_buffer
        ]

        return [t for t in self.tracks if t.confirmed and t.time_since_update == 0]

    def _associate(
        self, dets: list[Detection], tracks: list[Track]
    ) -> tuple[list[tuple[int, int]], list[int], list[int]]:
        """IoU + Hungarian. Returns ([(track_pos, det_pos)], unmatched_track_pos, unmatched_det_pos)."""
        if not tracks or not dets:
            return [], list(range(len(tracks))), list(range(len(dets)))
        t_boxes = np.stack([t.box for t in tracks])
        d_boxes = np.stack([self._det_box(d) for d in dets])
        ious = iou_matrix(t_boxes, d_boxes)
        # cost = 1 - IoU; entries with IoU < 0.2 rejected (ByteTrack rule [R5])
        cost = 1.0 - ious
        cost[ious < 0.2] = 1e5
        pairs = hungarian(cost)
        matched: list[tuple[int, int]] = []
        used_t: set[int] = set()
        used_d: set[int] = set()
        for ti, di in pairs:
            if cost[ti, di] >= 1.0:  # iou below match tolerance → treat as unmatched
                continue
            matched.append((ti, di))
            used_t.add(ti)
            used_d.add(di)
        unmatched_t = [i for i in range(len(tracks)) if i not in used_t]
        unmatched_d = [i for i in range(len(dets)) if i not in used_d]
        return matched, unmatched_t, unmatched_d

    # ------------------------------------------------------------------ exports
    def active_tracks(self, confirmed_only: bool = True) -> list[Track]:
        return [
            t for t in self.tracks
            if (t.confirmed or not confirmed_only) and t.time_since_update == 0
        ]

    def get_track(self, track_id: int) -> Optional[Track]:
        for t in self.tracks:
            if t.track_id == track_id:
                return t
        return None

    def reset(self) -> None:
        self.tracks = []
        self._next_id = 1
        self.frame_count = 0
