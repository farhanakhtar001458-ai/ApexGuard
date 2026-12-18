"""FastAPI application factory for RoadGuard AI."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from roadguard import APP_NAME, __version__
from roadguard.config import ensure_dirs, settings
from roadguard.db.database import init_db, purge_retention
from roadguard.logging_conf import get_logger, setup_logging

log = get_logger("server")
_START = time.time()

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    ensure_dirs()
    init_db()
    purged = purge_retention()
    log.info("startup complete (retention purged: %s)", purged)

    import asyncio as _asyncio

    from roadguard.server.jobs import job_manager

    job_manager.set_loop(_asyncio.get_running_loop())

    # warm the detector in the background so the first request isn't slow
    def _warm() -> None:
        try:
            from roadguard.detection.detector import get_detector

            get_detector()
            log.info("detector warmed")
        except Exception as exc:  # noqa: BLE001 — model may be absent; health reports it
            log.warning("detector warm-up failed: %s", exc)

    import threading

    threading.Thread(target=_warm, daemon=True, name="detector-warm").start()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=APP_NAME,
        version=__version__,
        description="Autonomous traffic conflict detection & near-miss risk prediction platform",
        lifespan=lifespan,
    )
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from roadguard.routers import (
        analysis,
        analytics,
        calibration,
        cameras,
        events,
        memory_api,
        settings_api,
        stream,
        system,
    )

    app.include_router(system.router, prefix="/api", tags=["system"])
    app.include_router(cameras.router, prefix="/api", tags=["cameras"])
    app.include_router(calibration.router, prefix="/api", tags=["calibration"])
    app.include_router(analysis.router, prefix="/api", tags=["analysis"])
    app.include_router(events.router, prefix="/api", tags=["events"])
    app.include_router(analytics.router, prefix="/api", tags=["analytics"])
    app.include_router(stream.router, prefix="/api", tags=["stream"])
    app.include_router(settings_api.router, prefix="/api", tags=["settings"])
    app.include_router(memory_api.router, prefix="/api", tags=["memory"])

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):  # noqa: ANN001
        log.exception("unhandled error on %s", request.url.path)
        return JSONResponse(status_code=500, content={"detail": f"internal error: {exc}"})

    # ---- static frontend (production build) ----
    if FRONTEND_DIST.exists():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa(full_path: str) -> FileResponse:  # noqa: ANN001
            if full_path.startswith("api/"):
                return JSONResponse(status_code=404, content={"detail": "not found"})
            candidate = FRONTEND_DIST / full_path
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(FRONTEND_DIST / "index.html")

    return app


app = create_app()
