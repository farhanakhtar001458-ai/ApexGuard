# RoadGuard AI — Technology Comparison

All benchmark numbers are quoted from the sources in [`references.md`](references.md).
"Licensing" columns reflect the licenses stated by the respective projects.

---

## 1. Object detection

| Option | Accuracy (COCO mAP50-95 @640) | CPU speed | Size | License | Verdict |
|---|---|---|---|---|---|
| **YOLOv8n** (Ultralytics) | 37.3 [R1] | ~80 ms ONNX [R1] | 3.2 M params | AGPL-3.0 | ✅ **Selected** — accuracy/latency/size balance; mature ONNX export |
| YOLO11n (Ultralytics) | 39.5 [R1] | ~56 ms ONNX [R1] | 2.6 M params | AGPL-3.0 | Upgrade path — slightly better; same code path (ONNX), can swap weights |
| YOLOv8s | 44.9 [R1] | ~128 ms [R1] | 11.2 M params | AGPL-3.0 | Too slow for multi-stream CPU |
| YOLOv5n | 28.0 (reported by Ultralytics lineage) | comparable | 1.9 M params | AGPL-3.0 | Older, lower accuracy; rejected |
| Faster R-CNN ResNet50 | ~37–42 (torchvision reported) | 200–800 ms+ | heavy | BSD-3 | Rejected: two-stage too slow on CPU |
| RT-DETR | competitive | GPU-oriented | heavy | Apache-2.0 (original) | Future option; heavier CPU footprint |

**Runtime choice:** ONNX Runtime (MIT license) instead of PyTorch/ultralytics package:
- avoids a ~2–4 GB CUDA-capable PyTorch install on a CPU-only host;
- explicit, auditable pre/post-processing (letterbox, NMS) — no hidden framework behavior;
- works identically in Docker and bare metal.

Trade-off: we must maintain ~150 lines of YOLOv8 pre/post-processing. Accepted — it is
tested by `tests/test_detection.py`.

---

## 2. Multi-object tracking

| Option | Reported quality | Compute | Re-ID model needed | Complexity | Verdict |
|---|---|---|---|---|---|
| **ByteTrack** | MOT17: 80.3 MOTA / 77.3 IDF1 [R5] | low (Kalman + IoU + Hungarian) | no | medium | ✅ **Selected** |
| BoT-SORT | MOT17: 80.6 MOTA / 79.5 IDF1 [R6] | medium (+CMC) | optional | high | Upgrade path (moving cameras) |
| BoT-SORT-ReID | MOT17: 80.5 MOTA / 80.2 IDF1 [R6] | high | yes | high | Rejected for CPU baseline |
| DeepSORT | strong IDF1 [R4] | high (Re-ID net) | yes | high | Rejected for CPU baseline |
| SORT | lower than ByteTrack [R5] | low | no | low | Rejected: worse ID handling |
| OC-SORT | strong on motion-heavy sets | low | no | medium | Documented alternative; ByteTrack has simpler two-stage low-score recovery |

Hungarian assignment is solved with a compact custom implementation (no SciPy dependency)
or SciPy if present — decided in ADR-004.

---

## 3. Backend stack

| Option | Fit | Notes |
|---|---|---|
| **FastAPI + Uvicorn** | ✅ Selected | Async REST, WebSocket, OpenAPI docs generated free; official docs [R21] |
| Flask | slower, no native WS | rejected |
| Django REST | heavy, sync-first | rejected for this scope |

**Job execution:** in-process worker threads + DB-backed job state (SQLite). Celery/Redis
rejected for v1: extra services, no benefit at single-node scale (ADR-005).

---

## 4. Database

| Option | Fit | Notes |
|---|---|---|
| **SQLite (via SQLAlchemy 2.0)** | ✅ Selected | Zero-ops, file-persistent (survives restarts), adequate for thousands of events/day; WAL mode for concurrent reads |
| PostgreSQL | production scale-out | documented in deployment/ as the upgrade path; schema is portable SQLAlchemy |
| TimescaleDB/time-series | overkill for v1 | analytics computed on read + hourly rollups table |

---

## 5. Real-time transport to the dashboard

| Option | Fit | Notes |
|---|---|---|
| **WebSocket (JSON + JPEG base64 frames)** | ✅ Selected | Bidirectional, official FastAPI support [R21]; frames throttled to ~5–10 FPS for the focused camera |
| Server-Sent Events | one-directional only | fallback noted |
| MJPEG HTTP stream | ✅ implemented as secondary endpoint | simple `<img src>` playback, no JS protocol needed |
| WebRTC | lowest latency | rejected for v1: TURN/ICE complexity unsuitable for LAN tool |

---

## 6. Frontend

| Option | Fit | Notes |
|---|---|---|
| **React 18 + Vite + TypeScript** | ✅ Selected | Component model fits the 11-page operations UI; fast dev loop |
| Next.js SSR | no SEO/server needs | rejected (adds complexity) |
| Plain HTML/JS | poor maintainability at this scale | rejected |
| Charts: **Recharts** | ✅ Selected | React-native, declarative, accessible tooltips |
| State: hooks + fetch wrappers | ✅ Selected | No heavy state library needed at this scale |

---

## 7. Video I/O

- **OpenCV (opencv-python-headless)** — decode MP4/AVI, RTSP via FFmpeg backend, webcam;
  write annotated MP4 evidence. Single dependency for all frame I/O [R16].
- **ffmpeg binary** — not required at runtime (OpenCV bundles FFmpeg); Docker image adds it
  only if RTSP over TCP tuning is needed.

---

## 8. Testing

pytest + httpx (FastAPI TestClient/ASGITransport). Coverage targets are stated in
TESTING.md; only tests that actually run are reported (no fabricated results).
