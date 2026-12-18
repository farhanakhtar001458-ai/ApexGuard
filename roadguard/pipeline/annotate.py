"""Frame annotation: computer-vision overlay built ONLY from real detection/tracking output.

Style rules (design/UX_STRATEGY): restrained palette from design tokens, compact labels,
class colours from detection.classes, risk colours reserved for actual risk states.
"""

from __future__ import annotations

from typing import Optional

import cv2
import numpy as np

from roadguard.detection.classes import CLASS_COLORS, CLASS_LABELS
from roadguard.schemas import RiskCategory

# design tokens (BGR)
C_BG = (32, 24, 16)        # #101820
C_ACCENT = (163, 182, 39)  # #27B6A3
C_TEXT = (245, 243, 237)   # #EDF3F5
C_MUTED = (174, 163, 145)  # #91A3AE
C_LOW = (122, 183, 39)     # #27B77A
C_MED = (59, 168, 229)     # #E5A83B
C_HIGH = (97, 92, 228)     # #E45C61


def risk_color(cat: RiskCategory) -> tuple[int, int, int]:
    return {RiskCategory.LOW: C_LOW, RiskCategory.MEDIUM: C_MED, RiskCategory.HIGH: C_HIGH}[cat]


def _label(img: np.ndarray, text: str, org: tuple[int, int], color: tuple[int, int, int],
           scale: float = 0.42) -> None:
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, C_BG, 1, cv2.LINE_AA)
    cv2.putText(img, text, (org[0], org[1] - 1), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


def draw_tracks(
    frame: np.ndarray,
    tracks: list[dict],
    show_conf: bool = False,
    trails: Optional[dict[int, list[tuple[int, int]]]] = None,
) -> np.ndarray:
    """tracks: [{track_id, cls, bbox(x1,y1,x2,y2), conf, speed_kmh, risk?}] (real values only)."""
    img = frame
    if trails:
        for tid, pts in trails.items():
            if len(pts) >= 2:
                arr = np.array(pts, dtype=np.int32)
                cv2.polylines(img, [arr], False, C_ACCENT, 1, cv2.LINE_AA)

    for t in tracks:
        x1, y1, x2, y2 = (int(v) for v in t["bbox"])
        color = CLASS_COLORS.get(t["cls"], C_MUTED)
        risk = t.get("risk")  # optional RiskCategory for partners in active conflict
        box_c = risk_color(risk) if risk else color
        cv2.rectangle(img, (x1, y1), (x2, y2), box_c, 2)

        parts = [f"#{t['track_id']}", CLASS_LABELS.get(t["cls"], t["cls"])]
        if t.get("speed_kmh") is not None:
            parts.append(f"{t['speed_kmh']:.0f} km/h")
        if show_conf and t.get("conf") is not None:
            parts.append(f"{t['conf']:.2f}")
        text = " ".join(parts)

        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.42, 1)
        ty = y1 - 4 if y1 - th - 8 > 0 else y2 + th + 8
        cv2.rectangle(img, (x1, ty - th - 3), (x1 + tw + 4, ty + 3), box_c, -1)
        _label(img, text, (x1 + 2, ty), C_BG, 0.42)
    return img


def draw_hud(
    frame: np.ndarray,
    hud: dict,
) -> np.ndarray:
    """hud: {fps, active, events, camera, status, risk_summary?} — top status strip."""
    img = frame
    h, w = img.shape[:2]
    strip = np.zeros((26, w, 3), dtype=np.uint8)
    strip[:] = C_BG
    img[0:26, :] = cv2.addWeighted(img[0:26, :], 0.25, strip, 0.75, 0)

    left = hud.get("camera", "")
    if left:
        _label(img, f"CAM {left}", (8, 17), C_ACCENT, 0.45)
    x = 8 + (len(str(left)) * 11 + 40)
    if hud.get("status"):
        _label(img, str(hud["status"]).upper(), (x, 17), C_MUTED, 0.42)
        x += len(str(hud["status"])) * 9 + 24
    if hud.get("fps") is not None:
        _label(img, f"{hud['fps']:.1f} FPS", (x, 17), C_TEXT, 0.42)
        x += 90
    if hud.get("active") is not None:
        _label(img, f"ACTIVE {hud['active']}", (x, 17), C_TEXT, 0.42)
        x += 110
    if hud.get("events") is not None:
        _label(img, f"EVENTS {hud['events']}", (x, 17), C_MED if hud["events"] else C_MUTED, 0.42)

    right = hud.get("risk_banner")
    if right:
        cat, txt = right
        color = risk_color(cat)
        (tw, _), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        cv2.rectangle(img, (w - tw - 14, 3), (w - 6, 23), color, -1)
        _label(img, txt, (w - tw - 10, 17), C_BG, 0.45)
    return img


def encode_jpeg(frame: np.ndarray, quality: int = 80) -> bytes:
    ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise RuntimeError("JPEG encode failed")
    return buf.tobytes()


def draw_conflict_marker(
    frame: np.ndarray, conflict_point_px: tuple[int, int], cat: RiskCategory, ttc: Optional[float]
) -> np.ndarray:
    """Marker at the projected conflict point (real CPA from analytics)."""
    img = frame
    cx, cy = conflict_point_px
    color = risk_color(cat)
    cv2.circle(img, (cx, cy), 16, color, 1, cv2.LINE_AA)
    cv2.drawMarker(img, (cx, cy), color, cv2.MARKER_CROSS, 14, 1)
    txt = "CONFLICT"
    if ttc is not None:
        txt += f" TTC {ttc:.1f}s"
    _label(img, txt, (cx + 20, cy - 8), color, 0.45)
    return img
