#!/usr/bin/env python3
"""Seed a sample camera + calibration profile for the fixture scenario video.

Creates (idempotently):
  * camera  "Sample Intersection"  → file source data/fixtures/conflict_scenario.mp4
  * calibration profile "Sample Intersection · road plane" (4 ground-control points)

Prints the resulting IDs as JSON.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from roadguard.calibration.homography import fit_homography, h_to_list, validate_homography
from roadguard.db.database import init_db, session_scope
from roadguard.db.models import CalibrationProfile, Camera
from roadguard.schemas import CalibPoint

# ground-control points in the fixture video (500x340 crop space)
# a plausible road quad: 40 m wide, 30 m deep
POINTS = [
    CalibPoint(px=60, py=300, x=0.0, y=40.0),
    CalibPoint(px=440, py=300, x=40.0, y=40.0),
    CalibPoint(px=390, py=40, x=40.0, y=0.0),
    CalibPoint(px=110, py=40, x=0.0, y=0.0),
    # 5th point = validation checkpoint (leave-one-out meaningfulness)
    CalibPoint(px=250, py=170, x=20.0, y=20.0),
]

VIDEO = ROOT / "data" / "fixtures" / "conflict_scenario.mp4"


def main() -> int:
    if not VIDEO.exists():
        print(f"fixture video missing: {VIDEO} — run scripts/make_sample_video.py first",
              file=sys.stderr)
        return 2
    init_db()
    H = fit_homography(POINTS)
    val = validate_homography(H, POINTS)
    print("calibration validation:", json.dumps(val.model_dump(mode="json")))

    with session_scope() as s:
        cam = s.query(Camera).filter(Camera.name == "Sample Intersection").first()
        if cam is None:
            cam = Camera(
                name="Sample Intersection",
                source_type="file",
                source_uri=str(VIDEO),
                location="Fixture · aerial intersection (real photograph)",
                description="Sample scenario: two vehicles crossing with a low-PET near-miss. "
                            "Built by scripts/make_sample_video.py from a real traffic image.",
                enabled=True,
                status="unknown",
            )
            s.add(cam)
            s.flush()
        prof = s.query(CalibrationProfile).filter(
            CalibrationProfile.name == "Sample Intersection · road plane").first()
        if prof is None:
            prof = CalibrationProfile(
                name="Sample Intersection · road plane",
                camera_id=cam.id,
                status=val.status.value,
                points_json=[p.model_dump() for p in POINTS],
                homography_json=h_to_list(H),
                validation_json=val.model_dump(mode="json"),
                notes="Fixture calibration: 4 ground-control points + 1 checkpoint, "
                      "40m x 30m road quad.",
                image_width=500,
                image_height=340,
            )
            s.add(prof)
            s.flush()
        cam.calibration_profile_id = prof.id
        s.flush()
        out = {"camera_id": cam.id, "calibration_profile_id": prof.id,
               "video": str(VIDEO), "validation": val.status.value}
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
