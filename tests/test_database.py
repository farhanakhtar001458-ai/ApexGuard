"""Database tests — SQLAlchemy models round-trip on the dedicated test DB."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from roadguard.db.database import get_session_factory
from roadguard.db.models import AnalysisJob, Camera, ConflictEvent, TrackRecord


def _session():
    return get_session_factory()()


def test_camera_roundtrip():
    with _session() as s:
        cam = Camera(name="unit-test cam", source_type="file",
                     source_uri="/tmp/x.mp4", location="lab",
                     description="created by test", enabled=True)
        s.add(cam)
        s.commit()
        cam_id = cam.id
        assert cam_id is not None

    with _session() as s:
        row = s.get(Camera, cam_id)
        assert row is not None
        assert row.name == "unit-test cam"
        assert row.status == "unknown"
        assert row.created_at is not None

    with _session() as s:
        row = s.get(Camera, cam_id)
        s.delete(row)
        s.commit()
        assert s.get(Camera, cam_id) is None


def test_event_and_tracks_persist():
    now = datetime.now(timezone.utc)
    with _session() as s:
        ev = ConflictEvent(
            id="test-ev-0001", camera_id=None, job_id=None,
            started_at=now, ended_at=now, frame_start=0, frame_end=90,
            tracks_json=[{"track_id": 1, "cls": "car", "role": "A"},
                         {"track_id": 2, "cls": "car", "role": "B"}],
            metrics_json={"min_ttc_s": 0.5, "min_pet_s": 0.0,
                          "min_distance_m": 4.0, "max_rel_speed_kmh": 54.0},
            risk_json={"total": 74.6, "category": "HIGH",
                       "ttc_points": 32.0, "pet_points": 30.0,
                       "confidence": 0.9},
            trajectory_json=[[0.0, 1.0, 2.0, 3.0, 4.0]],
            explanation_json=["unit test event"],
            status="open",
        )
        s.add(ev)
        s.add(TrackRecord(job_id=None, camera_id=None, track_id=1, cls="car",
                          t_start=0.0, t_end=6.0, samples=42,
                          median_speed_kmh=40.0, max_speed_kmh=55.0))
        s.commit()
        ev_pk = ev.id

    with _session() as s:
        row = s.get(ConflictEvent, ev_pk)
        assert row is not None
        assert row.risk_json["category"] == "HIGH"
        assert row.risk_json["total"] == 74.6
        assert row.tracks_json[0]["track_id"] == 1
        recs = s.scalars(select(TrackRecord).where(TrackRecord.track_id == 1)
                         .where(TrackRecord.median_speed_kmh == 40.0)).all()
        assert len(recs) == 1
        for r0 in recs:
            s.delete(r0)
        s.delete(row)
        s.commit()


def test_job_status_transitions():
    now = datetime.now(timezone.utc)
    with _session() as s:
        job = AnalysisJob(id="test-job-0001", camera_id=None, source="/tmp/x.mp4",
                          source_kind="file", label="unit", status="queued",
                          config_json={}, created_at=now)
        s.add(job)
        s.commit()

    with _session() as s:
        job = s.get(AnalysisJob, "test-job-0001")
        job.status = "running"
        job.progress = 0.5
        s.commit()

    with _session() as s:
        job = s.get(AnalysisJob, "test-job-0001")
        assert job.status == "running"
        assert job.progress == 0.5
        s.delete(job)
        s.commit()


def test_settings_row_roundtrip():
    from roadguard.db.models import Setting

    with _session() as s:
        row = s.get(Setting, "risk")
        if row is None:
            row = Setting(key="risk", value_json={})
        row.value_json = {"ttc_threshold_s": 1.5}
        s.add(row)
        s.commit()

    with _session() as s:
        row = s.get(Setting, "risk")
        assert row is not None
        assert row.value_json["ttc_threshold_s"] == 1.5
        assert row.updated_at is not None
