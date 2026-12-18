"""System health & metrics — REAL measurements only (psutil / OS)."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from datetime import datetime, timezone

import psutil
from fastapi import APIRouter

from roadguard import __version__
from roadguard.config import settings
from roadguard.db.database import db_ok, db_size_mb
from roadguard.detection.detector import try_get_detector
from roadguard.schemas import HealthOut, SystemMetrics
from roadguard.server.jobs import job_manager
from roadguard.server.live import hub

router = APIRouter()


@router.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    det, detail = try_get_detector()
    return HealthOut(
        status="ok" if (db_ok() and det is not None) else "degraded",
        version=__version__,
        uptime_s=round(time.time() - _START, 1),
        detector_loaded=det is not None,
        detector_detail="ok" if det is not None else detail,
        db_ok=db_ok(),
        time=datetime.now(timezone.utc),
    )


_START = time.time()


def _gpu_info() -> dict | None:
    """Query nvidia-smi if present; None when no GPU tooling exists (never fabricated)."""
    if not shutil.which("nvidia-smi"):
        return None
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,utilization.gpu,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            timeout=3,
            text=True,
        ).strip()
        if not out:
            return None
        name, util, used, total = [p.strip() for p in out.splitlines()[0].split(",")]
        return {
            "name": name,
            "util_percent": float(util),
            "mem_used_mb": float(used),
            "mem_total_mb": float(total),
        }
    except Exception:  # noqa: BLE001
        return None


@router.get("/system/metrics", response_model=SystemMetrics)
def system_metrics() -> SystemMetrics:
    vm = psutil.virtual_memory()
    disk = shutil.disk_usage(settings.data_dir if settings.data_dir.exists() else ".")
    proc = psutil.Process(os.getpid())
    with proc.oneshot():
        proc_cpu = proc.cpu_percent(interval=0.0)
        rss_mb = proc.memory_info().rss / (1024 * 1024)
    return SystemMetrics(
        cpu_percent=psutil.cpu_percent(interval=0.0),
        cpu_count=psutil.cpu_count() or 1,
        mem_percent=vm.percent,
        mem_used_gb=round(vm.used / 1e9, 2),
        mem_total_gb=round(vm.total / 1e9, 2),
        disk_used_gb=round(disk.used / 1e9, 2),
        disk_total_gb=round(disk.total / 1e9, 2),
        process_rss_mb=round(rss_mb, 1),
        process_cpu_percent=proc_cpu,
        gpu=_gpu_info(),
        db_size_mb=db_size_mb(),
        active_jobs=job_manager.active_count(),
        live_streams=len(hub.channels()),
    )


@router.get("/system/model")
def system_model() -> dict:
    det, detail = try_get_detector()
    info: dict = {
        "loaded": det is not None,
        "detail": detail,
        "file": settings.detector_weights,
        "classes_supported": list(settings.supported_classes),
        "classes_available_now": list(det.class_map.values()) if det else [],
        "input_size": getattr(det, "input_size", None) if det else None,
        "conf_threshold": settings.det_conf_threshold,
        "iou_threshold": settings.det_iou_threshold,
        "last_infer_ms": round(det.last_infer_ms, 1) if det and det.last_infer_ms else None,
        "note": (
            "auto_rickshaw/e_rickshaw require a fine-tuned model — "
            "see research/dataset_analysis.md §4"
        ),
    }
    return info
