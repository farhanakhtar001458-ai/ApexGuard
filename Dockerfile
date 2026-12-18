# syntax=docker/dockerfile:1
# RoadGuard AI — single-service image (backend + built frontend).
# Build context = repo root:  docker build -t roadguard .
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ROADGUARD_HOST=0.0.0.0 \
    ROADGUARD_PORT=8000

WORKDIR /app

# System deps: OpenCV needs libgl + libglib; ffmpeg is deliberately NOT required
# (video I/O goes through OpenCV — see TESTING.md / DEVELOPMENT_LOG.md).
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0 curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

# ---- frontend build stage ------------------------------------------------
FROM node:22-slim AS frontend
WORKDIR /fe
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- runtime -------------------------------------------------------------
FROM base AS runtime
COPY roadguard/ ./roadguard/
COPY scripts/ ./scripts/
COPY models/coco_classes.json ./models/coco_classes.json
COPY research/ ./research/
COPY project_memory/ ./project_memory/
COPY README.md AGENTS.md ARCHITECTURE.md API_DOCUMENTATION.md DATABASE_SCHEMA.md \
     FEATURES.md WORKFLOW.md DEVELOPMENT_LOG.md CHANGELOG.md CONTRIBUTING.md \
     TESTING.md ROADMAP.md .env.example ./
COPY --from=frontend /fe/dist ./frontend/dist

# Fetch the pinned baseline ONNX model at image build time so free Render
# instances do not depend on ephemeral runtime downloads.
RUN bash scripts/fetch_models.sh \
    && python -c "import onnxruntime as ort; ort.InferenceSession('/app/models/yolov8n.onnx', providers=['CPUExecutionProvider'])" \
    && mkdir -p /app/data /app/data/evidence /app/data/uploads

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1

# serves API + built SPA (app mounts frontend/dist when present)
CMD ["python", "-m", "uvicorn", "roadguard.server.app:app", \
     "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
