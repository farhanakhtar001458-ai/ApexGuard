#!/usr/bin/env bash
# RoadGuard AI — model weight acquisition (see research/references.md for provenance)
#
# Primary source (requires unrestricted network): Ultralytics official assets.
# Fallback (github.com + codeload only): public mirror of the YOLOv8n COCO ONNX export.
#
# Weights are AGPL-3.0 (Ultralytics) — see research/risks_and_limitations.md §5.
set -euo pipefail

MODELS_DIR="$(cd "$(dirname "$0")/.." && pwd)/models"
mkdir -p "$MODELS_DIR"
cd "$MODELS_DIR"

TARGET="yolov8n.onnx"

if [ -f "$TARGET" ]; then
  echo "[fetch_models] $TARGET already present ($(stat -c%s "$TARGET") bytes) — skipping"
  exit 0
fi

echo "[fetch_models] trying official Ultralytics release (primary)…"
if curl -fsSL --max-time 120 -o yolov8n.pt \
    "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt"; then
  echo "[fetch_models] .pt downloaded — export to ONNX with ultralytics (pip install ultralytics):"
  echo "    python -c \"from ultralytics import YOLO; YOLO('yolov8n.pt').export(format='onnx', imgsz=640)\""
  if command -v python3 >/dev/null && python3 -c "import ultralytics" 2>/dev/null; then
    python3 -c "from ultralytics import YOLO; YOLO('yolov8n.pt').export(format='onnx', imgsz=640)" \
      && mv yolov8n.onnx yolov8n.onnx.tmp 2>/dev/null || true
    # export writes to same dir
    if [ -f yolov8n.onnx ]; then
      echo "[fetch_models] ONNX export complete: $MODELS_DIR/$TARGET"
      exit 0
    fi
  fi
fi

echo "[fetch_models] primary unavailable — using codeload fallback mirror…"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
curl -fsSL --max-time 300 -o "$TMP/src.tar.gz" \
  "https://codeload.github.com/BotHunting/webcam/tar.gz/refs/heads/main"
tar -xzf "$TMP/src.tar.gz" -C "$TMP"
cp "$TMP/webcam-main/yolov8.onnx" "$TARGET"
# COCO class names (80) — also regenerate from this repo's canonical copy if present
if [ ! -f coco_classes.json ]; then
  cp "$TMP/webcam-main/classes.json" coco_classes.json
fi
echo "[fetch_models] installed $MODELS_DIR/$TARGET ($(stat -c%s "$TARGET") bytes)"
echo "[fetch_models] verify: python -c \"import onnxruntime as o; print(o.InferenceSession('$MODELS_DIR/$TARGET').get_inputs()[0].shape)\""
