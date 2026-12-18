# RoadGuard AI — Risks & Limitations

Status: reviewed by Root Architect · This document is binding for README/ROADMAP honesty.

---

## 1. Epistemic limits of near-miss prediction (highest priority)

1. **RoadGuard does not predict collisions.** It computes surrogate safety measures
   (TTC, PET, distance, relative speed) on observed trajectories and reports a *risk score*
   describing how close the interaction came to a collision **under a constant-velocity
   assumption**. Driver reaction, braking performance and intent are not modelled.
2. **TTC is undefined without a collision course.** Reporting a TTC number for crossing
   paths where relative velocity does not close the gap would be wrong; the system reports
   "no collision course" and relies on PET/distance instead [R11][R14].
3. **Risk categories LOW/MEDIUM/HIGH (0–39/40–69/70–100) are initial engineering
   thresholds, not scientifically validated boundaries.** They are configurable and must be
   validated against labelled local data before operational use.
4. **No accuracy claims without ground truth.** Near-miss precision/recall cannot be measured
   without a labelled conflict dataset, which the project does not have. Test reports state
   this explicitly; the evaluation harness ships, the numbers do not (until labels exist).

## 2. Detection & tracking limitations

1. **COCO baseline misses auto-rickshaw/e-rickshaw** (not COCO classes). Until the fine-tuned
   India model is trained (dataset_analysis.md §4), those road users may be missed or
   mislabelled (e.g., as `car`/`truck`). The UI shows which model/class-map is active.
2. **Small/far objects** — at CCTV distances a vehicle may be <20 px tall; detector recall
   drops. Confidence threshold is configurable per camera.
3. **Occlusion & ID switches** — ByteTrack reduces but cannot eliminate identity switches in
   dense crowds [R5]; analytics discard evidence below minimum track-length requirements.
4. **Night/rain/glare** — baseline weights are trained on COCO's general distribution;
   performance degrades in adverse conditions (documented in Indian-traffic research [R20]).

## 3. Measurement limitations

1. **Calibration errors propagate to speed/distance.** A wrong 4-point selection still yields
   a mathematically valid homography — validation checkpoints are required (ADR/model
   selection §3). Reported speed error in literature ranges from ~1 km/h (well-calibrated,
   favourable geometry) to >12 mph uncertainty in strong-perspective scenes [R15][R17].
2. **Flat-road assumption.** A single homography assumes a planar road; grades/curves
   introduce systematic far-field error [R16].
3. **Frame rate & timestamping.** Low FPS inflates TTC/PET quantisation error; timestamps
   come from frame index ÷ fps, never wall clock [R16].
4. **RTSP real-world streams** may drop frames, reconnect, or deliver variable FPS — the
   pipeline tolerates gaps but metrics degrade; the system surfaces stream health instead of
   hiding it.

## 4. Privacy & legal (India DPDP Act 2023)

1. CCTV footage of identifiable people is **personal data** [R23][R24]. The operator
   (not this software alone) is the Data Fiduciary and must establish notice/lawful basis.
2. RoadGuard's built-in mitigations: raw video stays on the operator's host; configurable
   retention/purge for uploads and evidence; **no face recognition or identity linkage**;
   exports are explicit user actions; access logs recorded.
3. **Known gaps (v1):** no authentication/authorization layer (single-operator deployment
   assumption — documented), no automatic face/plate anonymisation in exported clips.
   Both are roadmap items; deployments facing DPDP obligations must add access control and
   a retention policy before production use.
4. Penalties under the Act can reach ₹250 cr for security failures [R24] — operators must
   treat footage handling as regulated data.

## 5. Licensing risks

1. **YOLOv8 weights/code are AGPL-3.0** [R26]. Using the weights inside a service requires
   AGPL compliance for the derivative work, or a commercial license from Ultralytics.
   RoadGuard's own code is Apache-2.0 (LICENSE). **Mitigation options:** (a) stay AGPL
   internally, (b) buy Ultralytics enterprise license, (c) swap to a permissively-licensed
   detector (e.g., Apache-2.0 RT-DETR export or a self-trained model — weights you train
   yourself on your own data are yours).
2. The mirrored weights file comes from a third-party GitHub mirror [R27]; provenance is
   recorded and `scripts/fetch_models.sh` prefers official Ultralytics sources when reachable.
3. Datasets (IDD, ThirdEye) have their own terms — check before fine-tuning for commercial
   use; ThirdEye labels are machine-generated and unsuitable as benchmark truth [R20].

## 6. Operational limitations

1. Single-node, SQLite: fine to ~tens of events/minute; PostgreSQL + external queue is the
   documented scale-out path (ADR-006/005).
2. CPU-only throughput ≈ 8–12 FPS per detector stream on a modern4-core (measured on the
   2-core build host: ~92 ms/frame) — several simultaneous live streams will share the budget.
3. No redundancy/HA; backup = copy the SQLite file + `data/` volume (documented in
   deployment docs).
4. Web dashboard has no auth in v1 — bind to trusted networks only.

## 7. What this release explicitly does NOT claim

- ❌ Guaranteed collision prediction
- ❌ Scientifically validated risk thresholds
- ❌ mAP/IDF1/precision/recall figures (no labelled evaluation data — harness only)
- ❌ Auto-rickshaw/e-rickshaw detection (needs fine-tuned model; class support is wired)
- ❌ Production-grade multi-tenant security
