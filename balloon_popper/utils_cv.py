import cv2
import numpy as np

from .config import SHOW_DEBUG_WINDOWS, CAM_A_NAME, CAM_B_NAME

def ensure_small_window(win_name: str, w: int, h: int):
    """Create a resizable window and force a smaller size."""
    try:
        cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(win_name, w, h)
    except Exception:
        pass


def auto_detect_wall_corners(frame_bgr: np.ndarray):
    """
    Auto-detect the projected calibration screen corners when the wall is showing a bright white rectangle.
    Returns 4 points in TL,TR,BR,BL order or None.
    """
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    v = hsv[:, :, 2]

    # Bright region mask (tune threshold if needed)
    _, bw = cv2.threshold(v, 210, 255, cv2.THRESH_BINARY)

    k = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
    bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, k, iterations=2)
    bw = cv2.morphologyEx(bw, cv2.MORPH_OPEN,  k, iterations=1)

    contours, _ = cv2.findContours(bw, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    c = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(c)
    if area < 0.05 * (frame_bgr.shape[0] * frame_bgr.shape[1]):
        return None

    peri = cv2.arcLength(c, True)
    approx = cv2.approxPolyDP(c, 0.02 * peri, True)

    if len(approx) != 4:
        hull = cv2.convexHull(c)
        peri = cv2.arcLength(hull, True)
        approx = cv2.approxPolyDP(hull, 0.02 * peri, True)
        if len(approx) != 4:
            return None

    pts = approx.reshape(-1, 2).astype("float32")

    s = pts.sum(axis=1)
    d = (pts[:, 0] - pts[:, 1])
    tl = pts[s.argmin()]
    br = pts[s.argmax()]
    tr = pts[d.argmax()]
    bl = pts[d.argmin()]

    ordered = [tl, tr, br, bl]
    return [(int(p[0]), int(p[1])) for p in ordered]


def place_windows_after_calib():
    """
    Arrange debug/mask windows side-by-side after calibration.
    Layout (2 columns x 2 rows):
      Row 1: Cam-A DEBUG | Cam-A MASK
      Row 2: Cam-B DEBUG | Cam-B MASK
    """
    if not SHOW_DEBUG_WINDOWS:
        return

    dbg_w, dbg_h = 700, 420
    msk_w, msk_h = 520, 320

    x_left = 40
    x_right = x_left + dbg_w + 20
    y_top = 40
    y_bottom = y_top + max(dbg_h, msk_h) + 40

    for (name, x, y, w, h) in [
        (f"DEBUG {CAM_A_NAME}", x_left,  y_top,    dbg_w, dbg_h),
        (f"MASK {CAM_A_NAME}",  x_right, y_top,    msk_w, msk_h),
        (f"DEBUG {CAM_B_NAME}", x_left,  y_bottom, dbg_w, dbg_h),
        (f"MASK {CAM_B_NAME}",  x_right, y_bottom, msk_w, msk_h),
    ]:
        try:
            cv2.resizeWindow(name, w, h)
            cv2.moveWindow(name, x, y)
        except Exception:
            pass


def draw_proj_axes_on_cam(img, H, pw, ph):
    if H is None:
        return
    try:
        Hinv = np.linalg.inv(H)
    except Exception:
        return

    def p2c(px, py):
        pt = np.array([[[float(px), float(py)]]], dtype=np.float32)
        c = cv2.perspectiveTransform(pt, Hinv)[0, 0]
        return int(c[0]), int(c[1])

    cx, cy = pw * 0.5, ph * 0.5
    cv2.line(img, p2c(0, cy),     p2c(pw - 1, cy), (0, 0, 255), 2)
    cv2.line(img, p2c(cx, 0),     p2c(cx, ph - 1), (0, 255, 0), 2)
    cv2.putText(img, "PROJ-X", (20, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
    cv2.putText(img, "PROJ-Y", (20, 68), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
