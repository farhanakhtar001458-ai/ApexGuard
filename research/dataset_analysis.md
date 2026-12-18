# RoadGuard AI — Dataset Analysis

---

## 1. Required classes vs. available training data

RoadGuard must support 8 road-user classes:

| # | Class | In COCO? | Baseline support |
|---|---|---|---|
| 1 | Person | ✅ `person` | ✅ baseline detector |
| 2 | Bicycle | ✅ `bicycle` | ✅ baseline detector |
| 3 | Car | ✅ `car` | ✅ baseline detector |
| 4 | Motorcycle | ✅ `motorcycle` | ✅ baseline detector |
| 5 | Bus | ✅ `bus` | ✅ baseline detector |
| 6 | Truck | ✅ `truck` | ✅ baseline detector |
| 7 | Auto-rickshaw | ❌ | ⛔ requires fine-tuning (route below) |
| 8 | E-rickshaw | ❌ | ⛔ requires fine-tuning (route below) |

The baseline model (YOLOv8n, COCO weights, AGPL-3.0 [R1]) covers the **first six** classes —
exactly the scope the project brief assigns to the initial baseline. The system's class layer
maps all 8 classes end-to-end (detection → tracking → analytics → dashboard) so that adding
fine-tuned weights requires **no code change**, only a new weights file + class map.

---

## 2. Indian road-user datasets

### 2.1 India Driving Dataset (IDD) — IIIT Hyderabad / Intel / UC San Diego [R18][R19]

- Original release (2018): 10,004 finely annotated images, 182 drive sequences,
  Hyderabad + Bengaluru, 34-class label set.
- Updated (Oct 2023): **46,588 images, 507,575 labelled objects, 40 classes**; splits
  train 31,569 / val 10,225 / test 4,794.
- Contains exactly the classes COCO lacks: **`autorickshaw`** (32,280 rectangle instances —
  one of the most frequent classes [R19]), `vehicle fallback`, `animal`, `billboard`, and
  Indian-specific variations (rider/motorcycle separation, worn vehicles, unstructured edges).
- Strengths: human-annotated, hierarchy labels (4 levels), widely used benchmark for
  unstructured-traffic perception.
- Limitations: dashcam perspective (front-facing vehicle), not CCTV overhead view →
  domain gap for fixed traffic cameras; licensing is research-oriented (check terms before
  commercial use).

### 2.2 ThirdEye Indian Road Dataset [R20]

- 8,437 clips, 645,714 annotated frames, 3,669,119 detections with ByteTrack IDs,
  BDD100K annotation format, Delhi NCR, day/night/dusk/rain.
- Class list includes `autorickshaw` (185,383 detections ≈ 5.05% of all; present in 80.3% of
  clips), `rider`, `vehicle fallback`, `animal`.
- **Critical caveat (stated by the dataset itself): labels are machine-generated, not
  human-verified; ~33% of detections are below 0.5 confidence.** It is a large *pseudo-labelled*
  corpus: useful for fine-tuning pre-training, **not** for accuracy benchmarking [R20].

### 2.3 Others considered

| Dataset | Relevance | Why not primary |
|---|---|---|
| BDD100K (US) | large driving benchmark, 100k clips | no autorickshaw; Western traffic behaviour |
| COCO (2017) | 80-class baseline pretraining | no Indian classes (already used for baseline) |
| KITTI / Cityscapes | automotive perception | European scenes, no autorickshaw |
| UA-DETRAC / MOT17 | tracking benchmarks | not Indian; MOT17 is pedestrian-focused (used only for tracker metrics literature) |
| SIM10K / synthetic | synthetic cars | domain gap |

---

## 3. Indian traffic behaviour factors affecting the risk model

From IDD's analysis [R18] and dataset statistics [R19][R20]:

1. **Mixed, unstructured flow** — lane discipline is weak; road users occupy road space
   laterally in ways unseen in Western datasets → conflict geometries are not just
   lane-following; the conflict detector must work on arbitrary trajectory crossings,
   not lane models.
2. **Heterogeneous vehicle dynamics** — auto-rickshaws and e-rickshaws have distinct
   acceleration/deceleration envelopes and sizes; class-conditional speed sanity limits are
   configured, not assumed universal.
3. **High two-wheeler & pedestrian exposure** — motorcycles and pedestrians are frequent
   conflict partners; PET matters more than TTC for crossing pedestrians (TTC is undefined
   without collision course — literature_review §3.2).
4. **Lighting variation** — day/night/dusk/rain in real corpora; detector confidence
   thresholds must be configurable per camera.

---

## 4. Fine-tuning strategy (documented route, not yet executed)

1. **Collect** CCTV-view clips from target intersections (operator-owned; DPDP-compliant
   notice/retention — see risks §4).
2. **Label** 3–8k frames in YOLO format with the 8 RoadGuard classes; pre-label with the
   baseline detector + manual correction (active learning).
3. **Augment** with IDD crops for `autorickshaw` appearance variety; consider synthetic
   e-rickshaw renders only as supplementary (domain gap risk noted).
4. **Fine-tune** YOLOv8n (or YOLO11n) 100–200 epochs, anchor-free as shipped; evaluate
   mAP50-95 per class on a held-out CCTV split — *not* on IDD test (domain mismatch).
5. **Ship** as `models/roadguard_india_v1.onnx` + `class_map.json`; the detector loads any
   ONNX with the YOLOv8 detect output signature.

**Honesty note:** no fine-tuned weights are shipped in this release. The dashboard marks
auto-rickshaw/e-rickshaw detections as available *only when a model that supports them is
loaded*; with the baseline model those classes are reported as "unsupported by current model"
rather than silently mapped.

---

## 5. Data used in this repository's tests

| Data | Source | Purpose | Committed? |
|---|---|---|---|
| `models/yolov8n.onnx` | mirrored via `scripts/fetch_models.sh` (source: GitHub `BotHunting/webcam` mirror of Ultralytics export; AGPL) | real detection in pipeline tests | no (fetched) |
| `fixtures/traffic_*.jpg` | web image search results | build sample video, smoke tests | no (fetched) |
| `fixtures/conflict_scenario.mp4` | generated by `scripts/make_sample_video.py` from real traffic imagery | end-to-end conflict/risk verification | no (generated) |
| synthetic unit-test frames | drawn in-test (OpenCV) | calibration/tracking math tests | n/a (code) |

No test in this repository claims benchmark accuracy (mAP/IDF1) results; the evaluation
harness exists but requires labelled data the project does not yet have (see TESTING.md).
