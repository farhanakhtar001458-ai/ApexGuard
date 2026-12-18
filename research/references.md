# RoadGuard AI — References

Numbering `[Rn]` is used across the research documents. All URLs were retrieved during
Phase 1 research (2026-12-18).

## Detection

- **[R1]** Ultralytics Docs — *YOLO11 vs YOLOv8 comparison* (official benchmark tables:
  YOLOv8n 37.3 mAP / 80.4 ms CPU-ONNX; YOLO11n 39.5 mAP / 56.1 ms CPU-ONNX).
  https://docs.ultralytics.com/compare/yolo11-vs-yolov8
- **[R2]** *Ultralytics YOLO Evolution: An Overview of YOLO26, YOLO11, YOLOv8, and YOLOv5
  Object Detectors* (arXiv:2510.09653). https://arxiv.org/html/2510.09653v2
- **[R2b]** *YOLOv11 Demystified: A Practical Guide to High-Performance Object Detection*
  (arXiv:2604.03349). https://arxiv.org/html/2604.03349

## Tracking

- **[R3]** Bewley et al., *Simple Online and Realtime Tracking* (SORT), arXiv:1706.03762.
  https://arxiv.org/abs/1706.03762
- **[R4]** Wojke et al., *Simple Online and Realtime Tracking with a Deep Association Metric*
  (DeepSORT), arXiv:1703.07863. https://arxiv.org/abs/1703.07863
- **[R5]** Zhang et al., *ByteTrack: Multi-Object Tracking by Associating Every Detection Box*
  (ECCV 2022), arXiv:2110.06864 — 80.3 MOTA / 77.3 IDF1 / 63.1 HOTA on MOT17 test at ~30 FPS;
  SORT comparison 74.6→76.6 MOTA.
  https://arxiv.org/abs/2110.06864 · https://link.springer.com/chapter/10.1007/978-3-031-20047-2_1
- **[R6]** Aharon et al., *BoT-SORT: Robust Associations Multi-Pedestrian Tracking*,
  arXiv:2206.14651 — BoT-SORT 80.6 MOTA / 79.5 IDF1 / 64.6 HOTA; BoT-SORT-ReID 80.5 / 80.2 / 65.0
  (MOT17). https://arxiv.org/abs/2206.14651 · https://github.com/NirAharon/BoT-SORT
- **[R7]** Milan et al., *MOTChallenge: A Benchmark for Single-Camera Multiple Target Tracking*
  (IJCV 2021) — CLEAR-MOT/MOTA, IDF1 definitions.
  https://link.springer.com/article/10.1007/s11263-020-01393-0
- **[R8]** MOTChallenge results (metric definitions: MOTA, IDF1, HOTA).
  https://motchallenge.net/results/3D_MOT_2015/?chl=3&orderBy=IDF1&orderStyle=DESC&det=Public
- **[R9]** Ristani et al., *Performance Measures and a Data Set for Multi-Target, Multi-Camera
  Tracking* (IDF1), ECCV 2016 workshops. https://arxiv.org/abs/1609.01775
  · explainer: https://computervisiononline.com/explains/idf1/
- **[R9b]** Microsoft Computer Vision Recipes — Multi-Object Tracking FAQ (MOTA/IDF1/ID-switch).
  https://microsoft.github.io/computervision-recipes/scenarios/tracking/FAQ.html

## Traffic conflicts, TTC, PET

- **[R10]** Amundsen & Hydén (1977), first Traffic Conflict Technique workshop, Oslo —
  classic conflict definition (as summarised in MDPI *Detection Method for All Types of Traffic
  Conflicts in Work Zones*, Sustainability 2022, 14(21), 14159).
  https://www.mdpi.com/2071-1050/14/21/14159
- **[R11]** Tarko, *Safe Mobility: Challenges, Methodology and Solutions* (ICTCT/SMoS library,
  2018) — Hayward (1971) TTC = ΔD/‖ΔV‖; PET (Cooper); applicability limits of TTC/PET.
  https://ictct.net/wp-content/uploads/SMoS_Library/LIB_Tarko_2018.pdf
- **[R12]** FHWA-RD-03-050, *Algorithms for Surrogate Measures of Safety at Intersections*
  (SSAM manual) — TTC = t4−t3 conflict-point definition; min-TTC over event; MaxS/DeltaS.
  https://www.fhwa.dot.gov/publications/research/safety/03050/07.cfm
- **[R13]** FHWA-HRT-10-038, *Balancing Safety and Capacity in an Adaptive Signal Control
  System* — SSAM defaults: conflict when 0 < TTC ≤ 1.5 s and PET ≤ 5.0 s; PET = 0 → collision.
  https://www.fhwa.dot.gov/publications/research/safety/10038/003.cfm
- **[R14]** Ismail et al., *Automated Analysis of Pedestrian-Vehicle Conflicts Using Video Data*
  — TTC overestimation caveats; PET reliability discussion.
  http://n.saunier.free.fr/saunier/stock/ismail09conflicts.pdf

