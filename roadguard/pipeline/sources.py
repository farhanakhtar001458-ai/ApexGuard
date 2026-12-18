"""Video sources: local files, RTSP streams (with reconnection), webcams.

Frame timestamps come from the stream itself (frame_idx / fps) — never wall-clock
(research/literature_review.md §5.2).
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

from roadguard.logging_conf import get_logger

log = get_logger("sources")


@dataclass
class Frame:
    idx: int
    t: float            # seconds from stream start (idx / fps)
    image: np.ndarray   # BGR


class SourceError(Exception):
    pass


class VideoSource:
    """Base: sequential frame reader with metadata."""

    kind = "base"

    def __init__(self) -> None:
        self._cap: Optional[cv2.VideoCapture] = None
        self.fps: float = 25.0
        self.width: int = 0
        self.height: int = 0
        self.frame_count: int = 0  # 0 = unknown (streams)

    def open(self) -> None:
        raise NotImplementedError

    def read(self) -> Optional[Frame]:
        """Next frame, or None at end-of-stream (retriable for live sources)."""
        raise NotImplementedError

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    @property
    def is_live(self) -> bool:
        return False

    def describe(self) -> str:
        return f"{self.kind} ({self.width}x{self.height} @ {self.fps:.1f}fps)"


class FileSource(VideoSource):
    kind = "file"

    def __init__(self, path: str) -> None:
        super().__init__()
        self.path = path

    def open(self) -> None:
        self._cap = cv2.VideoCapture(self.path)
        if not self._cap.isOpened():
            raise SourceError(f"cannot open video file: {self.path}")
        self._probe()

    def _probe(self) -> None:
        assert self._cap is not None
        fps = self._cap.get(cv2.CAP_PROP_FPS)
        self.fps = float(fps) if fps and fps > 0 else 25.0
        self.width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        self.height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        self.frame_count = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

    def read(self) -> Optional[Frame]:
        assert self._cap is not None
        ok, img = self._cap.read()
        if not ok or img is None:
            return None
        idx = int(self._cap.get(cv2.CAP_PROP_POS_FRAMES)) - 1
        return Frame(idx=max(0, idx), t=max(0.0, idx / self.fps), image=img)


class RtspSource(VideoSource):
    kind = "rtsp"

    def __init__(self, uri: str, reconnect_delay_s: float = 3.0, max_reconnects: int = 5) -> None:
        super().__init__()
        self.uri = uri
        self.reconnect_delay_s = reconnect_delay_s
        self.max_reconnects = max_reconnects
        self._reconnects = 0
        self._idx = 0
        self.status_detail = ""

    def open(self) -> None:
        # TCP transport avoids the common RTP-over-UDP packet-loss artefacts
        os_env_set = __import__("os").environ
        os_env_set.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")
        self._cap = cv2.VideoCapture(self.uri, cv2.CAP_FFMPEG)
        if not self._cap.isOpened():
            raise SourceError(f"cannot open RTSP stream: {self._mask(self.uri)}")
        self._probe()
        self.status_detail = "connected"

    @staticmethod
    def _mask(uri: str) -> str:
        # never log credentials
        if "@" in uri:
            return uri.split("//")[0] + "//***@" + uri.split("@", 1)[1]
        return uri

    def _probe(self) -> None:
        assert self._cap is not None
        fps = self._cap.get(cv2.CAP_PROP_FPS)
        self.fps = float(fps) if fps and 0 < fps < 120 else 25.0
        self.width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        self.height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        self.frame_count = 0

    @property
    def is_live(self) -> bool:
        return True

    def read(self) -> Optional[Frame]:
        assert self._cap is not None
        ok, img = self._cap.read()
        if not ok or img is None:
            if self._reconnects < self.max_reconnects:
                self._reconnects += 1
                self.status_detail = f"reconnecting ({self._reconnects}/{self.max_reconnects})"
                log.warning("RTSP read failed — %s", self.status_detail)
                time.sleep(self.reconnect_delay_s)
                self.release()
                try:
                    self.open()
                except SourceError as exc:
                    self.status_detail = str(exc)
                    return None
                return self.read()
            self.status_detail = "stream lost (max reconnects)"
            return None
        self._reconnects = 0
        self.status_detail = "live"
        idx = self._idx
        self._idx += 1
        return Frame(idx=idx, t=idx / self.fps, image=img)


class WebcamSource(VideoSource):
    kind = "webcam"

    def __init__(self, index: int = 0) -> None:
        super().__init__()
        self.index = index
        self._idx = 0

    def open(self) -> None:
        self._cap = cv2.VideoCapture(self.index)
        if not self._cap.isOpened():
            raise SourceError(f"cannot open webcam index {self.index}")
        fps = self._cap.get(cv2.CAP_PROP_FPS)
        self.fps = float(fps) if fps and fps > 0 else 30.0
        self.width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        self.height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        self.frame_count = 0

    @property
    def is_live(self) -> bool:
        return True

    def read(self) -> Optional[Frame]:
        assert self._cap is not None
        ok, img = self._cap.read()
        if not ok or img is None:
            return None
        idx = self._idx
        self._idx += 1
        return Frame(idx=idx, t=idx / self.fps, image=img)


def open_source(kind: str, uri: str) -> VideoSource:
    """Factory used by jobs and camera tests."""
    if kind == "file":
        src: VideoSource = FileSource(uri)
    elif kind == "rtsp":
        src = RtspSource(uri)
    elif kind == "webcam":
        src = WebcamSource(int(uri or 0))
    else:
        raise SourceError(f"unknown source type: {kind}")
    src.open()
    return src
