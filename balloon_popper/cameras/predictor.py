import time, threading, queue
import numpy as np

from ..config import (
    PREDICT_HISTORY, PREDICT_LEAD_SEC, MAX_PREDICT_SEC, MIN_APPROACH_SPEED,
    CAM_A_WALL_COORD, CAM_A_DEPTH_AXIS,
    HIT_EVENT_COOLDOWN_SEC, FIXED_TIME_OFFSET_SEC,
)
from .state import CamBState

class CamAHitPredictor:
    """Uses Camera-A depth axis (x or y) to predict wall hit time, then queries CamBState."""
    def __init__(self, cam_b_state: CamBState, hit_queue: queue.Queue):
        self._cam_b = cam_b_state
        self._hit_q = hit_queue
        self._history = []
        self._pending = False
        self._last_fire = 0.0
        self._lock = threading.Lock()

    def feed(self, depth_coord: float):
        t = time.time()
        with self._lock:
            self._history.append((t, depth_coord))
            self._history = self._history[-PREDICT_HISTORY:]
            if len(self._history) < 3:
                return

            ts = np.array([h[0] for h in self._history], dtype=np.float64)
            ds = np.array([h[1] for h in self._history], dtype=np.float64)
            ts -= ts[-1]  # make times relative

            A = np.column_stack([ts, np.ones_like(ts)])
            v, b = np.linalg.lstsq(A, ds, rcond=None)[0]

            dist = CAM_A_WALL_COORD - b
            if (v * dist) <= 0 or abs(v) < MIN_APPROACH_SPEED:
                return

            t_to_hit = dist / v
            if t_to_hit <= 0 or t_to_hit > MAX_PREDICT_SEC:
                return
            if self._pending:
                return
            if (time.time() - self._last_fire) < HIT_EVENT_COOLDOWN_SEC:
                return

            self._pending = True

        t_hit = time.time() + max(0.0, t_to_hit - PREDICT_LEAD_SEC)
        delay = max(0.0, t_hit - time.time())
        timer = threading.Timer(delay, self._fire, args=(t_hit, abs(v)))
        timer.daemon = True
        timer.start()

    def _fire(self, t_hit: float, velocity: float):
        with self._lock:
            self._pending = False
            self._last_fire = time.time()

        # Dynamic delay tweak (very small). Keep it tiny; most compensation should be FIXED_TIME_OFFSET_SEC.
        v_multiplier = 0.000005
        dynamic_offset = FIXED_TIME_OFFSET_SEC + (velocity * v_multiplier)
        t_query = t_hit - dynamic_offset

        result = self._cam_b.get_proj_at(t_query)
        if result is None:
            print(f"[Cam-A] Hit but Camera B buffer empty at {t_query}")
            return

        px, py, err_ms = result
        print(f"[Cam-A] HIT proj=({px:.0f},{py:.0f}) err={err_ms:.1f}ms buf={self._cam_b.buffer_size()}")

        try:
            self._hit_q.put_nowait((int(px), int(py)))
        except queue.Full:
            pass

    def reset(self):
        with self._lock:
            self._history.clear()
            self._pending = False