## Calibration & speed estimation

- **[R15]** *ForeSpeed: A Real-World Video Dataset of CCTV Cameras with Different Settings for
  Vehicle Speed Estimation* (arXiv:2512.19364 / PMC) — planar homography from 4 coplanar
  points; distortion-first pipeline; error analysis (≈ −0.96 mph mean error; 85% within ±2 mph;
  strong-perspective uncertainty >12 mph in some cases).
  https://arxiv.org/html/2512.19364v1 · https://pmc.ncbi.nlm.nih.gov/articles/PMC13705909/
- **[R16]** M. Karim, *Roadside Camera Calibration for Speed Estimation (2026)* — intrinsics →
  extrinsics order, ground-control point practice, leave-one-out validation, median-of-steps
  speed, timestamp discipline.
  https://www.mkarim.us/blog/2026-08-30-roadside-camera-calibration-speed-estimation.html
- **[R17]** *Intelligent CCTV for Urban Design: AI-Based Analysis of Soft Infrastructure at
  Intersections* (arXiv:2605.05402) — homography speed method + sliding-window speed; validation
  against references; physics-based calibration outperforms learned regressors.
  https://arxiv.org/html/2605.05402 · supporting: https://pmc.ncbi.nlm.nih.gov/articles/PMC13765599/

## Datasets (Indian)

- **[R18]** Gidim, Kakadiaris et al., *IDD: A Dataset for Exploring Problems of Autonomous
  Navigation in Unstructured Environments* (IIIT-H, Intel, UCSD), arXiv:1811.10229 —
  10,004 images/34 classes original; official portal.
  https://arxiv.org/abs/1811.10229 · http://idd.insaan.iiit.ac.in/dataset/details/
- **[R19]** IDD object-detection statistics (46,588 images, 507,575 objects, 40 classes;
  autorickshaw 32,280 rectangle instances). https://datasetninja.com/idd-detection
- **[R20]** ThirdEye Labs, *Indian Road Dataset* (Hugging Face dataset card) — 8,437 clips,
  645,714 frames, 3,669,119 detections, autorickshaw 5.05% of detections in 80.3% of clips;
  **machine-generated labels, not human-verified**; ~33% detections <0.5 confidence.
  https://huggingface.co/datasets/thirdeyelabs/indian-road-dataset
- **[R20b]** IIIT-H expands IDD (Deccan Chronicle, 2025-09-09).
  https://www.deccanchronicle.com/southern-states/telangana/iiit-h-expands-indian-driving-dataset-for-research-on-indias-chaotic-roads-1902670

## Backend / streaming

- **[R21]** FastAPI official documentation (WebSockets, background tasks, deployment).
  https://fastapi.tiangolo.com/
- **[R22]** Uvicorn documentation (ASGI server, WebSocket lifecycle).
  https://www.uvicorn.org/

## Privacy

- **[R23]** *Cameras, Consent and Compliance: CCTV Surveillance under the DPDPA* (Lexology,
  2026) — CCTV = personal data; lawful bases; Rule 6 security standards; breach duties.
  https://www.lexology.com/library/detail.aspx?g=c999a758-458a-4da0-b583-993bb329b3fd
- **[R24]** *Video Redaction Guide: India DPDP, POPIA & Global Laws 2026* — penalties
  (₹250 cr security failures; ₹200 cr breach-notification failure; ₹50 cr inadequate safeguards);
  anonymisation as technical control.
  https://www.bgblur.com/blog/india-dpdp-popia-global-privacy-laws-video-redaction-guide
- **[R25]** Cyril Amarchand Mangaldas, *FAQs — Digital Personal Data Protection Act, 2023*
  (PDF) — anonymised data out of scope; consent/legitimate-use framework.
  https://www.cyrilshroff.com/wp-content/uploads/2025/12/FAQs-DPDPA.pdf
- **[R25b]** *CCTV and India's Data Protection Law: What Installers Should Know* (CamVerion) —
  DPDP Rules timeline (notified Nov 2025; CCTV-relevant duties phased ~May 2027); retention,
  signage, role-based access.
  https://www.camverion.com/guides/cctv-privacy-law-india-dpdp

## Licensing (model weights)

- **[R26]** Ultralytics legal / licensing (YOLOv8 & YOLO11 code and weights: AGPL-3.0, with
  commercial license option). https://www.ultralytics.com/legal
- **[R27]** Repository mirror used for the ONNX weights (AGPL provenance chain):
  https://github.com/BotHunting/webcam (contains `yolov8.onnx`, YOLOv8n COCO export).

## Model weights provenance (this repository)

- Primary (unrestricted networks): Ultralytics official release assets, e.g.
  https://github.com/ultralytics/assets/releases (yolov8n.pt) → export to ONNX.
- Fallback used in this build environment (github.com + codeload only):
  https://codeload.github.com/BotHunting/webcam/tar.gz/refs/heads/main → `yolov8.onnx`
  (12,836,469 bytes; input `images[1,3,640,640]`, output `output0[1,84,8400]` — verified).
