"""YOLOv8 ONNX detector (CPU) with explicit, tested pre/post-processing.

Contract (verified against the shipped weights, see research/references.md):
  input  : images  [1, 3, 640, 640] float32, RGB, 0..1
  output : output0 [1, 84, 8400]    = 4 box coords (cx,cy,w,h) + 80 class scores

Reference: Ultralytics YOLOv8 architecture (research/model_selection.md §1).
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
import onnxruntime as ort

from roadguard.config import settings
from roadguard.detection.classes import build_class_map, load_coco_names
from roadguard.logging_conf import get_logger
from roadguard.schemas import Detection

log = get_logger("detection")


def letterbox(img: np.ndarray, new_shape: int = 640) -> tuple[np.ndarray, float, tuple[float, float]]:
    """Resize with aspect-ratio-preserving padding. Returns (canvas, ratio, (pad_x, pad_y))."""
    h, w = img.shape[:2]
    r = min(new_shape / h, new_shape / w)
    nh, nw = int(round(h * r)), int(round(w * r))
    resized = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
    canvas = np.full((new_shape, new_shape, 3), 114, dtype=np.uint8)
    pad_x, pad_y = (new_shape - nw) / 2.0, (new_shape - nh) / 2.0
    top, left = int(round(pad_y - 0.1)), int(round(pad_x - 0.1))
    canvas[top:top + nh, left:left + nw] = resized
    return canvas, r, (left, top)


def nms(boxes: np.ndarray, scores: np.ndarray, iou_thr: float) -> list[int]:
    """Pure-numpy NMS (greedy). boxes: (N,4) xyxy."""
    if len(boxes) == 0:
        return []
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)
    order = scores.argsort()[::-1]
    keep: list[int] = []
    while order.size > 0:
        i = int(order[0])
        keep.append(i)
        if order.size == 1:
            break
        rest = order[1:]
        xx1 = np.maximum(x1[i], x1[rest])
        yy1 = np.maximum(y1[i], y1[rest])
        xx2 = np.minimum(x2[i], x2[rest])
        yy2 = np.minimum(y2[i], y2[rest])
        inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
        iou = inter / np.maximum(areas[i] + areas[rest] - inter, 1e-9)
        order = rest[iou <= iou_thr]
    return keep


def decode_yolov8(
    output: np.ndarray,
    conf_thr: float,
    iou_thr: float,
    supported_cls_ids: Optional[set[int]] = None,
) -> np.ndarray:
    """Decode YOLOv8 output, optionally limiting NMS to supported class IDs.

    Class argmax and confidence are still computed across all model classes first;
    filtering happens afterwards so supported detections retain identical semantics.
    """
    pred = output[0]  # (84, 8400)
    boxes = pred[:4].T          # (8400, 4) cx,cy,w,h
    scores = pred[4:].T         # (8400, 80)
    cls_ids = scores.argmax(axis=1)
    conf = scores[np.arange(scores.shape[0]), cls_ids]
    mask = conf > conf_thr
    if supported_cls_ids is not None:
        # Preserve the model-wide argmax, but avoid NMS for classes RoadGuard cannot use.
        mask &= np.isin(cls_ids, tuple(supported_cls_ids))
    if not mask.any():
        return np.zeros((0, 6), dtype=np.float32)
    boxes, conf, cls_ids = boxes[mask], conf[mask], cls_ids[mask]
    # xywh → xyxy
    out = np.empty_like(boxes)
    out[:, 0] = boxes[:, 0] - boxes[:, 2] / 2
    out[:, 1] = boxes[:, 1] - boxes[:, 3] / 2
    out[:, 2] = boxes[:, 0] + boxes[:, 2] / 2
    out[:, 3] = boxes[:, 1] + boxes[:, 3] / 2
    # class-aware NMS
    final: list[np.ndarray] = []
    for c in np.unique(cls_ids):
        idx = np.where(cls_ids == c)[0]
        keep = nms(out[idx], conf[idx], iou_thr)
        sel = idx[keep]
        final.append(np.column_stack([out[sel], conf[sel], cls_ids[sel].astype(np.float32)]))
    return np.vstack(final).astype(np.float32)


class YoloV8Detector:
    """Loads ONNX weights once; `detect()` runs full pre/post-processing."""

    def __init__(
        self,
        weights: Optional[Path] = None,
        conf_threshold: Optional[float] = None,
        iou_threshold: Optional[float] = None,
        input_size: Optional[int] = None,
    ) -> None:
        self.weights = Path(weights or (settings.models_dir / settings.detector_weights))
        self.conf_threshold = conf_threshold if conf_threshold is not None else settings.det_conf_threshold
        self.iou_threshold = iou_threshold if iou_threshold is not None else settings.det_iou_threshold
        self.input_size = input_size or settings.det_input_size
        self._session: Optional[ort.InferenceSession] = None
        self._input_name = "images"
        self.class_map: dict[int, str] = {}
        self.last_infer_ms: float = 0.0
        self._load()

    def _load(self) -> None:
        if not self.weights.exists():
            raise FileNotFoundError(
                f"model weights not found at {self.weights}. "
                "Run scripts/fetch_models.sh (see README → Model setup)."
            )
        coco_path = settings.models_dir / settings.class_map_file
        self.class_map = build_class_map(load_coco_names(coco_path))
        # Render Free has a tight shared-CPU quota. A small, explicit thread pool
        # avoids oversubscription; both values remain environment-configurable.
        cv2.setNumThreads(max(1, settings.opencv_threads))
        so = ort.SessionOptions()
        so.intra_op_num_threads = max(1, settings.det_intra_op_threads)
        so.inter_op_num_threads = max(1, settings.det_inter_op_threads)
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self._session = ort.InferenceSession(
            str(self.weights), sess_options=so, providers=["CPUExecutionProvider"]
        )
        inp = self._session.get_inputs()[0]
        self._input_name = inp.name
        shape = inp.shape
        if len(shape) == 4 and isinstance(shape[2], int):
            self.input_size = shape[2]
        out = self._session.get_outputs()[0]
        log.info(
            "detector loaded: %s in=%s out=%s classes=%d provider=%s intra_threads=%d inter_threads=%d opencv_threads=%d",
            self.weights.name, inp.shape, out.shape, len(self.class_map),
            self._session.get_providers()[0], so.intra_op_num_threads,
            so.inter_op_num_threads, settings.opencv_threads,
        )

    @property
    def loaded(self) -> bool:
        return self._session is not None

    def detect(self, frame_bgr: np.ndarray, frame_idx: int = 0, t: float = 0.0) -> list[Detection]:
        """Run detection on a BGR frame; returns RoadGuard-class detections in ORIGINAL coords."""
        assert self._session is not None, "detector not loaded"
        canvas, ratio, (pad_x, pad_y) = letterbox(frame_bgr, self.input_size)
        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        x = np.ascontiguousarray(rgb.transpose(2, 0, 1))[None].astype(np.float32) / 255.0
        t0 = time.perf_counter()
        (raw,) = self._session.run(None, {self._input_name: x})
        self.last_infer_ms = (time.perf_counter() - t0) * 1000.0
        dets = decode_yolov8(
            raw, self.conf_threshold, self.iou_threshold,
            supported_cls_ids=set(self.class_map),
        )
        results: list[Detection] = []
        for x1, y1, x2, y2, conf, cls_id in dets:
            rg_cls = self.class_map.get(int(cls_id))
            if rg_cls is None:
                continue  # unsupported class for this model (e.g. coco-only extras)
            # undo letterbox → original frame coordinates
            ox1 = (x1 - pad_x) / ratio
            oy1 = (y1 - pad_y) / ratio
            ox2 = (x2 - pad_x) / ratio
            oy2 = (y2 - pad_y) / ratio
            h, w = frame_bgr.shape[:2]
            ox1, oy1 = max(0.0, ox1), max(0.0, oy1)
            ox2, oy2 = min(float(w - 1), ox2), min(float(h - 1), oy2)
            if ox2 - ox1 < 2 or oy2 - oy1 < 2:
                continue
            results.append(
                Detection(cls=rg_cls, conf=round(float(conf), 4),
                          x1=round(ox1, 1), y1=round(oy1, 1),
                          x2=round(ox2, 1), y2=round(oy2, 1),
                          frame_idx=frame_idx, t=round(t, 3))
            )
        return results


def os_cpu_count() -> Optional[int]:
    import os

    return os.cpu_count()


_detector: Optional[YoloV8Detector] = None


def get_detector(weights: Optional[Path] = None, force_reload: bool = False) -> YoloV8Detector:
    """Process-wide shared detector (ONNX sessions are expensive to create)."""
    global _detector
    if _detector is None or force_reload or (weights is not None and weights != _detector.weights):
        _detector = YoloV8Detector(weights=weights)
    return _detector


def try_get_detector() -> tuple[Optional[YoloV8Detector], str]:
    """Return (detector, detail). Never raises — used by health endpoints."""
    try:
        return get_detector(), "ok"
    except Exception as exc:  # noqa: BLE001 — health check must not crash
        return None, str(exc)
