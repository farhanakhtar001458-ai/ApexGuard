"""Analysis runner: frame → detect → track → calibrate → conflicts → events → outputs.

The runner is pure orchestration: it emits callbacks (progress, annotated frames,
events) and never touches the database itself — the backend job manager persists.
"""

from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Callable, Optional

import cv2
import numpy as np

from roadguard.analytics.conflicts import ConflictEngine, EmittedEvent, ObservedTrack
from roadguard.analytics.trajectories import Trajectory
from roadguard.calibration.profile import Calibration
from roadguard.config import settings
from roadguard.detection.classes import CLASS_LABELS
from roadguard.detection.detector import YoloV8Detector
from roadguard.logging_conf import get_logger
from roadguard.pipeline import annotate as ann
from roadguard.pipeline.sources import Frame, VideoSource
from roadguard.schemas import TrackPoint
from roadguard.tracking.bytetrack import ByteTrack

log = get_logger("runner")

OnFrame = Callable[[bytes, dict], None]          # jpeg, overlay payload
OnEvent = Callable[[EmittedEvent, Optional[bytes]], None]  # event, evidence jpeg (first frame)
OnProgress = Callable[[dict], None]


@dataclass
class RunnerCallbacks:
    on_frame: Optional[OnFrame] = None
    on_event: Optional[OnEvent] = None
    on_progress: Optional[OnProgress] = None
    should_stop: Optional[Callable[[], bool]] = None


@dataclass
class RunStats:
    frames_done: int = 0
    frames_total: int = 0
    detections_total: int = 0
    tracks_total: int = 0
    events_total: int = 0
    active_now: int = 0
    class_track_counts: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    class_active_sum: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    speeds_kmh: list[float] = field(default_factory=list)
    det_ms_ema: Optional[float] = None
    proc_fps: Optional[float] = None
    calibrated: bool = False
    error: str = ""

    def as_dict(self) -> dict:
        return {
            "frames_done": self.frames_done,
            "frames_total": self.frames_total,
            "progress": round(self.frames_done / self.frames_total, 3) if self.frames_total else 0.0,
            "detections_total": self.detections_total,
            "tracks_total": self.tracks_total,
            "events_total": self.events_total,
            "active_now": self.active_now,
            "class_track_counts": dict(self.class_track_counts),
            "avg_speed_kmh": round(float(np.mean(self.speeds_kmh)), 1) if self.speeds_kmh else None,
            "det_ms": round(self.det_ms_ema, 1) if self.det_ms_ema else None,
            "proc_fps": round(self.proc_fps, 2) if self.proc_fps else None,
            "calibrated": self.calibrated,
            "error": self.error,
        }


