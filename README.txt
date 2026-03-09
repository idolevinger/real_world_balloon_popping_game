# 🎈 Balloon Popper — Dual-Camera Interactive Game

A physical balloon-popping game that uses two webcams to track a real ball in 3D space and pop virtual balloons displayed on a projector.

---

## How It Works

- **Camera A** (side view) tracks the ball's depth — detecting when it approaches the wall.
- **Camera B** (front/wall-facing) tracks the ball's X/Y position on the projected surface.
- Together, the two cameras determine when and where the ball hits the screen, popping balloons in real time.
- Scores are saved to a local leaderboard at the end of each 60-second round.

---

## Requirements

- Python 3.11+
- Two USB webcams
- A projector (set as display index `1` by default)
- Dependencies:
  ```
  opencv-python
  pygame
  numpy
  ```

Install with:
```bash
pip install opencv-python pygame numpy
```

---

## Running the Game

```bash
python full_fixed_3_main.py
```

The game starts in a **calibration screen** — both cameras must be ready before play begins.

---

## Project Structure

```
end_of_last_day/
├── full_fixed_3_main.py          # Entry point — game loop
├── leaderboard.json              # Persistent high-score storage
├── README.md
└── balloon_popper/
    ├── config.py                 # ⚙️  All tunable settings (start here)
    ├── utils_cv.py               # Shared OpenCV utilities
    ├── leaderboard.py            # Load/save leaderboard logic
    ├── draw_helpers.py           # Drawing utilities
    ├── sound.py                  # Sound effects
    ├── cameras/
    │   ├── worker_a.py           # Camera A thread (side/depth)
    │   ├── worker_b.py           # Camera B thread (front/position)
    │   ├── detectors.py          # HSV ball detection
    │   ├── predictor.py          # Ball trajectory prediction
    │   └── state.py              # Shared camera state (thread-safe)
    └── game/
        ├── entities.py           # Balloon and PopEffect classes
        ├── effects.py            # Confetti and floating text
        ├── factory.py            # Balloon spawning logic
        └── ui.py                 # Calibration, start, game-over screens
```

---

## Configuration (`balloon_popper/config.py`)

All settings are centralized in `config.py`. Key parameters:

### Display
| Setting | Default | Description |
|---|---|---|
| `PROJECTOR_DISPLAY_INDEX` | `1` | Which display to use for the game window |
| `FPS` | `60` | Target frame rate |

### Cameras
| Setting | Default | Description |
|---|---|---|
| `CAM_A_INDEX` | `3` | Camera A device index |
| `CAM_B_INDEX` | `0` | Camera B device index |
| `CAM_WIDTH/HEIGHT` | `1280×720` | Capture resolution |
| `CAP_BACKEND` | `700` (DirectShow) | Use `cv2.CAP_V4L2` on Linux |
| `EXPOSURE_A/B` | `-8` | Manual exposure value |

### Ball Color (HSV Tuning)
| Setting | Camera | Default |
|---|---|---|
| `BALL_HSV_LOWER/UPPER` | A | `(18,90,120)` – `(45,255,255)` |
| `B_BALL_HSV_LOWER/UPPER` | B | `(20,140,140)` – `(40,255,255)` |

> These ranges target an orange/yellow ball. Adjust to match your ball color.

### Game Rules
| Setting | Default | Description |
|---|---|---|
| `GAME_DURATION_SEC` | `60.0` | Round length in seconds |
| `MAX_BALLOONS` | `5` | Max balloons on screen at once |
| `BAD_BALLOON_PROB` | `0.05` | Chance of a red "bad" balloon (−1 point) |
| `JOKER_BALLOON_PROB` | `0.05` | Chance of a joker balloon (+3 points) |
| `LEADERBOARD_SIZE` | `10` | Number of top scores to keep |

---

## Platform Notes

### Windows
The default capture backend is DirectShow (`CAP_BACKEND = 700`). No changes needed.

### Linux
Change the backend in `config.py`:
```python
CAP_BACKEND = cv2.CAP_V4L2  # or its numeric equivalent
```

