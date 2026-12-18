# RoadGuard AI — Literature Review

Status: **complete** · Reviewed by: Root Architect · Basis: sources in [`references.md`](references.md)

---

## 1. Object detection for road users

### 1.1 One-stage YOLO detectors

YOLO has evolved through many generations. For RoadGuard the relevant comparison is between
the Ultralytics line (YOLOv8, YOLO11/YOLOv11) and older YOLOv5, plus transformer alternatives
(RT-DETR).

Ultralytics' own comparison documents [R1] that:

| Model | Input | COCO mAP50-95 | CPU speed (ONNX, ms) | Params (M) |
|---|---|---|---|---|
| YOLOv8n | 640 | 37.3 | 80.4 | 3.2 |
| YOLOv8s | 640 | 44.9 | 128.4 | 11.2 |
| YOLO11n | 640 | 39.5 | 56.1 | 2.6 |
| YOLO11s | 640 | 47.0 | 90.0 | 9.4 |

(A second independent survey [R2] reproduces the same YOLOv8n/YOLO11n figures.)

Architectural differences: YOLOv8 uses an anchor-free decoupled head with C2f blocks; YOLO11
replaces C2f with C3k2 blocks and adds a C2PSA attention module in the backbone, giving higher
mAP at lower parameter count [R1][R2].

**Relevance:** RoadGuard must run on CPU-only CCTV hardware. YOLOv8n/YOLO11n class models
deliver usable accuracy at ~56–90 ms/frame on CPU — the correct operating point. Larger
variants (m/l/x) exceed real-time budgets on CPU without a GPU.

### 1.2 Class coverage

COCO's 80 classes include `person`, `bicycle`, `car`, `motorcycle`, `bus`, `truck` — the six
baseline classes required by RoadGuard. They do **not** include auto-rickshaw or e-rickshaw
(see [`dataset_analysis.md`](dataset_analysis.md)).

### 1.3 Alternatives considered

- **Faster R-CNN / DETR-class two-stage or transformer detectors** — higher accuracy at
  large sizes but 5–20× the compute; unsuitable for real-time CPU CCTV [R2].
- **RT-DETR** — competitive real-time transformer detector; viable future option, but the
  ONNX+YOLO ecosystem is more mature for deployment (documented in technology_comparison.md).

---

## 2. Multi-object tracking

### 2.1 SORT / DeepSORT lineage

SORT [R3] associated detections with a Kalman filter + Hungarian matching on IoU. DeepSORT [R4]
added appearance (Re-ID) features to reduce identity switches. Both are canonical baselines.

### 2.2 ByteTrack

ByteTrack [R5] (ECCV 2022) associates **almost every detection box**, including low-confidence
ones, using a two-stage scheme:

1. High-score detections (score ≥ τ_high, default 0.6) matched to all tracks by IoU.
2. Unmatched tracks then matched to low-score detections by IoU; low-score matches are used to
   recover occluded objects, not to spawn new tracks.

Reported results (MOT17 test, from the paper): **80.3 MOTA, 77.3 IDF1, 63.1 HOTA at ~30 FPS
(V100, YOLOX-X detector)** [R5]. ByteTrack improves SORT's MOTA 74.6→76.6 and IDF1 76.9→79.3
on MOT17 half-validation with ID switches 291→159 [R5]. On MOT20 (crowded): 77.8 MOTA, 75.2 IDF1.

Key finding for RoadGuard: **IoU-only association with a Kalman filter matches or beats Re-ID
for MOTA/IDs when detections are decent**, and is far cheaper — no appearance network needed
on CPU [R5][R6].

### 2.3 BoT-SORT

BoT-SORT [R6] (2022) extends ByteTrack with camera-motion compensation (CMC), a redesigned
Kalman state, and optional IoU+Re-ID fusion. Reported MOT17: BoT-SORT 80.6 MOTA / 79.5 IDF1 /
64.6 HOTA; BoT-SORT-ReID 80.5 MOTA / 80.2 IDF1 / 65.0 HOTA [R6]. Re-ID adds identity robustness
in crowds but requires an appearance model (compute + model licensing).