class AnalysisRunner:
    def __init__(
        self,
        source: VideoSource,
        detector: YoloV8Detector,
        tracker: Optional[ByteTrack] = None,
        calibration: Optional[Calibration] = None,
        camera_label: str = "",
        conf_threshold: Optional[float] = None,
        risk_weights: Optional[dict[str, float]] = None,
        ttc_threshold_s: Optional[float] = None,
        pet_threshold_s: Optional[float] = None,
        annotate_frames: bool = True,
        save_evidence: bool = True,
    ) -> None:
        self.source = source
        self.detector = detector
        self.tracker = tracker or ByteTrack()
        self.calibration = calibration if (calibration and calibration.usable) else None
        self.camera_label = camera_label
        self.conf_threshold = conf_threshold
        self.annotate_frames = annotate_frames
        self.save_evidence = save_evidence

        self.engine = ConflictEngine(
            weights=risk_weights,
            ttc_threshold_s=ttc_threshold_s,
            pet_threshold_s=pet_threshold_s,
        )
        self.trajectories: dict[int, Trajectory] = {}
        self.track_meta: dict[int, dict] = {}   # track_id → {cls, t_start, t_end, speeds}
        self.stats = RunStats(calibrated=self.calibration is not None)
        self._ring: deque[tuple[float, bytes]] = deque(maxlen=settings.max_evidence_frames)
        self._trail: dict[int, list[tuple[int, int]]] = {}
        self._live_since: float = 0.0

    # ------------------------------------------------------------------ helpers
    def _trajectory(self, track_id: int, cls: str) -> Trajectory:
        if track_id not in self.trajectories:
            self.trajectories[track_id] = Trajectory(track_id=track_id, cls=cls)
        return self.trajectories[track_id]

    def _world_point(self, bbox: tuple[float, float, float, float]) -> Optional[tuple[float, float]]:
        if self.calibration is None:
            return None
        return self.calibration.bottom_center_world(bbox)

    # ------------------------------------------------------------------ main loop
    def run(self, cb: RunnerCallbacks, frames_total_hint: int = 0) -> dict:
        self.stats.frames_total = frames_total_hint or getattr(self.source, "frame_count", 0) or 0
        t_start_wall = time.perf_counter()
        frames_since_progress = 0
        last_progress_at = time.perf_counter()

        try:
            while True:
                if cb.should_stop and cb.should_stop():
                    self.stats.error = self.stats.error or "cancelled"
                    break

                frame = self.source.read()
                if frame is None:
                    break  # end of file / stream lost (source handled reconnection)

                dets = self.detector.detect(frame.image, frame_idx=frame.idx, t=frame.t)
                if self.conf_threshold is not None:
                    dets = [d for d in dets if d.conf >= self.conf_threshold]
                self.stats.detections_total += len(dets)
                if self.detector.last_infer_ms:
                    self.stats.det_ms_ema = (
                        self.detector.last_infer_ms if self.stats.det_ms_ema is None
                        else 0.9 * self.stats.det_ms_ema + 0.1 * self.detector.last_infer_ms
                    )

                active = self.tracker.update(dets, frame.idx)

                # build world-space observations
                observed: list[ObservedTrack] = []
                overlay_tracks: list[dict] = []
                for tr in active:
                    bbox = (float(tr.box[0]), float(tr.box[1]), float(tr.box[2]), float(tr.box[3]))
                    world = self._world_point(bbox)
                    traj = self._trajectory(tr.track_id, tr.cls)
                    if world is not None:
                        traj.add(TrackPoint(t=frame.t, x=world[0], y=world[1],
                                            px=(bbox[0] + bbox[2]) / 2, py=bbox[3]))
                    vel = traj.velocity() if world is not None else None
                    speed = traj.speed_kmh()

                    meta = self.track_meta.get(tr.track_id)
                    if meta is None:
                        meta = {"cls": tr.cls, "t_start": frame.t, "t_end": frame.t, "speeds": []}
                        self.track_meta[tr.track_id] = meta
                        self.stats.tracks_total += 1
                        self.stats.class_track_counts[tr.cls] += 1
                    meta["t_end"] = frame.t
                    if speed is not None:
                        meta["speeds"].append(speed)
                        self.stats.speeds_kmh.append(speed)

                    observed.append(ObservedTrack(
                        track_id=tr.track_id, cls=tr.cls, world=world, velocity=vel,
                        px=(bbox[0] + bbox[2]) / 2, py=bbox[3], active=True,
                        confirmed=tr.confirmed, ended=False,
                    ))
                    overlay_tracks.append({
                        "track_id": tr.track_id, "cls": tr.cls, "conf": round(tr.score, 3),
                        "bbox": [round(v, 1) for v in bbox],
                        "speed_kmh": round(speed, 1) if speed is not None else None,
                        "world": [round(world[0], 2), round(world[1], 2)] if world else None,
                    })
                    self.stats.class_active_sum[tr.cls] += 1
                    # trail (image px, last 30)
                    tl = self._trail.setdefault(tr.track_id, [])
                    tl.append((int((bbox[0] + bbox[2]) / 2), int(bbox[3])))
                    if len(tl) > 30:
                        del tl[0]

                self.stats.active_now = len(observed)

                # conflict engine (requires calibration for world metrics)
                new_events = self.engine.step(observed, frame.idx, frame.t,
                                              calibrated=self.calibration is not None)

                # annotation
                hud = {
                    "camera": self.camera_label,
                    "fps": self.source.fps,
                    "active": len(observed),
                    "events": self.stats.events_total,
                    "status": "LIVE" if self.source.is_live else "ANALYSIS",
                }
                risk_banner = None
                if new_events:
                    top = max(new_events, key=lambda e: e.risk.total)
                    risk_banner = (top.risk.category, f"{top.risk.category.value} RISK {top.risk.total:.0f}")
                    hud["risk_banner"] = risk_banner
                annotated = None
                if self.annotate_frames:
                    img = ann.draw_tracks(
                        frame.image, overlay_tracks,
                        trails={k: v for k, v in self._trail.items() if k in {t["track_id"] for t in overlay_tracks}},
                    )
                    img = ann.draw_hud(img, hud)
                    annotated = img
                else:
                    annotated = frame.image

                jpeg = ann.encode_jpeg(annotated, settings.jpeg_quality)
                self._ring.append((frame.t, jpeg))

                # events → evidence + callback
                for ev in new_events:
                    evidence_jpeg: Optional[bytes] = None
                    if self.save_evidence:
                        try:
                            ev_id = uuid.uuid4().hex[:16]
                            path = self._write_evidence(ev_id, ev)
                            if path:
                                ev.evidence_path = path
                                log.info("evidence written: %s", path)
                        except Exception as exc:  # noqa: BLE001 — evidence must not kill the run
                            log.warning("evidence write failed: %s", exc)
                    # first evidence frame for instant UI preview
                    for t_ring, j_ring in self._ring:
                        if ev.t_start - 0.5 <= t_ring <= ev.t_start + 1.0:
                            evidence_jpeg = j_ring
                            break
                    self.stats.events_total += 1
                    if cb.on_event:
                        cb.on_event(ev, evidence_jpeg)

                # overlay payload for live viewers
                if cb.on_frame:
                    now = time.perf_counter()
                    if not self._live_since or (now - self._live_since) >= 1.0 / settings.live_stream_fps:
                        self._live_since = now
                        payload = {
                            "frame_idx": frame.idx,
                            "t": round(frame.t, 3),
                            "tracks": overlay_tracks,
                            "hud": {k: v for k, v in hud.items() if k != "risk_banner"},
                            "events": [
                                {
                                    "risk_category": e.risk.category.value,
                                    "risk_total": e.risk.total,
                                    "min_ttc_s": e.min_ttc_s,
                                } for e in new_events
                            ],
                            "conflicts_px": self._conflict_px(new_events),
                        }
                        cb.on_frame(jpeg, payload)

                self.stats.frames_done = frame.idx + 1
                frames_since_progress += 1
                elapsed = time.perf_counter() - t_start_wall
                if elapsed > 0:
                    self.stats.proc_fps = self.stats.frames_done / elapsed

                if (frames_since_progress >= settings.job_progress_every
                        or time.perf_counter() - last_progress_at >= 1.0):
                    frames_since_progress = 0
                    last_progress_at = time.perf_counter()
                    if cb.on_progress:
                        cb.on_progress(self.stats.as_dict())

        except Exception as exc:  # noqa: BLE001 — surface as job failure
            log.exception("runner failed")
            self.stats.error = str(exc)
            raise
        finally:
            if cb.on_progress:
                cb.on_progress(self.stats.as_dict())

        return self.summary()

    # ------------------------------------------------------------------ helpers
    def _conflict_px(self, events: list[EmittedEvent]) -> list[dict]:
        out = []
        for e in events:
            if e.conflict_point is None or self.calibration is None:
                continue
            # world → image: approximate via inverse homography
            try:
                H_inv = np.linalg.inv(self.calibration.H)
                from roadguard.calibration.homography import apply_homography
                px, py = apply_homography(H_inv, e.conflict_point[0], e.conflict_point[1])
                out.append({
                    "px": int(px), "py": int(py),
                    "risk_category": e.risk.category.value,
                    "ttc_s": e.min_ttc_s,
                })
            except Exception:  # noqa: BLE001 — cosmetic only
                continue
        return out

    def _write_evidence(self, event_id: str, ev: T_EmittedEvent) -> Optional[str]:
        settings.evidence_dir.mkdir(parents=True, exist_ok=True)
        frames = [(t, j) for t, j in self._ring
                  if ev.t_start - 1.0 <= t <= ev.t_end + 1.0]
        if len(frames) < 2:
            frames = list(self._ring)[-min(len(self._ring), 30):]
        if len(frames) < 2:
            return None
        # decode first frame to get size
        first = cv2.imdecode(np.frombuffer(frames[0][1], np.uint8), cv2.IMREAD_COLOR)
        if first is None:
            return None
        h, w = first.shape[:2]
        path = str(settings.evidence_dir / f"{event_id}.mp4")
        vw = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"),
                             max(5.0, self.source.fps), (w, h))
        if not vw.isOpened():
            return None
        for _, jbytes in frames:
            img = cv2.imdecode(np.frombuffer(jbytes, np.uint8), cv2.IMREAD_COLOR)
            if img is not None and img.shape[:2] == (h, w):
                vw.write(img)
        vw.release()
        return path

    def summary(self) -> dict:
        s = self.stats.as_dict()
        per_class_speed: dict[str, Optional[float]] = {}
        by_class: dict[str, list[float]] = defaultdict(list)
        for tid, meta in self.track_meta.items():
            if meta["speeds"]:
                by_class[meta["cls"]].extend(meta["speeds"])
        for cls, vals in by_class.items():
            per_class_speed[cls] = round(float(np.median(vals)), 1)
        s["track_count_by_class"] = dict(self.stats.class_track_counts)
        s["median_speed_kmh_by_class"] = per_class_speed
        s["duration_s"] = round(
            (max((m["t_end"] for m in self.track_meta.values()), default=0.0)), 2
        )
        s["conflicts_detected"] = self.engine.events_emitted
        return s


# type alias used above (avoid circular import at runtime)
from roadguard.analytics.conflicts import EmittedEvent as T_EmittedEvent  # noqa: E402
