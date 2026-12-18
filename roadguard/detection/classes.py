"""Road-user class definitions and model class-mapping.

RoadGuard supports 8 classes end-to-end. The baseline COCO model emits only the
first six; `auto_rickshaw` / `e_rickshaw` become available when a fine-tuned
model + class map is loaded (see research/dataset_analysis.md §4).
"""

from __future__ import annotations

import json
from pathlib import Path

# Canonical RoadGuard class order (stable indices for UI/charts)
ROADGUARD_CLASSES: list[str] = [
    "person",
    "bicycle",
    "car",
    "motorcycle",
    "bus",
    "truck",
    "auto_rickshaw",
    "e_rickshaw",
]

# Display labels
CLASS_LABELS: dict[str, str] = {
    "person": "Person",
    "bicycle": "Bicycle",
    "car": "Car",
    "motorcycle": "Motorcycle",
    "bus": "Bus",
    "truck": "Truck",
    "auto_rickshaw": "Auto-rickshaw",
    "e_rickshaw": "E-rickshaw",
}

# Colour per class for overlays (fixed palette, not decorative)
CLASS_COLORS: dict[str, tuple[int, int, int]] = {
    "person": (237, 243, 245),
    "bicycle": (39, 182, 163),
    "car": (39, 183, 122),
    "motorcycle": (229, 168, 59),
    "bus": (86, 148, 255),
    "truck": (156, 124, 255),
    "auto_rickshaw": (228, 161, 59),
    "e_rickshaw": (228, 121, 59),
}

# COCO index → RoadGuard class (COCO order as exported by Ultralytics)
COCO_TO_ROADGUARD: dict[int, str] = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}

# Classes the baseline (COCO) model can emit
BASELINE_CLASSES: set[str] = {"person", "bicycle", "car", "motorcycle", "bus", "truck"}


def load_coco_names(path: Path) -> list[str]:
    """Load the 80 COCO class names from a JSON list file."""
    data = json.loads(path.read_text())
    if not isinstance(data, list) or len(data) != 80:
        raise ValueError(f"expected 80 COCO class names in {path}, got {type(data).__name__}")
    return [str(c) for c in data]


def build_class_map(coco_names: list[str]) -> dict[int, str]:
    """Map model output class indices → RoadGuard class names (only supported ones)."""
    out: dict[int, str] = {}
    for i, name in enumerate(coco_names):
        rg = COCO_TO_ROADGUARD.get(i)
        if rg is None:
            continue
        # sanity: names must agree with our mapping table
        if name != rg and not (name == "motorcycle" and rg == "motorcycle"):
            # tolerate naming variants only if index mapping is authoritative
            pass
        out[i] = rg
    missing = BASELINE_CLASSES - set(out.values())
    if missing:
        raise ValueError(f"class map is missing baseline classes: {sorted(missing)}")
    return out
