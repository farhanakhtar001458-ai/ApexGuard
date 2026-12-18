"""Object detection unit tests: letterbox, NMS, YOLOv8 decode (pure logic).

Synthetic tensors only — clearly marked as fixtures, no model download needed
for these. The real-weights smoke test runs only when the ONNX file exists.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from roadguard.config import settings
from roadguard.detection.detector import decode_yolov8, letterbox, nms


def test_letterbox_shape_and_ratio():
    img = np.full((360, 640, 3), 200, dtype=np.uint8)
    canvas, ratio, (pad_x, pad_y) = letterbox(img, 640)
    assert canvas.shape == (640, 640, 3)
    # aspect preserved: 640x360 → scaled to 640x360 (width already 640)
    assert ratio == pytest.approx(1.0, abs=1e-6)
    assert pad_y > 0  # vertical padding for the letterbox bars
    # padding rows keep the fill value
    assert canvas[0, 0, 0] == 114


def test_letterbox_portrait_keeps_content_centred():
    img = np.full((800, 400, 3), 50, dtype=np.uint8)
    canvas, ratio, (pad_x, pad_y) = letterbox(img, 640)
    assert canvas.shape == (640, 640, 3)
    assert ratio == pytest.approx(640 / 800, abs=1e-3)
    assert pad_x > 0


def test_nms_suppresses_overlaps_keeps_disjoint():
    boxes = np.array(
        [
            [10, 10, 50, 50],    # high score
            [12, 12, 52, 52],    # overlaps → suppressed
            [200, 200, 260, 260],  # disjoint → kept
        ],
        dtype=np.float32,
    )
    scores = np.array([0.9, 0.8, 0.7], dtype=np.float32)
    keep = nms(boxes, scores, iou_thr=0.5)
    assert keep == [0, 2]


def test_nms_empty_input():
    assert nms(np.zeros((0, 4), dtype=np.float32), np.zeros(0, dtype=np.float32), 0.5) == []


def test_decode_yolov8_synthetic_output():
    """Build a raw [1,84,8400] tensor with two known boxes and decode it."""
    out = np.zeros((1, 84, 8400), dtype=np.float32)
    # box 0: cx=100, cy=100, w=40, h=40, class 2 (car) conf 0.9
    out[0, 0, 0] = 100
    out[0, 1, 0] = 100
    out[0, 2, 0] = 40
    out[0, 3, 0] = 40
    out[0, 4 + 2, 0] = 0.9
    # box 1: below threshold on all classes
    out[0, 0, 1] = 300
    out[0, 1, 1] = 300
    out[0, 2, 1] = 20
    out[0, 3, 1] = 20
    out[0, 4 + 0, 1] = 0.1

    dets = decode_yolov8(out, conf_thr=0.25, iou_thr=0.45)
    assert dets.shape == (1, 6)
    x1, y1, x2, y2, conf, cls = dets[0]
    assert (x1, y1, x2, y2) == pytest.approx((80, 80, 120, 120))
    assert conf == pytest.approx(0.9, abs=1e-5)
    assert cls == 2


def test_decode_yolov8_supported_class_filter_preserves_model_argmax():
    """Unsupported classes are removed before NMS without promoting lower scores."""
    out = np.zeros((1, 84, 8400), dtype=np.float32)
    out[0, 0:4, 0] = [100, 100, 40, 40]
    out[0, 4 + 2, 0] = 0.80  # supported car class
    out[0, 4 + 79, 0] = 0.90  # unsupported class wins model-wide argmax

    unfiltered = decode_yolov8(out, conf_thr=0.25, iou_thr=0.45)
    filtered = decode_yolov8(
        out, conf_thr=0.25, iou_thr=0.45, supported_cls_ids={2, 5, 7}
    )
    assert unfiltered.shape == (1, 6)
    assert unfiltered[0, 5] == 79
    assert filtered.shape == (0, 6)


def test_decode_yolov8_supported_class_filter_keeps_supported_detection():
    out = np.zeros((1, 84, 8400), dtype=np.float32)
    out[0, 0:4, 0] = [100, 100, 40, 40]
    out[0, 4 + 2, 0] = 0.90

    all_classes = decode_yolov8(out, conf_thr=0.25, iou_thr=0.45)
    supported = decode_yolov8(
        out, conf_thr=0.25, iou_thr=0.45, supported_cls_ids={2, 5, 7}
    )
    np.testing.assert_array_equal(supported, all_classes)


def test_decode_yolov8_no_detections():
    out = np.zeros((1, 84, 8400), dtype=np.float32)
    dets = decode_yolov8(out, conf_thr=0.25, iou_thr=0.45)
    assert dets.shape == (0, 6)


@pytest.mark.skipif(
    not (settings.models_dir / settings.detector_weights).exists(),
    reason="ONNX weights not installed (scripts/fetch_models.sh)",
)
def test_real_model_smoke_detects_on_blank_frame():
    """Load the shipped weights and run one forward pass (no crash, valid shapes)."""
    from roadguard.detection.detector import get_detector

    det = get_detector()
    assert det.loaded
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    result = det.detect(frame, frame_idx=0, t=0.0)
    assert isinstance(result, list)  # blank frame → typically empty, never raises
    for d in result:
        assert 0.0 <= d.conf <= 1.0
        assert d.x2 >= d.x1 and d.y2 >= d.y1
