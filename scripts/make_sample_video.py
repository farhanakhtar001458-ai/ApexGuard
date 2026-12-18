#!/usr/bin/env python3
"""Build a verification scenario video from a REAL traffic photograph.

Method (documented fixture, not production analytics):
  1. crop to the intersection so vehicles are large enough for reliable detection;
  2. run the real YOLOv8 detector on the photograph;
  3. cut out two real vehicle patches (feathered edges);
  4. animate them on crossing paths so each occupies the conflict point at
     times ~0.8 s apart (a genuine low-PET near-miss *in the footage*);
  5. write an MP4 that the full RoadGuard pipeline analyses end-to-end.

The resulting video contains REAL vehicle pixels → real detections → real tracking
→ real homography → real TTC/PET/risk. Nothing downstream is mocked.

Usage:
  python scripts/make_sample_video.py \
      --image image-search/traffic-intersection-top-view-cctv-camer-2.jpg \
      --out data/fixtures/conflict_scenario.mp4
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def feather_patch(patch: np.ndarray, feather: int = 6) -> np.ndarray:
    """Return BGRA patch with feathered alpha edges (softens paste seams)."""
    h, w = patch.shape[:2]
    alpha = np.full((h, w), 255, dtype=np.uint8)
    ramp = np.linspace(0, 255, feather, dtype=np.uint8)
    if feather > 0 and h > 2 * feather and w > 2 * feather:
        alpha[:feather, :] = np.minimum(alpha[:feather, :], ramp[:, None])
        alpha[-feather:, :] = np.minimum(alpha[-feather:, :], ramp[::-1][:, None])
        alpha[:, :feather] = np.minimum(alpha[:, :feather], ramp[None, :])
        alpha[:, -feather:] = np.minimum(alpha[:, -feather:], ramp[::-1][None, :])
    bgra = cv2.cvtColor(patch, cv2.COLOR_BGR2BGRA)
    bgra[:, :, 3] = alpha
    return bgra


def paste(dst: np.ndarray, patch_bgra: np.ndarray, cx: int, cy: int) -> None:
    h, w = patch_bgra.shape[:2]
    x0, y0 = cx - w // 2, cy - h // 2
    x1, y1 = x0 + w, y0 + h
    sx0, sy0 = max(0, -x0), max(0, -y0)
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(dst.shape[1], x1), min(dst.shape[0], y1)
    if x1 <= x0 or y1 <= y0:
        return
    patch = patch_bgra[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
    if patch.size == 0:
        return
    alpha = patch[:, :, 3:4].astype(np.float32) / 255.0
    roi = dst[y0:y1, x0:x1].astype(np.float32)
    blended = patch[:, :, :3].astype(np.float32) * alpha + roi * (1.0 - alpha)
    dst[y0:y1, x0:x1] = blended.astype(np.uint8)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--image", required=True, help="source traffic photograph")
    ap.add_argument("--out", default="data/fixtures/conflict_scenario.mp4")
    ap.add_argument("--seconds", type=float, default=6.0)
    ap.add_argument("--fps", type=float, default=15.0)
    ap.add_argument("--crop", default="120,40,500,340",
                    help="x,y,w,h crop of the source (intersection region)")
    ap.add_argument("--arrival-gap", type=float, default=0.8,
                    help="seconds between A clearing and B arriving at the conflict point")
    args = ap.parse_args()

    from roadguard.detection.detector import get_detector

    full = cv2.imread(args.image)
    if full is None:
        print(f"cannot read image: {args.image}", file=sys.stderr)
        return 2
    cx, cy, cw, ch = (int(v) for v in args.crop.split(","))
    image = full[cy:cy + ch, cx:cx + cw].copy()
    H, W = image.shape[:2]
    print(f"source: {args.image} → crop {W}x{H} at ({cx},{cy})")

    detector = get_detector()
    dets = detector.detect(image, frame_idx=0, t=0.0)
    cars = [d for d in dets if d.cls in {"car", "truck", "bus"} and d.conf > 0.35]
    cars.sort(key=lambda d: (d.x2 - d.x1) * (d.y2 - d.y1), reverse=True)
    if len(cars) < 2:
        print(f"only {len(cars)} vehicles detected — aborting", file=sys.stderr)
        return 3
    print("vehicle patches:")
    for d in cars[:2]:
        print(f"  {d.cls} conf={d.conf:.2f} bbox=({d.x1:.0f},{d.y1:.0f},{d.x2:.0f},{d.y2:.0f})")

    a, b = cars[0], cars[1]
    patch_a = feather_patch(image[int(a.y1):int(a.y2), int(a.x1):int(a.x2)])
    patch_b = feather_patch(image[int(b.y1):int(b.y2), int(b.x1):int(b.x2)])

    # --- crossing paths in crop space; conflict point where they cross ---
    # A: left → right along the lower road; reaches conflict at f=0.5, t = t_c
    start_a, end_a = (10, 225), (490, 120)
    # B: top → bottom; reaches conflict at f≈0.506, t = t_c + gap
    start_b, end_b = (280, 0), (215, H)
    t_c = args.seconds / 2.0          # A crosses at mid-video
    gap = args.arrival_gap            # B crosses gap seconds later

    def path_a(t: float) -> tuple[int, int]:
        f = t / args.seconds          # full traversal over the video
        return int(start_a[0] + (end_a[0] - start_a[0]) * f), \
               int(start_a[1] + (end_a[1] - start_a[1]) * f)

    def path_b(t: float) -> tuple[int, int]:
        # f such that B is at conflict (f≈0.506) when t = t_c + gap
        f = t * 0.506 / (t_c + gap)
        return int(start_b[0] + (end_b[0] - start_b[0]) * f), \
               int(start_b[1] + (end_b[1] - start_b[1]) * f)

    # sanity: conflict point = A at t_c
    conflict = path_a(t_c)
    print(f"conflict point (image): {conflict}; A crosses at t={t_c:.2f}s, "
          f"B at t={t_c + gap:.2f}s (nominal PET≈{gap:.2f}s before zone effects)")

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n_frames = int(args.seconds * args.fps)
    vw = cv2.VideoWriter(str(out_path), cv2.VideoWriter_fourcc(*"mp4v"), args.fps, (W, H))
    if not vw.isOpened():
        print("VideoWriter failed to open", file=sys.stderr)
        return 4

    # tiny camera drift (realism; single static-camera calibration stays valid)
    for i in range(n_frames):
        t = i / args.fps
        dx = int(4 * np.sin(2 * np.pi * t / args.seconds))
        dy = int(2 * np.cos(2 * np.pi * t / args.seconds))
        frame = np.roll(np.roll(image, dx, axis=1), dy, axis=0)
        ax, ay = path_a(t)
        bx, by = path_b(t)
        paste(frame, patch_a, ax + dx, ay + dy)
        paste(frame, patch_b, bx + dx, by + dy)
        vw.write(frame)
    vw.release()
    print(f"wrote {out_path} ({n_frames} frames @ {args.fps} fps)")

    # verification: count detections across several frames
    cap = cv2.VideoCapture(str(out_path))
    counts = []
    for frac in (0.2, 0.45, 0.7):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n_frames * frac))
        ok, fr = cap.read()
        if ok:
            counts.append(len(detector.detect(fr)))
    cap.release()
    print(f"detections at 20%/45%/70% of clip: {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
