import time, threading
import numpy as np
import cv2

from ..config import (
    CAM_B_INDEX, CAM_B_NAME, CAM_A_NAME,
    CAM_WIDTH, CAM_HEIGHT, CAM_FPS,
    AUTO_EXPOSURE, EXPOSURE_B, GAIN, AUTO_WB, WB_TEMP,
    SHOW_DEBUG_WINDOWS, MASK_WIN_W, MASK_WIN_H,
    CAP_BACKEND,
    USE_ROI_CROP_B, MIN_DET_SCORE_B,
)
from ..utils_cv import ensure_small_window, auto_detect_wall_corners, place_windows_after_calib, draw_proj_axes_on_cam
from .detectors import BallTrackerB
from .state import CamBState

class CameraBWorker(threading.Thread):
    def __init__(self, cam_b_state: CamBState,
                 stop_event: threading.Event,
                 calib_done: threading.Event,
                 proj_w: int, proj_h: int):
        super().__init__(daemon=True)
        self.cam_b_state = cam_b_state
        self.stop_event  = stop_event
        self.calib_done  = calib_done
        self.proj_w = proj_w
        self.proj_h = proj_h

        self._calib_pts: list = []
        self.H = None

        self._tracker_b = BallTrackerB()
        self.roi_bbox = None
        self._stable_count = 0

    def run(self):
        cap = cv2.VideoCapture(CAM_B_INDEX, CAP_BACKEND)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAM_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_HEIGHT)
        cap.set(cv2.CAP_PROP_FPS,          CAM_FPS)
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, AUTO_EXPOSURE)
        if AUTO_EXPOSURE <= 0.30:
            cap.set(cv2.CAP_PROP_EXPOSURE, EXPOSURE_B)
        cap.set(cv2.CAP_PROP_GAIN,    GAIN)
        cap.set(cv2.CAP_PROP_AUTO_WB, AUTO_WB)
        if AUTO_WB == 0:
            cap.set(cv2.CAP_PROP_WB_TEMPERATURE, WB_TEMP)

        ok, frame = cap.read()
        if not ok:
            print(f"ERROR: Cannot open {CAM_B_NAME}")
            cap.release()
            return

        win = f"Calibrate: {CAM_B_NAME}"
        cv2.namedWindow(win, cv2.WINDOW_NORMAL)
        cv2.setMouseCallback(win, self._on_mouse)
        print(f"\n[{CAM_B_NAME}] Click 4 wall corners TL→TR→BR→BL then press 'c' (or 'a' for auto-corners)")

        while not self.stop_event.is_set():
            ok, frame = cap.read()
            if not ok:
                continue

            vis = frame.copy()
            for i, (px, py) in enumerate(self._calib_pts):
                cv2.circle(vis, (px, py), 7, (0, 255, 255), -1)
                cv2.putText(vis, str(i + 1), (px + 8, py - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

            cv2.putText(vis, f"{CAM_B_NAME} | {4 - len(self._calib_pts)} corners left",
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
                    print(f"[{CAM_B_NAME}] Auto corners: {self._calib_pts}")
                else:
                    print(f"[{CAM_B_NAME}] Auto corners FAILED (need bright white screen visible)")

            if key == ord('c') and len(self._calib_pts) == 4:
                self._build_H(frame_shape=frame.shape)
                self.calib_done.set()
                self._stable_count = 0
                self._tracker_b.reset_track()
                break

        cv2.destroyWindow(win)
        if self.stop_event.is_set() or self.H is None:
            cap.release()
            return

        win_dbg = f"DEBUG {CAM_B_NAME}"
        if SHOW_DEBUG_WINDOWS:
            cv2.namedWindow(win_dbg, cv2.WINDOW_NORMAL)
        ensure_small_window(f"MASK {CAM_B_NAME}", MASK_WIN_W, MASK_WIN_H)
        place_windows_after_calib()

        while not self.stop_event.is_set():
            ok, frame = cap.read()
            if not ok:
                continue

            t_frame = time.time()

            # ROI crop (optional)
            work, x_off, y_off = frame, 0, 0
            if self.roi_bbox is not None:
                x, y, w, h = self.roi_bbox
                work = frame[y:y + h, x:x + w]
                x_off, y_off = x, y

            det = self._tracker_b.update(work)

            if det.found and (not det.is_predicted) and det.score >= MIN_DET_SCORE_B:
                self._stable_count += 1
            else:
                self._stable_count = max(0, self._stable_count - 1)

            # Dense buffer: store every frame with a center (including predicted/coasting frames)
            if det.found and det.center:
                cx_full = det.center[0] + x_off
                cy_full = det.center[1] + y_off
                self.cam_b_state.update(cx_full, cy_full, self.H, self.proj_w, self.proj_h, t_frame)

            if SHOW_DEBUG_WINDOWS:
                dbg = work.copy()
                draw_proj_axes_on_cam(dbg, self.H, self.proj_w, self.proj_h)

                if det.found and det.center:
                    if det.raw_center:
                        cv2.circle(dbg, det.raw_center, 5, (0, 255, 0), -1)
                    col = (0, 140, 255) if det.is_predicted else (0, 0, 255)
                    cv2.circle(dbg, det.center, 6, col, -1)
                    if det.radius:
                        cv2.circle(dbg, det.center, int(det.radius), col, 2)
                    cv2.putText(dbg, f"{'PRED' if det.is_predicted else 'DET'} score={det.score:.0f} stable={self._stable_count}",
                                (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2)
                else:
                    cv2.putText(dbg, "NO BALL", (10, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

                cv2.imshow(win_dbg, dbg)
                cv2.imshow(f"MASK {CAM_B_NAME}", det.mask)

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
            print(f"[{CAM_B_NAME}] Corner {len(self._calib_pts)}: ({x},{y})")

    def _build_H(self, frame_shape):
        cam_pts = np.array(self._calib_pts, dtype=np.float32)
        proj_pts = np.array([[0, 0], [self.proj_w - 1, 0],
                             [self.proj_w - 1, self.proj_h - 1], [0, self.proj_h - 1]],
                            dtype=np.float32)
        self.H, _ = cv2.findHomography(cam_pts, proj_pts)
        print(f"[{CAM_B_NAME}] Homography computed.")

        if USE_ROI_CROP_B:
            xs, ys = cam_pts[:, 0], cam_pts[:, 1]
            x0 = max(0, int(xs.min()))
            y0 = max(0, int(ys.min()))
            x1 = min(frame_shape[1] - 1, int(xs.max()))
            y1 = min(frame_shape[0] - 1, int(ys.max()))
            self.roi_bbox = (x0, y0, max(1, x1 - x0), max(1, y1 - y0))
            print(f"[{CAM_B_NAME}] ROI: {self.roi_bbox}")
