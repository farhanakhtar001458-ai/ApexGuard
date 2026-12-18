"""Live streaming: WebSocket (frames + overlay + events) and MJPEG fallback."""

from __future__ import annotations

import asyncio
import json
import time

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from roadguard.server.live import hub

router = APIRouter()


@router.websocket("/ws/jobs/{job_id}")
async def ws_job(ws: WebSocket, job_id: str) -> None:
    """Annotated frames (base64 JPEG), progress stats and new events for one job."""
    await ws.accept()
    await hub.subscribe(job_id, ws)
    try:
        while True:
            # keep the connection alive; ignore inbound pings/messages
            msg = await asyncio.wait_for(ws.receive_text(), timeout=60)
            if msg == "ping":
                await ws.send_text(json.dumps({"type": "pong", "ts": time.time()}))
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    finally:
        await hub.unsubscribe(job_id, ws)


@router.websocket("/ws/system")
async def ws_system(ws: WebSocket) -> None:
    """Multiplexed system feed: progress+events of ALL running jobs."""
    await ws.accept()
    channels: set[str] = set()
    try:
        while True:
            try:
                msg = await asyncio.wait_for(ws.receive_text(), timeout=5)
                if msg == "subscribe":
                    for j in _running():
                        channels.add(j)
                        await hub.subscribe(j, ws)
                elif msg == "ping":
                    await ws.send_text(json.dumps({"type": "pong", "ts": time.time()}))
            except asyncio.TimeoutError:
                # refresh subscriptions periodically
                for j in _running():
                    if j not in channels:
                        channels.add(j)
                        await hub.subscribe(j, ws)
    except WebSocketDisconnect:
        pass
    finally:
        for c in channels:
            await hub.unsubscribe(c, ws)


def _running() -> list[str]:
    from roadguard.server.jobs import job_manager

    return job_manager.list_running()


@router.get("/mjpeg/{job_id}")
async def mjpeg(job_id: str):
    """MJPEG multipart stream — simple <img src> playback fallback."""
    from roadguard.server.jobs import job_manager

    if job_id not in job_manager.list_running() and hub.latest_jpeg_b64(job_id) is None:
        raise HTTPException(404, "no active stream for this job")

    import base64

    async def gen():
        while True:
            b64 = hub.latest_jpeg_b64(job_id)
            if b64:
                jpeg = base64.b64decode(b64)
                yield (
                    b"--frame\r\nContent-Type: image/jpeg\r\n"
                    b"Content-Length: " + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n"
                )
            else:
                yield b"--frame\r\nContent-Type: text/plain\r\n\r\nwaiting\r\n"
            await asyncio.sleep(1.0 / 6.0)

    from fastapi.responses import StreamingResponse

    return StreamingResponse(
        gen(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
