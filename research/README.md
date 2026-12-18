# RoadGuard AI — Research Package

> Phase 1 deliverable of the RoadGuard AI development program.
> Research was performed **before** any implementation code was written, using official
> documentation, peer-reviewed papers, government/standards sources and credible technical sites.
> Every factual claim in these documents carries a source reference; see [`references.md`](references.md).

## Documents

| Document | Purpose |
|---|---|
| [`literature_review.md`](literature_review.md) | Survey of object detection, multi-object tracking, traffic conflict techniques, TTC/PET, trajectory prediction, calibration/speed estimation, streaming architecture, privacy |
| [`technology_comparison.md`](technology_comparison.md) | Head-to-head comparisons: YOLO family, trackers, streaming stacks, databases, frontend stacks — with compute, licensing and complexity notes |
| [`dataset_analysis.md`](dataset_analysis.md) | Available road-user datasets, COCO coverage of the 8 required classes, Indian-specific datasets (IDD, ThirdEye Indian Road Dataset) and the fine-tuning strategy |
| [`model_selection.md`](model_selection.md) | Selected models/algorithms and why, including rejected alternatives |
| [`architecture_decisions.md`](architecture_decisions.md) | Architecture Decision Records (ADR-001…) for the system |
| [`references.md`](references.md) | Full reference list with URLs |
| [`risks_and_limitations.md`](risks_and_limitations.md) | Technical, legal and epistemic risks; explicit limitations of the system |

## Research method

1. **Source acquisition** — searches were run against official documentation (Ultralytics,
   FastAPI, MOTChallenge), peer-reviewed literature (arXiv, Springer, MDPI, FHWA reports),
   dataset cards (Hugging Face, official dataset portals) and legal analyses of India's DPDP Act.
2. **Extraction** — benchmark numbers are quoted *only* where a source states them, with the
   source attached. No number in this package was estimated, extrapolated or invented.
3. **Review** — the Root Architect reviewed each claim against its source before the
   architecture was approved (see `architecture_decisions.md` for approval record).
4. **Honesty rules applied throughout** — near-miss prediction is *never* described as
   guaranteed collision prediction; risk thresholds are labelled initial/unvalidated;
   performance targets are distinguished from measured results.

## Key research conclusions (summary)

1. **Detection** — YOLOv8n/YOLO11n-class one-stage detectors are the right fit for CPU-only
   CCTV analysis (YOLOv8n: 37.3 mAP@0.5:0.95 on COCO, ~80 ms/frame CPU ONNX per Ultralytics;
   YOLO11n: 39.5 mAP, ~56 ms CPU). ONNX Runtime avoids a multi-gigabyte CUDA/PyTorch install.
2. **Tracking** — ByteTrack (associating *every* detection box with a two-stage IoU matching
   + Kalman filter) is the best complexity/robustness trade-off for this project; BoT-SORT's
   camera-motion compensation and Re-ID are documented as future upgrades.
3. **Conflict measures** — TTC and PET have canonical definitions (Hayward 1971; FHWA
   SSAM manual). SSAM's default conflict thresholds (TTC ≤ 1.5 s) are adopted as *initial,
   configurable* thresholds, not universal truths.
4. **Calibration** — a planar homography from four coplanar ground-control points with known
   real-world distances is the accepted method for monocular CCTV speed/distance measurement;
   validation with extra checkpoint points is required because a homography always fits four
   points even when they are wrong.
5. **Indian classes** — COCO covers the six baseline classes (person, bicycle, car,
   motorcycle, bus, truck). Auto-rickshaw and e-rickshaw are **not** in COCO; IDD (46.5k
   images, 40 classes incl. `autorickshaw`) and the ThirdEye Indian Road Dataset provide the
   fine-tuning route. This is documented as a planned model-upgrade path, not claimed as done.
6. **Privacy** — CCTV footage of identifiable people is personal data under India's DPDP
   Act 2023; the system design keeps raw frames on-premise, supports retention limits and
   avoids storing identity-bearing data beyond evidence clips (see risks_and_limitations.md §4).
7. **Licensing** — Ultralytics YOLOv8 weights are AGPL-3.0; this constrains redistribution
   (documented in risks §5). The core RoadGuard code is Apache-2.0 (repository LICENSE).
