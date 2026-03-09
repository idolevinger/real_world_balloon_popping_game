import math
from dataclasses import dataclass
from collections import deque
import time

import numpy as np
import cv2

from ..config import (
    CAM_FPS,
    MIN_DET_AREA, BALL_HSV_LOWER, BALL_HSV_UPPER,
    B_BALL_HSV_LOWER, B_BALL_HSV_UPPER,
    MIN_DET_SCORE_B,
)

class BallDetector:
    """Camera A simple HSV blob detector."""
    def __init__(self):
        self.lower = np.array(BALL_HSV_LOWER, dtype=np.uint8)
        self.upper = np.array(BALL_HSV_UPPER, dtype=np.uint8)
        self.k_open = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        self.k_cls  = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))

    def detect(self, frame_bgr):
        hsv  = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, self.lower, self.upper)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN,  self.k_open, iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self.k_cls,  iterations=2)
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            return False, 0.0, 0.0, 0.0, mask
        c = max(cnts, key=cv2.contourArea)
        if cv2.contourArea(c) < MIN_DET_AREA:
            return False, 0.0, 0.0, 0.0, mask
        (cx, cy), r = cv2.minEnclosingCircle(c)
        return True, float(cx), float(cy), float(r), mask


class KalmanTracker2D:
    """Simple constant-velocity Kalman tracker used by Camera A."""
    def __init__(self):
        self.kf = cv2.KalmanFilter(4, 2)
        self.kf.measurementMatrix = np.array([[1, 0, 0, 0],
                                              [0, 1, 0, 0]], dtype=np.float32)
        self.kf.transitionMatrix = np.eye(4, dtype=np.float32)
        self.kf.processNoiseCov = np.eye(4, dtype=np.float32) * 5e-2
        self.kf.measurementNoiseCov = np.eye(2, dtype=np.float32) * 4.0
        self.kf.errorCovPost = np.eye(4, dtype=np.float32) * 10.0

        self.initialized = False
        self.last_t = None
        self.misses = 0
        self.max_misses = 18
        self.history = deque(maxlen=20)

    def _set_dt(self, dt):
        self.kf.transitionMatrix = np.array(
            [[1, 0, dt, 0],
             [0, 1, 0, dt],
             [0, 0, 1, 0],
             [0, 0, 0, 1]], dtype=np.float32)

    def step(self, meas_xy):
        t = time.time()
        dt = (1.0 / max(1, CAM_FPS)) if self.last_t is None else max(1e-3, t - self.last_t)
        self.last_t = t
        self._set_dt(dt)

        pred = self.kf.predict()
        x, y, vx, vy = (float(pred[i, 0]) for i in range(4))

        if meas_xy is not None:
            mx, my = meas_xy
            z = np.array([[np.float32(mx)], [np.float32(my)]], dtype=np.float32)
            if not self.initialized:
                self.kf.statePost = np.array([[mx], [my], [0.0], [0.0]], dtype=np.float32)
                self.initialized = True
                self.misses = 0
                x, y, vx, vy = float(mx), float(my), 0.0, 0.0
            else:
                corr = self.kf.correct(z)
                x, y, vx, vy = (float(corr[i, 0]) for i in range(4))
                self.misses = 0
        else:
            if self.initialized:
                self.misses += 1
                if self.misses > self.max_misses:
                    self.initialized = False
                    self.history.clear()

        if self.initialized:
            self.history.append((x, y))

        return x, y, vx, vy


@dataclass
class BallDetectionB:
    found: bool
    center: tuple | None
    radius: float | None
    mask: np.ndarray
    score: float
    raw_center: tuple | None = None
    is_predicted: bool = False