**Decision:** implement ByteTrack faithfully (Kalman + two-stage IoU association) as the
baseline tracker; document BoT-SORT CMC/Re-ID as an upgrade path for moving cameras/crowds.

### 2.4 Evaluation metrics

- **MOTA** = 1 − Σ(FN + FP + IDSW)/ΣGT — frame-level, dominated by detection errors;
  can be negative [R7][R8].
- **IDF1** — trajectory-level identity F1 (IDP/IDR harmonic mean); measures *how long each
  identity is kept correct* [R7][R9].
- **HOTA** — geometric mean of detection and association accuracy, averaged over IoU
  thresholds; recommended as the balanced single number [R8].

RoadGuard's QA agent reports MOTA/IDF1 only where ground truth exists; otherwise it reports
proxy metrics (ID-switch count, track fragmentation) and says so explicitly.

---

## 3. Traffic conflict technique & surrogate safety measures

### 3.1 Conflict definition

The classic definition from the first Traffic Conflict Technique workshop (Oslo, 1977;
Amundsen & Hydén): *"an observable situation in which two or more road users approach each
other in space and time to such an extent that there is a risk of collision if their movements
remain unchanged"* [R10][R11]. Hayward (1971) contributed the operational TTC computation by
dividing distance by speed difference along the approach [R11].

### 3.2 Time-to-Collision (TTC)

TTC = time remaining until collision **if both road users continue at their current speed and
trajectory** (constant-velocity assumption). Two canonical formulations:

- **Hayward's pairwise TTC**: ΔD / ‖ΔV‖ between two road users on the road plane [R11].
- **SSAM's conflict-point TTC**: difference between the encroachment end time of one road user
  and the projected arrival time of the other at the conflict point [R12].

SSAM (FHWA) treats an event as a conflict when **0 < TTC ≤ 1.5 s** (default, overridable) and
records min-TTC over the event [R12][R13]. TTC is undefined (not zero) when the road users are
not on a collision course — an important implementation detail: *TTC overestimates severity in
some near-crash situations and is undefined without a collision course* [R14].

**RoadGuard implication:** compute TTC only when relative velocity points at the other object;
otherwise report "no collision course" rather than a number. Report **minimum TTC** over the
interaction as the severity measure [R12].

### 3.3 Post-Encroachment Time (PET)

PET (Cooper) = time between one road user **leaving** a conflict point/area and the other
**arriving** at it [R11][R14]. It applies even without evasive action, unlike TTC [R11].
Minimum PET over the interaction is the severity value; **PET = 0 indicates a collision**
[R13]. SSAM's default PET threshold for conflict classification: **PET ≤ 5.0 s** [R13].

Implementation requirements from the literature: PET needs (a) a defined conflict zone, and
(b) entry/exit times per road user — both derivable from calibrated trajectories. Noisy or
missing trajectories must degrade to "PET unavailable" rather than a fabricated number [R14].

### 3.4 Other surrogates (context)

Deceleration Rate to Avoid a Crash (DRAC/MaxD), maximum speed (MaxS) and speed difference
(DeltaS) are additional SSAM measures [R12]. RoadGuard's initial scope is TTC, PET, minimum
distance and relative speed; DRAC is roadmap material.

---

## 4. Trajectory prediction

RoadGuard's conflict detection uses **short-horizon constant-velocity extrapolation** of
calibrated trajectories (1–3 s), which matches the TTC/PET definitions above. Learned
trajectory predictors (Social-LSTM, Trajectron++, transformers) exist but: (a) require
per-domain training data, (b) add heavy compute, (c) introduce uncertainty calibration
problems. Literature-based conflict analysis (SSAM-style) does not require them [R12][R13].
RoadGuard therefore labels all projected paths as **extrapolations under constant-velocity
assumption**, never as predictions of intent.

---

## 5. Camera calibration, homography and speed estimation

### 5.1 Planar homography

For a fixed camera viewing an approximately flat road, a plane-to-plane homography maps image
pixels to road-plane metres. Four coplanar point correspondences with known world coordinates
determine the 8-DOF homography via DLT [R15][R16]. Lens distortion should be corrected
*before* fitting H [R16].

### 5.2 Validation discipline

A homography will fit any four points — including wrong ones. Best practice from the
forensic-speed literature [R15][R16]:

