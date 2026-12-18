"""Multi-object tracking (ByteTrack) unit tests with synthetic detections.

Fixture detections are injected directly — clearly marked as synthetic; no
model inference involved.
"""

from __future__ import annotations

import numpy as np

from roadguard.schemas import Detection
from roadguard.tracking.bytetrack import ByteTrack


def det(x1: float, y1: float, x2: float, y2: float, frame: int, cls: str = "car",
        conf: float = 0.8, t: float | None = None) -> Detection:
    return Detection(cls=cls, conf=conf, x1=x1, y1=y1, x2=x2, y2=y2,
                     frame_idx=frame, t=t if t is not None else frame / 30.0)


def test_single_track_confirms_and_keeps_id():
    trk = ByteTrack(min_hits=3)
    ids = []
    for f in range(10):
        # object drifting right by 5 px/frame
        x = 100 + 5 * f
        tracks = trk.update([det(x, 100, x + 40, 140, f)], frame_idx=f)
        ids.append([t.track_id for t in tracks if t.confirmed])
    # after confirmation the id is stable across all frames
    assert ids[-1] == ids[-2] == [1]
    assert all(i == [1] for i in ids[2:]), f"ID instability: {ids}"


def test_two_objects_get_distinct_ids():
    trk = ByteTrack(min_hits=3)
    for f in range(8):
        a = 50 + 4 * f
        b = 400 - 4 * f
        tracks = trk.update(
            [det(a, 50, a + 40, 90, f), det(b, 50, b + 40, 90, f)],
            frame_idx=f,
        )
    confirmed = [t for t in trk.active_tracks(confirmed_only=True)]
    assert len(confirmed) == 2
    assert confirmed[0].track_id != confirmed[1].track_id


def test_lost_track_is_removed_after_buffer():
    trk = ByteTrack(track_buffer=5, min_hits=2)
    for f in range(4):
        trk.update([det(100, 100, 140, 140, f)], frame_idx=f)
    assert len(trk.active_tracks()) >= 1
    # object disappears longer than the buffer
    for f in range(4, 4 + 8):
        trk.update([], frame_idx=f)
    assert trk.active_tracks() == []


def test_low_score_detections_can_extend_a_track():
    """ByteTrack's second association: a 0.3-conf detection should keep the
    track alive after a high-score miss (core ByteTrack idea, ADR-003)."""
    trk = ByteTrack(min_hits=2, track_thresh=0.5)
    for f in range(4):
        trk.update([det(100 + 3 * f, 100, 140 + 3 * f, 140, f, conf=0.8)], frame_idx=f)
    before = trk.active_tracks()[0].track_id
    # one frame with only a low-score detection at the predicted place
    f = 4
    tracks = trk.update([det(100 + 3 * f, 100, 140 + 3 * f, 140, f, conf=0.3)], frame_idx=f)
    ids = [t.track_id for t in tracks]
    assert before in ids, "low-score detection failed to extend the track"


def test_track_history_records_frames():
    trk = ByteTrack(min_hits=1)
    for f in range(5):
        trk.update([det(10 + f, 10, 50 + f, 50, f)], frame_idx=f)
    t = trk.active_tracks()[0]
    assert len(t.history) >= 5
    frame_ids = [h[0] for h in t.history]
    assert frame_ids == sorted(frame_ids)


def test_velocity_estimates_motion_direction():
    trk = ByteTrack(min_hits=3)
    for f in range(12):
        x = 100 + 10 * f  # moving +x fast
        trk.update([det(x, 100, x + 40, 140, f)], frame_idx=f)
    t = trk.active_tracks()[0]
    vx, vy = t.velocity
    assert vx > 0, "velocity should follow +x motion"
    assert abs(vy) < abs(vx)
    assert isinstance(t.box, np.ndarray) and t.box.shape == (4,)
