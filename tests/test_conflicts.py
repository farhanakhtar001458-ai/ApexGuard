"""Conflict engine tests — synthetic crossing trajectories (clearly marked
fixture data) drive TTC/PET/risk end-to-end without any model inference."""

from __future__ import annotations

from roadguard.analytics.conflicts import ConflictEngine, ObservedTrack


def crossing_pair(engine: ConflictEngine, n_frames: int = 61, dt: float = 0.1):
    """A drives east along y=20, B drives north along x=20; they meet at
    (20,20) at t=4.0 s. Velocities are constant (as the pipeline reports)."""
    emitted = []
    for i in range(n_frames):
        t = i * dt
        ax, ay = 5.0 * t, 20.0       # v = (5, 0)
        bx, by = 20.0, 5.0 * t       # v = (0, 5)
        tracks = [
            ObservedTrack(track_id=1, cls="car", world=(ax, ay),
                          velocity=(5.0, 0.0), px=ax * 10, py=ay * 10),
            ObservedTrack(track_id=2, cls="car", world=(bx, by),
                          velocity=(0.0, 5.0), px=bx * 10, py=by * 10),
        ]
        emitted.extend(engine.step(tracks, frame_idx=i, t=t, calibrated=True))
    # both tracks end → interactions finalise
    ended = [
        ObservedTrack(track_id=1, cls="car", world=(305.0, 20.0),
                      velocity=(5.0, 0.0), px=0, py=0, ended=True),
        ObservedTrack(track_id=2, cls="car", world=(20.0, 305.0),
                      velocity=(0.0, 5.0), px=0, py=0, ended=True),
    ]
    emitted.extend(engine.step(ended, frame_idx=n_frames, t=n_frames * dt,
                               calibrated=True))
    return emitted


def test_crossing_pair_produces_one_high_risk_event():
    engine = ConflictEngine(min_persistence=3)
    events = crossing_pair(engine)
    assert len(events) >= 1
    ev = events[0]
    # designed near-miss: TTC small, PET ~0, close approach → HIGH
    assert ev.min_ttc_s is not None and ev.min_ttc_s < 1.5
    assert ev.min_distance_m is not None and ev.min_distance_m < 3.0
    assert ev.risk.total >= 70.0
    assert ev.risk.category.value == "HIGH"
    assert 0.0 <= ev.risk.total <= 100.0
    assert ev.conflict_point is not None
    # trajectory recorded for evidence (t, x, y, px, py) tuples
    assert len(ev.trajectory[1]) >= 5 and len(ev.trajectory[2]) >= 5


def test_slow_passing_pair_emits_no_event():
    """Two cars 30 m apart moving parallel — no conflict, no event."""
    engine = ConflictEngine(min_persistence=3)
    emitted = []
    for i in range(40):
        t = i * 0.1
        tracks = [
            ObservedTrack(track_id=1, cls="car", world=(5.0 * t, 0.0),
                          velocity=(5.0, 0.0), px=0, py=0),
            ObservedTrack(track_id=2, cls="car", world=(5.0 * t, 30.0),
                          velocity=(5.0, 0.0), px=0, py=0),
        ]
        emitted.extend(engine.step(tracks, frame_idx=i, t=t, calibrated=True))
    emitted.extend(engine.step([], frame_idx=41, t=4.1, calibrated=True))
    assert emitted == []


def test_anti_false_positive_persistence_gate():
    """A single qualifying frame then disappearance must NOT emit an event."""
    engine = ConflictEngine(min_persistence=3)
    # one frame of close approach
    tracks = [
        ObservedTrack(track_id=1, cls="car", world=(0.0, 0.0),
                      velocity=(10.0, 0.0), px=0, py=0),
        ObservedTrack(track_id=2, cls="car", world=(1.0, 0.0),
                      velocity=(-10.0, 0.0), px=0, py=0),
    ]
    engine.step(tracks, frame_idx=0, t=0.0, calibrated=True)
    events = engine.step([], frame_idx=1, t=0.1, calibrated=True)
    assert events == [], "event raised without minimum persistence evidence"


def test_uncalibrated_run_still_scores_but_flags():
    engine = ConflictEngine(min_persistence=3)
    emitted = []
    for i in range(61):
        t = i * 0.1
        tracks = [
            ObservedTrack(track_id=1, cls="car", world=(5.0 * t, 20.0),
                          velocity=(5.0, 0.0), px=0, py=0),
            ObservedTrack(track_id=2, cls="car", world=(20.0, 5.0 * t),
                          velocity=(0.0, 5.0), px=0, py=0),
        ]
        emitted.extend(engine.step(tracks, frame_idx=i, t=t, calibrated=False))
    emitted.extend(engine.step([], frame_idx=61, t=6.1, calibrated=False))
    assert len(emitted) >= 1
    assert any("not calibrated" in e.lower() for e in emitted[0].explanation)


def test_risk_confidence_is_reported_not_probability():
    engine = ConflictEngine(min_persistence=3)
    events = crossing_pair(engine)
    ev = events[0]
    assert 0.0 <= ev.risk.confidence <= 1.0
    # confidence must carry a data-quality caveat in factors/explanation
    assert any("near-miss evidence" in e for e in ev.explanation)