---

## Calibration & Tuning Tips

1. **Camera placement**: Mount Camera A to the side so it has a clear view of the ball's approach distance. Camera B should face the wall/projection surface directly.
2. **HSV tuning**: Set `SHOW_DEBUG_WINDOWS = True` in `config.py` to see live mask previews. Adjust `BALL_HSV_LOWER/UPPER` until only your ball shows as white in the mask.
3. **Depth wall coordinate**: Tune `CAM_A_WALL_COORD` to match where the projected screen appears in Camera A's view.
4. **Latency compensation**: Adjust `FIXED_TIME_OFFSET_SEC` (default `0.31s`) if hits feel early or late. Start lower (~`0.08`–`0.15`) on fast machines.
5. **Hit radius**: `HIT_RADIUS_PX` (default `70`) controls how close the ball needs to be to a balloon to pop it.

---

## Leaderboard

Scores are saved automatically to `leaderboard.json` in the project root after each game. The top 10 scores are kept. A confetti animation plays when a new record is set.

---

## System Logic — How It All Works

### Overview

The system runs three concurrent threads: **Camera A worker**, **Camera B worker**, and the **main game loop** (pygame, on the main thread). They communicate through shared objects and a hit queue.

```
┌─────────────────────┐     depth feed      ┌──────────────────────┐
│   Camera A Worker   │ ─────────────────── │  CamAHitPredictor    │
│  (side/depth view)  │                     │  (trajectory model)  │
└─────────────────────┘                     └──────────┬───────────┘
                                                        │ hit event (px, py)
┌─────────────────────┐     update          ┌──────────▼───────────┐
│   Camera B Worker   │ ─────────────────── │    CamBState         │
│ (front/wall view)   │                     │  (timestamped ring   │
└─────────────────────┘                     │     buffer)          │
                                            └──────────────────────┘
                                                        │
                                               hit_queue.put(px, py)
                                                        │
                                            ┌──────────▼───────────┐
                                            │   Main Game Loop     │
                                            │   (pygame / balloons)│
                                            └──────────────────────┘
```

---

### 1. Startup & Calibration

Both camera workers launch as daemon threads on game start. Before tracking begins, each camera must be **calibrated** — the user marks the four corners of the projected screen in the camera's view. The worker then computes a **homography matrix (H)** using `cv2.findHomography`. This matrix maps any 2D pixel coordinate in the camera image to the corresponding coordinate on the projector screen.

Calibration can be done manually (click 4 corners, press `c`) or automatically (press `a`, which uses `auto_detect_wall_corners` to find a bright white projected surface). The game waits in `CALIBRATING` state until both cameras signal completion via their `calib_done` threading events.

---

### 2. Ball Detection

**Camera A — `BallDetector`**

Each frame is converted to HSV color space. A color range mask (`BALL_HSV_LOWER/UPPER`) isolates the ball. The mask is cleaned with morphological open+close operations to remove noise. The largest contour above `MIN_DET_AREA` is selected, and `cv2.minEnclosingCircle` extracts the center and radius.

**Camera B — `BallTrackerB`**

Camera B uses a more robust multi-step scoring approach:
1. HSV mask is computed (same concept, different color range: `B_BALL_HSV_LOWER/UPPER`).
2. All contours are scored by `circularity × area`. Only candidates with circularity above `0.68`, area within `[260, 60000]`, and radius within `[5, 95]` pixels are accepted.
3. The best-scored contour is selected.
4. The detected center is smoothed with exponential averaging (`alpha=0.9`).
5. If no ball is found for up to `max_missing=4` frames, the Kalman filter **coasts** (predicts position from last known velocity) and returns a predicted detection instead of losing the track.

---

### 3. Kalman Filtering

Both cameras use **2D constant-velocity Kalman filters** (`cv2.KalmanFilter(4, 2)`) with state `[x, y, vx, vy]` and measurement `[x, y]`.

