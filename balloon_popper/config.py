"""
Central configuration for the Balloon Popper dual-camera project.
Edit values here instead of digging through multiple files.
"""

import os

# Keep the pygame window from minimizing on focus loss (Windows)
os.environ["SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS"] = "0"

# ── Display ──────────────────────────────────────────────────
PROJECTOR_DISPLAY_INDEX = 1
FPS      = 60
BG_COLOR = (30, 30, 30)

# ── Balloon game ─────────────────────────────────────────────
BALLOON_RADIUS     = 140
BALLOON_STRING_LEN = 220
BALLOON_OUTLINE    = 3

SPEED_MIN, SPEED_MAX       = 90, 160
SPAWN_MIN_MS, SPAWN_MAX_MS = 450, 1200
MAX_BALLOONS     = 5

POP_PARTICLES    = 18
POP_LIFETIME     = 0.35

HIT_RADIUS_PX    = 70
POP_COOLDOWN_SEC = 0.55
HIT_DRAW_SEC     = 0.35

# ── Game rules / leaderboard ───────────────────────────────
GAME_DURATION_SEC  = 60.0
BAD_BALLOON_PROB   = 0.05   # ~5% of balloons are "bad" (red, -1)
JOKER_BALLOON_PROB = 0.05   # ~5% of balloons are "joker" (+3)

DEBUG_DRAW_HIT_MARKER = False  # set True only for debugging
LEADERBOARD_FILE   = "leaderboard.json"
LEADERBOARD_SIZE   = 10

# Confetti when breaking a record
CONFETTI_PARTICLES = 320
CONFETTI_LIFETIME  = 4.8
CONFETTI_SHOW_SEC  = 6.5   # total time to keep spawning bursts on a new record

# ── Camera A  (side view / distance) ─────────────────────────
CAM_A_INDEX = 3
CAM_A_NAME  = "Cam-A (side / distance)"

CAM_A_DEPTH_AXIS = "x"   # "x" or "y"
CAM_A_WALL_COORD = 1100  # tune for your setup

PREDICT_HISTORY    = 8
PREDICT_LEAD_SEC   = 0.0
MAX_PREDICT_SEC    = 0.45
MIN_APPROACH_SPEED = 20.0

# ── Camera B  (front / wall-facing) ──────────────────────────
CAM_B_INDEX = 0
CAM_B_NAME  = "Cam-B (wall-facing / position)"
CAM_B_HISTORY_SEC = 0.5

# ── Shared camera settings ───────────────────────────────────
CAM_WIDTH   = 1280
CAM_HEIGHT  = 720
CAM_FPS     = 60

# Windows: cv2.CAP_DSHOW, Linux: cv2.CAP_V4L2
CAP_BACKEND = 700  # cv2.CAP_DSHOW, kept numeric to avoid importing cv2 here

AUTO_EXPOSURE = 0.25
EXPOSURE_A    = -8
EXPOSURE_B    = -8
GAIN          = 0
AUTO_WB       = 0
WB_TEMP       = 4500
OPEN_CAM_SETTINGS_WINDOW = False

# ── Ball colour (HSV) for Camera A detector ──────────────────
MIN_DET_AREA   = 350
BALL_HSV_LOWER = (18,  90, 120)
BALL_HSV_UPPER = (45, 255, 255)

# ── Hit event rate-limit ─────────────────────────────────────
HIT_EVENT_COOLDOWN_SEC = 0.30

# Delay compensation (seconds) — tune this for your setup
FIXED_TIME_OFFSET_SEC = 0.31   # try ~0.08–0.15 first on low-latency setups

SHOW_DEBUG_WINDOWS = True
MASK_WIN_W = 420
MASK_WIN_H = 240

# ============================================================
# Camera B tracker settings (ported from newann3)
# ============================================================
USE_ROI_CROP_B = False  # working without ROI

# Stability gate for Cam-B updates into ring buffer
STABLE_FRAMES_REQUIRED_B = 1
MIN_DET_SCORE_B = 350.0

# Cam-B BallTracker HSV range (tune if needed)
B_BALL_HSV_LOWER = (20, 140, 140)
B_BALL_HSV_UPPER = (40, 255, 255)
