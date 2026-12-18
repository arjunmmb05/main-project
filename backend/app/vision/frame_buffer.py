import collections
import threading
import time
from typing import Optional, List, Tuple
import numpy as np

class CircularFrameBuffer:
    """
    Fixed-size thread-safe circular RAM buffer for video frames.
    Frames are stored strictly in volatile memory.
    Oldest frames are overwritten when full.
    Allows retrieving recent frames for inference and extracting clips for alerts.
    """
    def __init__(self, max_size: int = 150):
        self.max_size = max_size
        self._buffer = collections.deque(maxlen=max_size)
        self._lock = threading.Lock()
        self._latest_timestamp: float = 0.0
        self._total_frames_pushed: int = 0

    def push(self, frame: np.ndarray, timestamp: Optional[float] = None) -> None:
        if timestamp is None:
            timestamp = time.time()
        with self._lock:
            self._buffer.append((timestamp, frame))
            self._latest_timestamp = timestamp
            self._total_frames_pushed += 1

    def get_latest(self, copy: bool = False) -> Optional[Tuple[float, np.ndarray]]:
        with self._lock:
            if not self._buffer:
                return None
            ts, frame = self._buffer[-1]
            return (ts, frame.copy() if copy else frame)

    def get_window(self, count: int) -> List[Tuple[float, np.ndarray]]:
        """Retrieve the latest `count` frames from memory."""
        with self._lock:
            if not self._buffer:
                return []
            items = list(self._buffer)[-count:]
            return [(ts, f.copy()) for ts, f in items]

    def get_frames_around(self, event_timestamp: float, before_sec: float = 2.0, after_sec: float = 2.0) -> List[np.ndarray]:
        """Extract frames within [event_timestamp - before_sec, event_timestamp + after_sec]."""
        with self._lock:
            start_ts = event_timestamp - before_sec
            end_ts = event_timestamp + after_sec
            extracted = [
                f.copy() for ts, f in self._buffer
                if start_ts <= ts <= end_ts
            ]
            if not extracted and self._buffer:
                # Fallback to the last available 30 frames
                extracted = [f.copy() for _, f in list(self._buffer)[-30:]]
            return extracted

    def size(self) -> int:
        with self._lock:
            return len(self._buffer)

    def stats(self) -> dict:
        with self._lock:
            return {
                "current_size": len(self._buffer),
                "max_size": self.max_size,
                "utilization_percent": round((len(self._buffer) / self.max_size) * 100, 1),
                "total_pushed": self._total_frames_pushed,
                "latest_timestamp": self._latest_timestamp
            }

    def clear(self) -> None:
        with self._lock:
            self._buffer.clear()