- The filter is re-initialized each time the ball is first detected after being lost.
- The `dt` (timestep) is computed dynamically from wall-clock time between frames.
- If a detection is missing for more frames than `max_misses`, the tracker resets entirely.

This provides smooth, stable position and velocity estimates even when detection briefly fails (occlusion, motion blur, etc.).

---

### 4. Hit Prediction — `CamAHitPredictor`

Camera A provides the **depth axis** (how far the ball is from the wall). The predictor maintains a rolling history of the last `PREDICT_HISTORY=8` depth readings. On each new reading it fits a **linear regression** (via `numpy.linalg.lstsq`) to estimate instantaneous velocity along the depth axis.

If the ball is approaching the wall (`v * dist > 0`) with speed above `MIN_APPROACH_SPEED=20 px/s`, the time-to-hit is computed as:

```
t_to_hit = (CAM_A_WALL_COORD - current_depth) / velocity
```

If the predicted hit is within `MAX_PREDICT_SEC=0.45 s` in the future, a `threading.Timer` is scheduled to fire at the predicted hit time. A cooldown (`HIT_EVENT_COOLDOWN_SEC=0.30 s`) prevents duplicate events from a single throw.

---

### 5. Hit Position Lookup — `CamBState`

`CamBState` is a **thread-safe timestamped ring buffer** (deque). Camera B continuously writes `(timestamp, x, y)` entries into it and entries older than `CAM_B_HISTORY_SEC=0.5 s` are automatically dropped.

When the predictor fires, it calls `cam_b_state.get_proj_at(t_hit)`. This:
1. Finds the two buffer entries that bracket `t_hit`.
2. **Linearly interpolates** Camera B's x/y between those two entries to get the ball's position at the exact predicted hit time.
3. Applies the Camera B homography matrix: `cv2.perspectiveTransform(point, H)` to convert from camera pixel coordinates to projector screen coordinates.
4. Clamps the result within `[0, projector_width-1]` × `[0, projector_height-1]`.

The computed `(px, py)` projector coordinate is placed onto the `hit_queue`.

A small **dynamic timing offset** is applied: `FIXED_TIME_OFFSET_SEC + velocity × 0.000005`. This compensates for camera-to-display pipeline latency, with `FIXED_TIME_OFFSET_SEC=0.31 s` as the primary knob.

---

### 6. Main Game Loop (pygame)

The main thread runs a standard pygame loop at 60 FPS:

1. **Hit queue drain** — Every frame, all pending `(px, py)` hit events are read from `hit_queue`. Each is checked against every active balloon using `Balloon.hit_test()` (elliptical distance test with `HIT_RADIUS_PX=70`). Matched balloons are popped, score is updated, and a `PopEffect` (particle burst) + `FloatingText` is spawned.
2. **Balloon spawning** — New balloons are spawned at random intervals (`SPAWN_MIN_MS`–`SPAWN_MAX_MS`), up to `MAX_BALLOONS`. Each balloon is randomly assigned as good (+1), bad (−1, red, 5% chance), or joker (+3, 5% chance).
3. **Balloon physics** — Each balloon floats upward at a random speed with sinusoidal horizontal drift and wobble. Balloons that float off the top of the screen are removed.
4. **Game states** — `CALIBRATING` → `PLAYING` → `GAME_OVER`. The 60-second timer starts when the player clicks the start button. At game over, the player enters their name and the score is compared against the leaderboard.
5. **Leaderboard & confetti** — If the score beats the current best, a confetti burst animation (`ConfettiBurst`) plays for `CONFETTI_SHOW_SEC=6.5 s`.

---

### Thread Safety Summary

| Shared Object | Access Method |
|---|---|
| `CamBState._buffer` | `threading.Lock` on every read/write |
| `hit_queue` | `queue.Queue` (thread-safe by design) |
| `CamAHitPredictor._history` | `threading.Lock` inside `feed()` and `_fire()` |
| `calib_done` events | `threading.Event` (set once, polled by main loop) |
| `stop_event` | `threading.Event` (set to cleanly shut down all workers) |
