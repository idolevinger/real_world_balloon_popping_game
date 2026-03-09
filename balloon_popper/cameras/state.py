import threading
from collections import deque
import numpy as np
import cv2

from ..config import CAM_B_HISTORY_SEC

class CamBState:
    """Timestamped ring buffer of Camera-B points (camera pixel coords)."""
    def __init__(self):
        self._lock = threading.Lock()
        self._buffer: deque = deque()
        self._H = None
        self._pw = 0
        self._ph = 0

    def update(self, x, y, H, pw, ph, t_frame: float):
        with self._lock:
            self._H = H
            self._pw = pw
            self._ph = ph
            self._buffer.append((t_frame, x, y))
            cutoff = t_frame - CAM_B_HISTORY_SEC
            while self._buffer and self._buffer[0][0] < cutoff:
                self._buffer.popleft()

    def get_proj_at(self, t_hit: float):
        with self._lock:
            if self._H is None or len(self._buffer) < 2:
                return None
            buf = list(self._buffer)
            H, pw, ph = self._H, self._pw, self._ph

        before = None
        after = None
        for entry in buf:
            if entry[0] <= t_hit:
                before = entry
            elif after is None:
                after = entry
                break

        if before is None and after is None:
            return None

        if before is None:
            t0, x0, y0 = buf[0]
            interp_err = abs(t_hit - t0) * 1000
            x_interp, y_interp = x0, y0
        elif after is None:
            t0, x0, y0 = buf[-1]
            interp_err = abs(t_hit - t0) * 1000
            x_interp, y_interp = x0, y0
        else:
            t0, x0, y0 = before
            t1, x1, y1 = after
            alpha = (t_hit - t0) / (t1 - t0)
            x_interp = x0 + alpha * (x1 - x0)
            y_interp = y0 + alpha * (y1 - y0)
            interp_err = 0.0

        pt = np.array([[[x_interp, y_interp]]], dtype=np.float32)
        out = cv2.perspectiveTransform(pt, H)[0, 0]
        px = float(np.clip(out[0], 0, pw - 1))
        py = float(np.clip(out[1], 0, ph - 1))
        return px, py, interp_err

    def buffer_size(self):
        with self._lock:
            return len(self._buffer)