class BallTrackerB:
    """Camera B robust tracker: circularity+area scoring + Kalman coasting."""
    def __init__(self):
        self.lower = np.array(B_BALL_HSV_LOWER, dtype=np.uint8)
        self.upper = np.array(B_BALL_HSV_UPPER, dtype=np.uint8)

        self.min_area = 260
        self.max_area = 60000
        self.min_radius = 5
        self.max_radius = 95
        self.min_circularity = 0.68

        self.has_track = False
        self.cx = self.cy = self.r = 0.0
        self.alpha = 0.9
        self.max_jump_px = 400

        self.kf = cv2.KalmanFilter(4, 2)
        dt = 1.0 / max(1, CAM_FPS)
        self.kf.transitionMatrix = np.array([
            [1, 0, dt, 0],
            [0, 1, 0, dt],
            [0, 0, 1,  0],
            [0, 0, 0,  1],
        ], np.float32)
        self.kf.measurementMatrix = np.array([
            [1, 0, 0, 0],
            [0, 1, 0, 0],
        ], np.float32)

        self.kf.processNoiseCov     = np.eye(4, dtype=np.float32) * 8e-2
        self.kf.measurementNoiseCov = np.eye(2, dtype=np.float32) * 1e-1
        self.kf.errorCovPost        = np.eye(4, dtype=np.float32)

        self.kf_inited = False
        self.missing_frames = 0
        self.max_missing = 4

    def reset_track(self):
        self.has_track = False
        self.kf_inited = False
        self.missing_frames = 0

    def update(self, frame_bgr: np.ndarray) -> BallDetectionB:
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, self.lower, self.upper)

        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN,  k, iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k, iterations=2)
        k2 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.dilate(mask, k2, iterations=1)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        best = None
        for c in contours:
            area = cv2.contourArea(c)
            if not (self.min_area <= area <= self.max_area):
                continue
            per = cv2.arcLength(c, True)
            if per < 1e-6:
                continue
            circ = 4.0 * math.pi * area / (per * per)
            if circ < self.min_circularity:
                continue

            m = cv2.moments(c)
            if abs(m.get("m00", 0.0)) < 1e-6:
                continue
            x = m["m10"] / m["m00"]
            y = m["m01"] / m["m00"]

            (_, _), r = cv2.minEnclosingCircle(c)
            if not (self.min_radius <= r <= self.max_radius):
                continue

            if self.has_track and math.hypot(x - self.cx, y - self.cy) > self.max_jump_px:
                continue

            score = float(circ * area)
            if best is None or score > best[0]:
                best = (score, (float(x), float(y)), float(r))

        # Predict every frame
        if self.kf_inited:
            pred = self.kf.predict()
            px_kf = float(pred[0, 0])
            py_kf = float(pred[1, 0])
        else:
            px_kf = py_kf = 0.0

        if best is None:
            if self.kf_inited and self.missing_frames < self.max_missing:
                self.missing_frames += 1
                return BallDetectionB(
                    found=True,
                    center=(int(px_kf), int(py_kf)),
                    radius=float(self.r),
                    mask=mask,
                    score=MIN_DET_SCORE_B * 0.9,
                    raw_center=None,
                    is_predicted=True,
                )
            self.reset_track()
            return BallDetectionB(False, None, None, mask, 0.0)

        self.missing_frames = 0
        score, (x, y), r = best
        raw_center = (int(x), int(y))

        if not self.has_track:
            self.cx, self.cy, self.r = x, y, r
            self.has_track = True
        else:
            a = self.alpha
            self.cx = a * x + (1 - a) * self.cx
            self.cy = a * y + (1 - a) * self.cy
            self.r  = a * r + (1 - a) * self.r

        if not self.kf_inited:
            self.kf.statePost = np.array([[x], [y], [0.0], [0.0]], dtype=np.float32)
            self.kf_inited = True

        meas = np.array([[x], [y]], dtype=np.float32)
        self.kf.correct(meas)

        return BallDetectionB(
            True,
            raw_center,
            float(self.r),
            mask,
            float(score),
            raw_center=raw_center,
            is_predicted=False,
        )
