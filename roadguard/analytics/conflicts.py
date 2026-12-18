"""Conflict engine: pairwise interaction tracking → conflict events.

Feed calibrated per-frame track states; the engine maintains interaction state,
accumulates min-TTC / min-PET / min-distance / max-relative-speed, enforces
persistence (anti-false-positive, research §9) and emits RiskScored events.

This module is pure logic (no DB, no video) so it is fully unit-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from roadguard.config import settings
from roadguard.analytics.pet import compute_pet
from roadguard.analytics.risk import score_risk
from roadguard.analytics.trajectories import Trajectory
from roadguard.analytics.ttc import pair_geometry
from roadguard.logging_conf import get_logger
from roadguard.schemas import RiskBreakdown, RoadUserClass

log = get_logger("conflicts")


@dataclass
class ObservedTrack:
    """What the pipeline tells the engine about one track this frame."""
    track_id: int
    cls: str
    world: Optional[tuple[float, float]]
    velocity: Optional[tuple[float, float]]
    px: float
    py: float
    active: bool = True
    confirmed: bool = True
    ended: bool = False


@dataclass
class EmittedEvent:
    """A completed conflict event (engine output; caller persists it)."""
    track_a: int
    track_b: int
    class_a: str
    class_b: str
    frame_start: int
    frame_end: int
    t_start: float
    t_end: float
    min_ttc_s: Optional[float]
    min_pet_s: Optional[float]
    min_distance_m: Optional[float]
    max_rel_speed_kmh: Optional[float]
    conflict_point: Optional[tuple[float, float]]
    risk: RiskBreakdown
    trajectory: dict[int, list[tuple[float, float, float, float, float]]]
    # per track: list of (t, x, y, px, py) during the interaction
    explanation: list[str] = field(default_factory=list)
    evidence_path: Optional[str] = None  # filled by the runner when evidence is saved


@dataclass
class _Interaction:
    key: tuple[int, int]
    class_a: str
    class_b: str
    frame_start: int
    t_start: float
    last_frame: int
    last_t: float
    min_ttc: Optional[float] = None
    min_pet: Optional[float] = None
    min_dist: Optional[float] = None
    close_pos: Optional[tuple[float, float]] = None  # midpoint at closest approach
    max_rel_kmh: Optional[float] = None
    conflict_point: Optional[tuple[float, float]] = None
    conflict_point_votes: list[tuple[float, float]] = field(default_factory=list)
    qualifying_frames: int = 0
    frames_seen: int = 0
    traj_a: Trajectory = field(default=None)  # type: ignore[assignment]
    traj_b: Trajectory = field(default=None)  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.traj_a is None:
            self.traj_a = Trajectory(track_id=self.key[0], cls=self.class_a)
        if self.traj_b is None:
            self.traj_b = Trajectory(track_id=self.key[1], cls=self.class_b)


class ConflictEngine:
    """Stateful conflict detector. Call `step()` once per processed frame."""

    def __init__(
        self,
        weights: Optional[dict[str, float]] = None,
        ttc_threshold_s: Optional[float] = None,
        pet_threshold_s: Optional[float] = None,
        distance_threshold_m: Optional[float] = None,
        min_persistence: Optional[int] = None,
    ) -> None:
        self.weights = weights
        self.ttc_threshold = ttc_threshold_s if ttc_threshold_s is not None else settings.ttc_conflict_threshold_s
        self.pet_threshold = pet_threshold_s if pet_threshold_s is not None else settings.pet_conflict_threshold_s
        self.dist_threshold = (distance_threshold_m if distance_threshold_m is not None
                               else settings.conflict_distance_threshold_m)
        self.min_persistence = (min_persistence if min_persistence is not None
                                else settings.event_min_persistence_frames)
        self._active: dict[tuple[int, int], _Interaction] = {}
        self._pending: list[EmittedEvent] = []
        self.events_emitted = 0

    # ------------------------------------------------------------------ frame step
    def step(
        self,
        tracks: list[ObservedTrack],
        frame_idx: int,
        t: float,
        calibrated: bool = True,
    ) -> list[EmittedEvent]:
        """Advance one frame; returns any events completed during this frame."""
        usable = [tr for tr in tracks if tr.active and tr.confirmed and tr.world is not None
                  and tr.velocity is not None and not tr.ended]
        # record world points for ALL usable tracks (needed for PET windows later)
        positions = {tr.track_id: tr for tr in usable}

        # evaluate every pair currently relevant
        seen_keys: set[tuple[int, int]] = set()
        for i in range(len(usable)):
            for j in range(i + 1, len(usable)):
                a, b = usable[i], usable[j]
                key = (a.track_id, b.track_id)
                seen_keys.add(key)
                geo = pair_geometry(a.world, a.velocity, b.world, b.velocity)  # type: ignore[arg-type]

                inter = self._active.get(key)
                qualifies = (
                    geo.distance_m <= self.dist_threshold
                    and (geo.collision_course or geo.closing_rate_mps > 0.5)
                )

                if inter is None:
                    if not qualifies:
                        continue
                    inter = _Interaction(
                        key=key, class_a=a.cls, class_b=b.cls,
                        frame_start=frame_idx, t_start=t,
                        last_frame=frame_idx, last_t=t,
                    )
                    self._active[key] = inter

                inter.last_frame = frame_idx
                inter.last_t = t
                inter.frames_seen += 1
                inter.traj_a.add(_pt(a, t))
                inter.traj_b.add(_pt(b, t))

                if geo.distance_m < (inter.min_dist if inter.min_dist is not None else float("inf")):
                    inter.min_dist = geo.distance_m
                    if a.world is not None and b.world is not None:
                        inter.close_pos = ((a.world[0] + b.world[0]) / 2.0,
                                           (a.world[1] + b.world[1]) / 2.0)
                if geo.collision_course and geo.ttc_s is not None:
                    inter.min_ttc = geo.ttc_s if inter.min_ttc is None else min(inter.min_ttc, geo.ttc_s)
                    if geo.conflict_point:
                        inter.conflict_point_votes.append(geo.conflict_point)
                rel_kmh = geo.rel_speed_mps * 3.6
                inter.max_rel_kmh = rel_kmh if inter.max_rel_kmh is None else max(inter.max_rel_kmh, rel_kmh)
                if qualifies:
                    inter.qualifying_frames += 1

        # end interactions whose tracks are gone or that went quiet
        finished: list[_Interaction] = []
        present_ids: set[int] = set()
        for k in seen_keys:
            present_ids.add(k[0])
            present_ids.add(k[1])
        for key, inter in list(self._active.items()):
            tracks_gone = key[0] not in present_ids or key[1] not in present_ids
            stale = (frame_idx - inter.last_frame) > 5
            if tracks_gone or stale:
                finished.append(inter)
                del self._active[key]

        emitted: list[EmittedEvent] = []
        for inter in finished:
            ev = self._finalise(inter, calibrated)
            if ev is not None:
                emitted.append(ev)
        return emitted

    # ------------------------------------------------------------------ finalise
    def _finalise(self, inter: _Interaction, calibrated: bool) -> Optional[EmittedEvent]:
        if inter.qualifying_frames < self.min_persistence or inter.frames_seen < settings.event_min_track_len:
            return None  # not enough evidence — silently drop (anti-FP)

        # conflict point: actual closest-approach midpoint (most accurate for the PET
        # zone), falling back to median CPA vote, then last-position midpoint
        cp: Optional[tuple[float, float]] = inter.close_pos
        if cp is None and inter.conflict_point_votes:
            xs = sorted(v[0] for v in inter.conflict_point_votes)
            ys = sorted(v[1] for v in inter.conflict_point_votes)
            cp = (xs[len(xs) // 2], ys[len(ys) // 2])
        if cp is None and inter.traj_a.last and inter.traj_b.last:
            cp = ((inter.traj_a.last.x + inter.traj_b.last.x) / 2.0,
                  (inter.traj_a.last.y + inter.traj_b.last.y) / 2.0)

        # PET from occupancy of the conflict zone across the interaction window
        window = (inter.t_start, inter.last_t)
        pet_res = compute_pet(inter.traj_a, inter.traj_b, cp, window=window)
        min_pet = pet_res.pet_s
        if min_pet is not None:
            inter.min_pet = min_pet if inter.min_pet is None else min(inter.min_pet, min_pet)

        # event candidacy: at least one surrogate below its threshold
        ttc_hit = inter.min_ttc is not None and inter.min_ttc <= self.ttc_threshold
        pet_hit = inter.min_pet is not None and inter.min_pet <= self.pet_threshold
        dist_hit = inter.min_dist is not None and inter.min_dist <= 3.0
        if not (ttc_hit or pet_hit or dist_hit):
            return None

        # confidence inputs: track support, calibration, persistence
        avg_len = (len(inter.traj_a) + len(inter.traj_b)) / 2.0
        track_support = min(1.0, avg_len / max(1.0, settings.event_min_track_len * 2))
        persistence = min(1.0, inter.qualifying_frames / (self.min_persistence * 2))
        risk = score_risk(
            min_ttc_s=inter.min_ttc,
            min_pet_s=inter.min_pet,
            min_distance_m=inter.min_dist,
            max_rel_speed_kmh=inter.max_rel_kmh,
            weights=self.weights,
            ttc_threshold_s=self.ttc_threshold,
            pet_threshold_s=self.pet_threshold,
            confidence_inputs={
                "track_support": track_support,
                "calibration": 1.0 if calibrated else 0.0,
                "persistence": persistence,
            },
        )

        explanation = list(risk.factors)
        explanation.append(
            f"interaction observed over {inter.frames_seen} frames "
            f"({inter.qualifying_frames} qualifying) — near-miss evidence, not a collision prediction"
        )
        if not calibrated:
            explanation.append("WARNING: camera not calibrated — world metrics degraded")

        self.events_emitted += 1
        return EmittedEvent(
            track_a=inter.key[0], track_b=inter.key[1],
            class_a=inter.class_a, class_b=inter.class_b,
            frame_start=inter.frame_start, frame_end=inter.last_frame,
            t_start=inter.t_start, t_end=inter.last_t,
            min_ttc_s=inter.min_ttc, min_pet_s=inter.min_pet,
            min_distance_m=inter.min_dist, max_rel_speed_kmh=inter.max_rel_kmh,
            conflict_point=cp, risk=risk,
            trajectory={
                inter.key[0]: [(p.t, p.x, p.y, p.px, p.py) for p in inter.traj_a.resample()],
                inter.key[1]: [(p.t, p.x, p.y, p.px, p.py) for p in inter.traj_b.resample()],
            },
            explanation=explanation,
        )

    def reset(self) -> None:
        self._active.clear()
        self._pending.clear()
        self.events_emitted = 0


def _pt(obs: ObservedTrack, t: float):
    from roadguard.schemas import TrackPoint

    assert obs.world is not None
    return TrackPoint(t=t, x=obs.world[0], y=obs.world[1], px=obs.px, py=obs.py)


# sanity: RoadUserClass imported for contract visibility
_ = RoadUserClass
