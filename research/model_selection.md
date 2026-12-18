# RoadGuard AI — Model & Algorithm Selection

Reviewed by: Root Architect · Date: 2026-12-18 · Status: **APPROVED**

---

## 1. Object detector

**Selected: YOLOv8n (nano), ONNX export, 640×640, run via ONNX Runtime (CPU).**

| Criterion | Assessment |
|---|---|
| Accuracy | 37.3 mAP50-95 COCO [R1] — adequate for road-user classes at CCTV distances; six required classes are first-class COCO citizens |
| Latency | ~80 ms/frame CPU [R1]; measured **92 ms/frame** on this project's 2-core build host (real measurement, `tests/test_detection.py::test_inference_speed_report`) |
| Size | 12.8 MB fp32 ONNX — fits anywhere |
| Class coverage | 6/8 required classes out of the box; 8-class map ready for fine-tuned weights |
| Licensing | AGPL-3.0 (Ultralytics) — recorded as a constraint (risks §5) |
| Runtime | ONNX Runtime (MIT) — no PyTorch/CUDA dependency |

**Rejected:** YOLOv8s/m (CPU too slow for multi-stream), YOLOv5n (older, lower accuracy),
Faster R-CNN (latency), RT-DETR (heavier runtime), custom-trained detector (no labelled data).

**Upgrade path (documented, not shipped):** YOLO11n (39.5 mAP, ~56 ms CPU [R1]) is a
drop-in ONNX swap; fine-tuned India model for auto-rickshaw/e-rickshaw per
dataset_analysis.md §4.

## 2. Tracker

**Selected: ByteTrack (faithful reimplementation: Kalman filter + two-stage IoU association).**

- Best compute/robustness trade-off; no Re-ID network needed [R5].
- Two-stage association directly serves false-negative reduction (low-score recovery) —
  a stated RoadGuard requirement.
- Rejected for baseline: DeepSORT/BoT-SORT-ReID (Re-ID compute + model weights),
  BoT-SORT CMC (needs camera motion estimation; moving-camera upgrade only).

## 3. Calibration

**Selected: 4-point planar homography (DLT) + validation checkpoints**, OpenCV
`findHomography`, per-camera calibration profiles persisted in the database.

- Canonical for fixed-camera CCTV [R15][R16][R17].
- Requires known real-world distances entered by the operator (never pixel=metre assumption).
- Validation residuals reported per profile (calibration quality visible in the UI).

## 4. Conflict analytics

**Selected:** TTC (Hayward pairwise + CPA refinement), PET (conflict-zone entry/exit),
minimum separation distance, relative speed — combined by a **configurable weighted risk
score** with the brief's initial weights **TTC 50 / PET 30 / distance 10 / relative speed 10**.

- Thresholds (TTC ≤ 1.5 s, PET ≤ 5.0 s for conflict candidacy) taken from SSAM defaults
  [R12][R13] and made configurable.
- Categories LOW 0–39 / MEDIUM 40–69 / HIGH 70–100 are **initial, unvalidated** boundaries
  (stated in UI and docs).
- Uncertainty handling: no collision course → TTC undefined (not 0); missing calibration →
  metric suppressed with explicit "unavailable" reason; every event carries a confidence.

## 5. Backend / frontend / DB

FastAPI + SQLite (SQLAlchemy) + React/Vite/TS + WebSocket — comparisons in
technology_comparison.md §3–6; decisions ADR-004…ADR-008.

## 6. Deployment target (v1)

Single-node, CPU-only, Docker or bare metal; SQLite file volume; 1–4 concurrent camera
streams depending on hardware (each stream ≈ 12–25 FPS×detector latency budget →
processing runs at detector speed, ~8–10 FPS per stream on a modern4-core CPU, less on 2-core).
