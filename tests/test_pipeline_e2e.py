"""End-to-end pipeline integration test.

Runs the REAL detector (ONNX), tracker, homography, TTC/PET/risk engine and
conflict emission on the generated fixture video `data/fixtures/conflict_scenario.mp4`
(synthetic moving vehicles composited over a real aerial intersection — see
scripts/make_sample_video.py). Skipped automatically when the model weights or
fixture are not installed.

Expected outcome (verified manually during development): the designed crossing
yields a HIGH-risk conflict event (risk ≥ 70).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from roadguard.config import settings

FIXTURE = settings.data_dir / "fixtures" / "conflict_scenario.mp4"
WEIGHTS = settings.models_dir / settings.detector_weights

pytestmark = pytest.mark.skipif(
    not FIXTURE.exists() or not WEIGHTS.exists(),
    reason="fixture video or ONNX weights missing "
           "(run scripts/make_sample_video.py and scripts/fetch_models.sh)",
)


def _build_calibration():
    from roadguard.calibration.profile import Calibration
    from roadguard.schemas import CalibrationProfileIn

    return Calibration.from_points(CalibrationProfileIn(
        name="e2e fixture",
        points=[
            {"px": 60, "py": 300, "x": 0.0, "y": 40.0},
            {"px": 440, "py": 300, "x": 40.0, "y": 40.0},
            {"px": 390, "py": 40, "x": 40.0, "y": 0.0},
            {"px": 110, "py": 40, "x": 0.0, "y": 0.0},
            {"px": 250, "py": 170, "x": 20.0, "y": 20.0},
        ],
        notes="same geometry as scripts/setup_sample.py",
    ))


def test_pipeline_e2e_fixture_produces_high_risk_event(tmp_path):
    from roadguard.detection.detector import get_detector
    from roadguard.pipeline.runner import AnalysisRunner, RunnerCallbacks
    from roadguard.pipeline.sources import FileSource

    events = []
    frames = {"n": 0}

    def on_event(ev, evidence_jpeg=None):  # noqa: ARG001 — callback contract
        events.append(ev)

    def on_frame(jpeg, payload):  # noqa: ARG001
        frames["n"] += 1

    source = FileSource(str(FIXTURE))
    source.open()  # caller owns the source lifecycle (as jobs.py does)
    runner = AnalysisRunner(
        source=source,
        detector=get_detector(),
        calibration=_build_calibration(),
        camera_label="e2e",
        annotate_frames=True,
        save_evidence=False,   # no side-effect files from the test run
    )
    cb = RunnerCallbacks(on_frame=on_frame, on_event=on_event)
    try:
        stats = runner.run(cb)
    finally:
        source.release()

    # 1) the video actually processed
    assert stats["frames_done"] >= 80, stats
    assert stats["detections_total"] > 100, stats
    assert stats["tracks_total"] >= 4, stats

    # 2) real detections were tracked (IDs present)
    # live callbacks are throttled to live_stream_fps (by design)
    assert 0 < frames["n"] <= stats["frames_done"]
    assert frames["n"] >= stats["frames_done"] // 4

    # 3) conflicts were detected from measured geometry
    assert stats["events_total"] >= 1, stats
    assert len(events) >= 1

    # 4) the designed crossing is HIGH risk (TTC ≈ 0.5 s, PET = 0 observed)
    high = [e for e in events if e.risk.total >= 70.0]
    assert high, f"expected a HIGH-risk event, got: " \
                 f"{[(e.min_ttc_s, e.min_pet_s, e.risk.total) for e in events]}"
    ev = high[0]
    assert ev.risk.category.value == "HIGH"
    assert ev.min_ttc_s is not None and ev.min_ttc_s < 1.5
    assert 0.0 <= ev.risk.total <= 100.0
    assert ev.explanation, "risk must carry a human-readable explanation"

    # 5) honesty: explanation frames this as evidence, not a crash prediction
    joined = " ".join(ev.explanation).lower()
    assert "near-miss" in joined or "not a collision" in joined or "prediction" in joined


def test_pipeline_e2e_summary_is_coherent(tmp_path):
    """Second full run: summary numbers must be internally consistent."""
    from roadguard.detection.detector import get_detector
    from roadguard.pipeline.runner import AnalysisRunner, RunnerCallbacks
    from roadguard.pipeline.sources import FileSource

    source = FileSource(str(FIXTURE))
    source.open()
    runner = AnalysisRunner(
        source=source,
        detector=get_detector(),
        calibration=_build_calibration(),
        camera_label="e2e-summary",
        annotate_frames=False,
        save_evidence=False,
    )
    try:
        stats = runner.run(RunnerCallbacks())
    finally:
        source.release()
    s = runner.summary()

    assert s["frames_done"] == stats["frames_done"]
    assert s["events_total"] >= 1
    assert s["conflicts_detected"] >= 1
    assert s["detections_total"] > 100
    # calibrated run must report calibration status
    assert s["calibrated"] is True
    assert s["error"] == ""
