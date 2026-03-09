import time, threading, queue
import numpy as np
import cv2

from ..config import (
    CAM_A_INDEX, CAM_A_NAME,
    CAM_WIDTH, CAM_HEIGHT, CAM_FPS,
    AUTO_EXPOSURE, EXPOSURE_A, GAIN, AUTO_WB, WB_TEMP,
    CAM_A_DEPTH_AXIS, CAM_A_WALL_COORD,
    SHOW_DEBUG_WINDOWS, MASK_WIN_W, MASK_WIN_H,
    CAP_BACKEND,
)
from ..utils_cv import ensure_small_window, auto_detect_wall_corners, place_windows_after_calib
from .detectors import BallDetector, KalmanTracker2D
from .predictor import CamAHitPredictor
from .state import CamBState

class CameraAWorker(threading.Thread):
    def __init__(self, cam_b_state: CamBState,
                 hit_queue: queue.Queue,
                 stop_event: threading.Event,
                 calib_done: threading.Event,
                 proj_w: int, proj_h: int):
        super().__init__(daemon=True)
        self.cam_b_state = cam_b_state
        self.hit_queue   = hit_queue
        self.stop_event  = stop_event
        self.calib_done  = calib_done
        self.proj_w = proj_w
        self.proj_h = proj_h

        self._calib_pts: list = []
        self.H = None

        self._detector = BallDetector()
        self._tracker  = KalmanTracker2D()
        self._predictor: CamAHitPredictor | None = None

    def run(self):
        cap = cv2.VideoCapture(CAM_A_INDEX, CAP_BACKEND)

        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAM_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_HEIGHT)
        cap.set(cv2.CAP_PROP_FPS,          CAM_FPS)
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, AUTO_EXPOSURE)
        if AUTO_EXPOSURE <= 0.30:
            cap.set(cv2.CAP_PROP_EXPOSURE, EXPOSURE_A)
        cap.set(cv2.CAP_PROP_GAIN,    GAIN)
        cap.set(cv2.CAP_PROP_AUTO_WB, AUTO_WB)
        if AUTO_WB == 0:
            cap.set(cv2.CAP_PROP_WB_TEMPERATURE, WB_TEMP)

        ok, _ = cap.read()
        if not ok:
            print(f"ERROR: Cannot open {CAM_A_NAME}")
            cap.release()
            return

        win = f"Calibrate: {CAM_A_NAME}"
        cv2.namedWindow(win, cv2.WINDOW_NORMAL)
        cv2.setMouseCallback(win, self._on_mouse)
        print(f"\n[{CAM_A_NAME}] Click 4 wall corners TL→TR→BR→BL then press 'c' (or 'a' for auto-corners)")
        print(f"  Depth axis = {CAM_A_DEPTH_AXIS.upper()}, wall coord = {CAM_A_WALL_COORD}px (red line)")

        while not self.stop_event.is_set():
            ok, frame = cap.read()
            if not ok:
                continue

            vis = frame.copy()
            for i, (px, py) in enumerate(self._calib_pts):
                cv2.circle(vis, (px, py), 7, (0, 255, 255), -1)
                cv2.putText(vis, str(i + 1), (px + 8, py - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

            if CAM_A_DEPTH_AXIS == "x":
                cv2.line(vis, (CAM_A_WALL_COORD, 0), (CAM_A_WALL_COORD, CAM_HEIGHT), (0, 0, 255), 2)
                cv2.putText(vis, f"WALL x={CAM_A_WALL_COORD}", (CAM_A_WALL_COORD + 5, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            else:
                cv2.line(vis, (0, CAM_A_WALL_COORD), (CAM_WIDTH, CAM_A_WALL_COORD), (0, 0, 255), 2)
                cv2.putText(vis, f"WALL y={CAM_A_WALL_COORD}", (10, CAM_A_WALL_COORD - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

            cv2.putText(vis, f"{CAM_A_NAME} | {4 - len(self._calib_pts)} corners left",
                        (10, CAM_HEIGHT - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)

            cv2.imshow(win, vis)
            key = cv2.waitKey(1) & 0xFF
            if key == 27:
                self.stop_event.set()
                break
            if key == ord('a'):
                pts = auto_detect_wall_corners(frame)
                if pts is not None:
                    self._calib_pts = pts
                    print(f"[{CAM_A_NAME}] Auto corners: {self._calib_pts}")
                else:
                    print(f"[{CAM_A_NAME}] Auto corners FAILED (need bright white screen visible)")
            if key == ord('c') and len(self._calib_pts) == 4:
                self._build_H()
                self.calib_done.set()
                break

        cv2.destroyWindow(win)
        if self.stop_event.is_set() or self.H is None:
            cap.release()
            return

        self._predictor = CamAHitPredictor(self.cam_b_state, self.hit_queue)

        win_dbg = f"DEBUG {CAM_A_NAME}"
        if SHOW_DEBUG_WINDOWS:
            cv2.namedWindow(win_dbg, cv2.WINDOW_NORMAL)
        ensure_small_window(f"MASK {CAM_A_NAME}", MASK_WIN_W, MASK_WIN_H)
        place_windows_after_calib()

        while not self.stop_event.is_set():
            ok, frame = cap.read()
            if not ok:
                continue

            found, cx, cy, r, mask = self._detector.detect(frame)
            meas = (cx, cy) if found else None
            x_cam, y_cam, vx, vy = self._tracker.step(meas)

            if self._tracker.initialized:
                depth = x_cam if CAM_A_DEPTH_AXIS == "x" else y_cam
                self._predictor.feed(depth)

            if SHOW_DEBUG_WINDOWS:
                dbg = frame.copy()
                if CAM_A_DEPTH_AXIS == "x":
                    cv2.line(dbg, (CAM_A_WALL_COORD, 0), (CAM_A_WALL_COORD, CAM_HEIGHT), (0, 0, 255), 2)
                else:
                    cv2.line(dbg, (0, CAM_A_WALL_COORD), (CAM_WIDTH, CAM_A_WALL_COORD), (0, 0, 255), 2)

                if found:
                    cv2.circle(dbg, (int(cx), int(cy)), int(r), (0, 255, 0), 2)

                if self._tracker.initialized:
                    xe, ye = int(x_cam), int(y_cam)
                    cv2.circle(dbg, (xe, ye), 6, (0, 255, 255), -1)
                    tip = (int(xe + 0.4 * vx), int(ye + 0.4 * vy))
                    cv2.arrowedLine(dbg, (xe, ye), tip, (0, 255, 255), 3, tipLength=0.25)

                    depth_val = x_cam if CAM_A_DEPTH_AXIS == "x" else y_cam
                    dist = CAM_A_WALL_COORD - depth_val
                    cv2.putText(dbg, f"dist_to_wall = {dist:.1f} px",
                                (10, 110), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 0), 2)

                    if len(self._tracker.history) >= 2:
                        pts = [(int(x), int(y)) for x, y in self._tracker.history]
                        for i in range(1, len(pts)):
                            cv2.line(dbg, pts[i - 1], pts[i], (255, 255, 255), 2)

                cv2.putText(dbg, "[SIDE / distance] depth=" + CAM_A_DEPTH_AXIS.upper(),
                            (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 50), 2)

                cv2.imshow(win_dbg, dbg)
                cv2.imshow(f"MASK {CAM_A_NAME}", mask)

                if (cv2.waitKey(1) & 0xFF) == 27:
                    self.stop_event.set()
                    break

        cap.release()
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass

    def _on_mouse(self, event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(self._calib_pts) < 4:
            self._calib_pts.append((x, y))
            print(f"[{CAM_A_NAME}] Corner {len(self._calib_pts)}: ({x},{y})")

    def _build_H(self):
        cam_pts = np.array(self._calib_pts, dtype=np.float32)
        proj_pts = np.array([[0, 0], [self.proj_w - 1, 0],
                             [self.proj_w - 1, self.proj_h - 1], [0, self.proj_h - 1]],
                            dtype=np.float32)
        self.H, _ = cv2.findHomography(cam_pts, proj_pts)
        print(f"[{CAM_A_NAME}] Homography computed.")
