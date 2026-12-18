"""Analysis job manager: queues, worker threads, persistence, live fan-out.

ADR-005: in-process daemon threads; state lives in SQLite so history survives restarts.
"""

from __future__ import annotations

import asyncio
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from roadguard.analytics.conflicts import EmittedEvent
from roadguard.calibration.profile import Calibration
from roadguard.config import ensure_dirs, settings
from roadguard.db.database import session_scope
from roadguard.db.models import AnalysisJob, CalibrationProfile, Camera, ConflictEvent, TrackRecord
from roadguard.detection.detector import get_detector, try_get_detector
from roadguard.logging_conf import get_logger
from roadguard.pipeline.runner import AnalysisRunner, RunnerCallbacks, RunStats
from roadguard.pipeline.sources import open_source
from roadguard.schemas import AnalysisConfig
from roadguard.server.live import hub

log = get_logger("jobs")


def _load_calibration(profile_id: Optional[int]) -> tuple[Optional[Calibration], str]:
    if not profile_id:
        return None, "no calibration profile selected"
    try:
        with session_scope() as s:
            row = s.get(CalibrationProfile, profile_id)
            if row is None:
                return None, f"calibration profile {profile_id} not found"
            if row.status != "valid" or not row.homography_json:
                return None, f"calibration profile {profile_id} is {row.status}"
            import numpy as np

            from roadguard.schemas import CalibPoint

            points = [CalibPoint(**p) for p in row.points_json]
            cal = Calibration(
                points=points,
                H=np.array(row.homography_json, dtype=float),
                validation=__import__("roadguard.schemas", fromlist=["CalibrationValidation"]).CalibrationValidation(
                    **{k: v for k, v in (row.validation_json or {}).items()
                       if k in ("status", "mean_residual_m", "max_residual_m", "residuals_m", "notes")}
                ),
                name=row.name, notes=row.notes,
                image_width=row.image_width, image_height=row.image_height,
            )
            return cal, "ok"
    except Exception as exc:  # noqa: BLE001
        return None, f"calibration load error: {exc}"