- spread ground-control points across the measurement region;
- validate with **extra checkpoint points** (leave-one-out residuals);
- take **median of per-step speeds**, not end-to-end distance/duration;
- take timestamps from the video stream (frame index ÷ fps), never wall-clock;
- re-validate when the camera mount may have moved.

### 5.3 Reported accuracy

- ForeSpeed study [R15]: calibrated planar homography achieved average speed error
  ≈ −0.96 mph; 85% of estimates within ±2 mph, with **strong-perspective scenes showing
  much larger uncertainty** (up to >12 mph in some cases).
- CCTV intersection study [R17]: speed MAE 1.04–1.19 km/h against loop-detector ground
  truth when calibrated.
- Perspective-corrected linear methods were found as accurate as more complex learned
  regressors for fixed cameras [R17].

**RoadGuard implication:** speed values are estimates with perspective-dependent error; the
UI and API must expose them as estimates with a confidence indicator, and must never present
them as instrument-grade measurements.

---

## 6. Indian traffic & datasets (summary; details in dataset_analysis.md)

- **IDD** (IIIT-Hyderabad, Intel, UC San Diego, 2018→2023): 46,588 images / 40 classes
  including `autorickshaw`, `animal`, `vehicle fallback`; collected in Bengaluru & Hyderabad;
  designed exactly for unstructured Indian traffic [R18][R19].
- **ThirdEye Indian Road Dataset**: 8,437 clips / 645,714 annotated frames / 3.67M detections
  (BDD100K format) with `autorickshaw` class; **machine-generated labels, not human-verified** —
  usable for fine-tuning, not for benchmarking [R20].
- Mixed-traffic characteristics that matter for the risk model: informal lane discipline,
  pedestrians crossing anywhere, high two-wheeler share, heterogeneous speeds, auto-rickshaws
  with distinct dynamics [R18].

---

## 7. Real-time video & streaming architecture

Design patterns validated for this class of system (official documentation [R21][R22]):

- **WebSocket** for server→client low-latency push (annotated frames, event notifications).
- **MJPEG/HTTP chunked** as a fallback for simple `<img>` playback.
- **Job queue + worker thread(s)** for batch video analysis with progress reporting;
  results persisted immediately so history survives restarts.
- **REST** for CRUD, history queries, exports (cacheable, easy to test).

Processing must be decoupled from request handling: FastAPI async routes accept work,
a background worker runs the CV pipeline, and progress/state lives in the database.

---

## 8. Privacy & CCTV data protection

India's **Digital Personal Data Protection Act, 2023** (assent 11 Aug 2023; Rules notified
Nov 2025 with phased application) treats CCTV footage of identifiable individuals as personal
data; processing requires consent or a recognised legitimate use; obligations include security
safeguards (encryption/masking), access control, access-log retention (≥1 year under Rules),
breach notification (72-hour detailed report to the Board) and purpose-limited retention
[R23][R24][R25]. Penalties reach ₹250 crore for security failures [R24]. Anonymised data
(outside re-identification scope) falls outside the Act's purview [R25].

**RoadGuard design consequences** (implemented in configuration, see risks §4):
raw video stays on the operator's machine; retention days are configurable; exports are
explicit user actions; no identity recognition (no face recognition / re-id of people) is
performed; access is single-operator in the current release (documented gap).

---

## 9. False-positive / false-negative reduction

Techniques adopted from practice [R5][R12][R14]:

- two-stage tracker association (recovers low-confidence true objects, filters background FPs);
- conflict events require **persistent** evidence (min TTC below threshold across ≥ N frames)
  rather than a single-frame spike;
- risk score carries a **confidence** component from data quality (track length, calibration
  status, frame rate);
- thresholds are configurable and must be validated on labelled data before being called
  calibrated (they are *initial* in this release).

---

## 10. Gaps identified for RoadGuard

1. No labelled Indian near-miss dataset was found → precision/recall of conflict detection
   cannot be honestly claimed; QA reports will state "not measurable without labelled data"
   and provide the harness instead.
2. Auto-rickshaw/e-rickshaw require fine-tuned weights (planned; not claimed as complete).
3. Re-ID-based tracking and camera-motion compensation are documented upgrades, not baseline.
