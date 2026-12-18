"""Live broadcast hub: WebSocket fan-out for annotated frames, progress and events.

Channels are job ids. Late subscribers immediately receive the latest frame snapshot
so the UI never shows an empty video pane while waiting for the next keyframe.
"""

from __future__ import annotations

import asyncio
import base64
import json
import time
from collections import defaultdict, deque
from typing import Any, Optional

from fastapi import WebSocket


class LiveHub:
    def __init__(self) -> None:
        self._subs: dict[str, set[WebSocket]] = defaultdict(set)
        self._latest: dict[str, dict[str, Any]] = {}
        self._event_log: dict[str, deque[dict[str, Any]]] = defaultdict(lambda: deque(maxlen=200))
        self._stats: dict[str, dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    # ------------------------------------------------------------- subscriptions
    async def subscribe(self, channel: str, ws: WebSocket) -> None:
        async with self._lock:
            self._subs[channel].add(ws)
        # catch-up snapshot
        snap = self._latest.get(channel)
        if snap:
            await ws.send_text(json.dumps(snap))
        for ev in list(self._event_log.get(channel, []))[-20:]:
            await ws.send_text(json.dumps(ev))

    async def unsubscribe(self, channel: str, ws: WebSocket) -> None:
        async with self._lock:
            self._subs[channel].discard(ws)

    # ------------------------------------------------------------- publishing
    async def publish_frame(self, channel: str, jpeg: bytes, payload: dict[str, Any]) -> None:
        msg = {
            "type": "frame",
            "channel": channel,
            "ts": time.time(),
            "jpeg_b64": base64.b64encode(jpeg).decode("ascii"),
            "overlay": payload,
        }
        self._latest[channel] = msg
        await self._fanout(channel, msg)

    async def publish_event(self, channel: str, event: dict[str, Any]) -> None:
        msg = {"type": "event", "channel": channel, "ts": time.time(), "event": event}
        self._event_log[channel].append(msg)
        await self._fanout(channel, msg)

    async def publish_progress(self, channel: str, stats: dict[str, Any]) -> None:
        self._stats[channel] = stats
        await self._fanout(channel, {"type": "progress", "channel": channel,
                                     "ts": time.time(), "stats": stats})

    async def _fanout(self, channel: str, msg: dict[str, Any]) -> None:
        subs = list(self._subs.get(channel, ()))
        if not subs:
            return
        text = json.dumps(msg)
        dead: list[WebSocket] = []
        for ws in subs:
            try:
                await ws.send_text(text)
            except Exception:  # noqa: BLE001 — dead socket, drop it
                dead.append(ws)
        for ws in dead:
            self._subs[channel].discard(ws)

    # ------------------------------------------------------------- read-side
    def latest_jpeg_b64(self, channel: str) -> Optional[str]:
        m = self._latest.get(channel)
        return m.get("jpeg_b64") if m else None

    def stats(self, channel: str) -> Optional[dict[str, Any]]:
        return self._stats.get(channel)

    def channels(self) -> list[str]:
        return sorted(self._subs.keys())

    def subscriber_count(self, channel: str) -> int:
        return len(self._subs.get(channel, ()))

    def forget(self, channel: str) -> None:
        self._latest.pop(channel, None)
        self._stats.pop(channel, None)
        self._event_log.pop(channel, None)


hub = LiveHub()