class JobManager:
    def __init__(self) -> None:
        ensure_dirs()
        self._threads: dict[str, threading.Thread] = {}
        self._cancel: dict[str, threading.Event] = {}
        self._lock = threading.Lock()
        self._queue: list[str] = []
        self._started_wall: dict[str, datetime] = {}
        self._main_loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        """Register the server's event loop so worker threads can publish to it."""
        self._main_loop = loop

    def _schedule(self, coro) -> None:  # noqa: ANN001 — coroutine to publish
        loop = self._main_loop
        if loop is None or loop.is_closed():
            coro.close()
            return
        try:
            asyncio.run_coroutine_threadsafe(coro, loop)
        except RuntimeError:
            coro.close()

    # ------------------------------------------------------------------ public
    def submit(
        self,
        source_kind: str,
        source_uri: str,
        camera_id: Optional[int],
        config: AnalysisConfig,
        label: str = "",
    ) -> str:
        job_id = uuid.uuid4().hex[:16]
        with session_scope() as s:
            job = AnalysisJob(
                id=job_id,
                camera_id=camera_id,
                source=source_uri,
                source_kind=source_kind,
                label=label or f"{source_kind}:{source_uri.split('/')[-1][:60]}",
                status="queued",
                config_json=config.model_dump(mode="json"),
            )
            s.add(job)
        with self._lock:
            self._queue.append(job_id)
            self._maybe_start_locked()
        log.info("job %s queued (%s)", job_id, source_kind)
        return job_id

    def cancel(self, job_id: str) -> bool:
        with self._lock:
            ev = self._cancel.get(job_id)
            if ev:
                ev.set()
                return True
            if job_id in self._queue:
                self._queue.remove(job_id)
                with session_scope() as s:
                    job = s.get(AnalysisJob, job_id)
                    if job and job.status == "queued":
                        job.status = "cancelled"
                        job.finished_at = datetime.now(timezone.utc)
                return True
        return False

    def active_count(self) -> int:
        with self._lock:
            return sum(1 for t in self._threads.values() if t.is_alive())

    def list_running(self) -> list[str]:
        with self._lock:
            return [jid for jid, t in self._threads.items() if t.is_alive()]

    def wait_for(self, job_id: str, timeout: float = 120.0) -> bool:
        t = self._threads.get(job_id)
        if t is None:
            return True
        t.join(timeout)
        return not t.is_alive()

    # ------------------------------------------------------------------ internal
    def _maybe_start_locked(self) -> None:
        # drop finished threads
        self._threads = {k: t for k, t in self._threads.items() if t.is_alive()}
        while self._queue and len(self._threads) < settings.max_concurrent_jobs:
            job_id = self._queue.pop(0)
            cancel_ev = threading.Event()
            self._cancel[job_id] = cancel_ev
            t = threading.Thread(target=self._worker, args=(job_id, cancel_ev),
                                 daemon=True, name=f"job-{job_id[:8]}")
            self._threads[job_id] = t
            self._started_wall[job_id] = datetime.now(timezone.utc)
            t.start()

    def _on_event(self, job_id: str, camera_id: Optional[int], ev: EmittedEvent,
                  evidence_jpeg: Optional[bytes]) -> None:
        event_id = uuid.uuid4().hex[:16]
        wall0 = self._started_wall.get(job_id) or datetime.now(timezone.utc)
        started = wall0 + timedelta(seconds=ev.t_start)
        ended = wall0 + timedelta(seconds=ev.t_end)
        thumb_path = str(settings.evidence_dir / f"{event_id}_thumb.jpg")
        if evidence_jpeg:
            try:
                from pathlib import Path

                Path(thumb_path).write_bytes(evidence_jpeg)
            except OSError:
                thumb_path = None  # type: ignore[assignment]
        import os

        evidence_path = ev.evidence_path if ev.evidence_path and os.path.exists(ev.evidence_path) else None

        def _end_speed(pts: list) -> float | None:
            if len(pts) >= 2:
                (t1, x1, y1, _, _), (t2, x2, y2, _, _) = pts[-2], pts[-1]
                dt = t2 - t1
                if dt > 1e-6:
                    return round((((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5) / dt * 3.6, 1)
            return None

        tracks = [
            {"track_id": ev.track_a, "cls": ev.class_a, "role": "primary",
             "samples": len(ev.trajectory.get(ev.track_a, [])),
             "speed_kmh_end": _end_speed(ev.trajectory.get(ev.track_a, []))},
            {"track_id": ev.track_b, "cls": ev.class_b, "role": "secondary",
             "samples": len(ev.trajectory.get(ev.track_b, [])),
             "speed_kmh_end": _end_speed(ev.trajectory.get(ev.track_b, []))},
        ]
        traj_rows = [
            {"track_id": tid, "t": t, "x": x, "y": y, "px": px, "py": py}
            for tid, pts in ev.trajectory.items()
            for (t, x, y, px, py) in pts
        ]
        with session_scope() as s:
            row = ConflictEvent(
                id=event_id,
                camera_id=camera_id,
                job_id=job_id,
                started_at=started,
                ended_at=ended,
                frame_start=ev.frame_start,
                frame_end=ev.frame_end,
                tracks_json=tracks,
                metrics_json={
                    "min_ttc_s": ev.min_ttc_s,
                    "min_pet_s": ev.min_pet_s,
                    "min_distance_m": ev.min_distance_m,
                    "max_rel_speed_kmh": ev.max_rel_speed_kmh,
                    "conflict_point": list(ev.conflict_point) if ev.conflict_point else None,
                },
                risk_json=ev.risk.model_dump(mode="json"),
                trajectory_json=traj_rows,
                explanation_json=ev.explanation,
                status="open",
                evidence_path=evidence_path,
                evidence_thumb=thumb_path,
            )
            s.add(row)
            job = s.get(AnalysisJob, job_id)
            if job:
                job.events_total = (job.events_total or 0) + 1

        # push to live viewers (payload shaped like ConflictEventOut)
        import asyncio

        payload = {
            "id": event_id,
            "camera_id": camera_id,
            "job_id": job_id,
            "started_at": started.isoformat(),
            "ended_at": ended.isoformat() if ended else None,
            "tracks": tracks,
            "metrics": {
                "min_ttc_s": ev.min_ttc_s,
                "min_pet_s": ev.min_pet_s,
                "min_distance_m": ev.min_distance_m,
                "max_rel_speed_kmh": ev.max_rel_speed_kmh,
                "conflict_point": list(ev.conflict_point) if ev.conflict_point else None,
            },
            "risk": ev.risk.model_dump(mode="json"),
            "status": "open",
            "evidence_available": bool(evidence_path),
            "frame_start": ev.frame_start,
            "frame_end": ev.frame_end,
        }
        self._schedule(hub.publish_event(job_id, payload))
        log.info("event %s persisted (risk=%.0f %s)", event_id,
                 ev.risk.total, ev.risk.category.value)

    def _worker(self, job_id: str, cancel: threading.Event) -> None:
        try:
            with session_scope() as s:
                job = s.get(AnalysisJob, job_id)
                if job is None:
                    return
                job.status = "running"
                job.started_at = datetime.now(timezone.utc)
                camera_id = job.camera_id
                source_kind = job.source_kind
                source_uri = job.source
                config = AnalysisConfig(**(job.config_json or {}))
                if camera_id:
                    cam = s.get(Camera, camera_id)
                    if cam and cam.conf_threshold and config.conf_threshold is None:
                        config.conf_threshold = cam.conf_threshold
                    if cam and not cam.calibration_profile_id and config.calibration_profile_id is None:
                        pass
                    if cam and cam.calibration_profile_id and config.calibration_profile_id is None:
                        config.calibration_profile_id = cam.calibration_profile_id
                    if cam:
                        cam.last_seen = datetime.now(timezone.utc)
                        cam.status = "online"
                        cam.status_detail = "processing active"

            detector, det_detail = try_get_detector()
            if detector is None:
                raise RuntimeError(f"detector unavailable: {det_detail}")

            calib, calib_detail = _load_calibration(config.calibration_profile_id)
            if calib is None:
                log.warning("job %s: %s (conflict metrics disabled)", job_id, calib_detail)

            source = open_source(source_kind, source_uri)
            frame_total = source.frame_count
            camera_label = ""
            if camera_id:
                with session_scope() as s:
                    cam = s.get(Camera, camera_id)
                    camera_label = cam.name if cam else ""

            runner = AnalysisRunner(
                source=source,
                detector=detector,
                calibration=calib,
                camera_label=camera_label or job_id[:8],
                conf_threshold=config.conf_threshold,
                risk_weights=config.risk_weights,
                ttc_threshold_s=config.ttc_threshold_s,
                pet_threshold_s=config.pet_threshold_s,
                annotate_frames=config.annotate,
                save_evidence=config.save_evidence,
            )

            def on_frame(jpeg: bytes, payload: dict) -> None:
                self._schedule(hub.publish_frame(job_id, jpeg, payload))

            def on_event(ev: EmittedEvent, jpeg: Optional[bytes]) -> None:
                self._on_event(job_id, camera_id, ev, jpeg)

            def on_progress(stats: dict) -> None:
                with session_scope() as s:
                    job = s.get(AnalysisJob, job_id)
                    if job is None:
                        return
                    job.progress = stats.get("progress", job.progress)
                    job.frames_done = stats.get("frames_done", job.frames_done)
                    job.frames_total = stats.get("frames_total", job.frames_total) or job.frames_total
                    job.fps_processing = stats.get("proc_fps")
                    job.detections_total = stats.get("detections_total", job.detections_total)
                    job.tracks_total = stats.get("tracks_total", job.tracks_total)
                    job.events_total = stats.get("events_total", job.events_total)
                self._schedule(hub.publish_progress(job_id, stats))

            cbs = RunnerCallbacks(
                on_frame=on_frame,
                on_event=on_event,
                on_progress=on_progress,
                should_stop=cancel.is_set,
            )
            summary = runner.run(cbs, frames_total_hint=frame_total)

            # persist track records (classification & speed analytics source)
            with session_scope() as s:
                for tid, meta in runner.track_meta.items():
                    speeds = meta.get("speeds") or []
                    s.add(TrackRecord(
                        job_id=job_id, camera_id=camera_id, track_id=tid, cls=meta["cls"],
                        t_start=meta["t_start"], t_end=meta["t_end"],
                        samples=max(1, len(speeds)),
                        median_speed_kmh=float(sorted(speeds)[len(speeds) // 2]) if speeds else None,
                        max_speed_kmh=max(speeds) if speeds else None,
                    ))
                job = s.get(AnalysisJob, job_id)
                if job is None:
                    return
                if cancel.is_set():
                    job.status = "cancelled"
                else:
                    job.status = "completed"
                    job.progress = 1.0
                job.finished_at = datetime.now(timezone.utc)
                job.result_json = summary
                if summary.get("error"):
                    job.error = summary["error"]
                job.frames_done = summary.get("frames_done", job.frames_done)
                job.detections_total = summary.get("detections_total", job.detections_total)
                job.tracks_total = summary.get("tracks_total", job.tracks_total)
                job.events_total = summary.get("events_total", job.events_total)
                job.fps_processing = summary.get("proc_fps")

            # camera status back to idle
            if camera_id:
                with session_scope() as s:
                    cam = s.get(Camera, camera_id)
                    if cam:
                        cam.status = "online"
                        cam.status_detail = "idle"
            log.info("job %s finished: %s events, %s tracks",
                     job_id, summary.get("events_total"), summary.get("tracks_total"))

        except Exception as exc:  # noqa: BLE001 — record failure on the job row
            log.exception("job %s failed", job_id)
            try:
                with session_scope() as s:
                    job = s.get(AnalysisJob, job_id)
                    if job:
                        job.status = "failed"
                        job.error = str(exc)[:2000]
                        job.finished_at = datetime.now(timezone.utc)
            except Exception:  # noqa: BLE001
                pass
        finally:
            source_local = None  # noqa: F841 — source released by runner scope end
            with self._lock:
                self._cancel.pop(job_id, None)
                self._threads.pop(job_id, None)
                self._maybe_start_locked()


job_manager = JobManager()
