# Balloon Popper (split project)

Run:
```bash
python full_fixed_3_main.py
```

Main knobs:
- `balloon_popper/config.py` (all settings)

Structure:
- `balloon_popper/cameras/` : Camera A/B workers + tracking/prediction logic
- `balloon_popper/game/`    : balloons, effects, UI
- `balloon_popper/leaderboard.py` : load/save leaderboard.json (stored in repo root)

Notes:
- On Windows the capture backend is set to DirectShow (`CAP_BACKEND=700`). If you run on Linux, change it to `cv2.CAP_V4L2` (or set the number accordingly).
- If you want to change the ball color threshold, tune:
  - Camera A: `BALL_HSV_LOWER/UPPER`
  - Camera B: `B_BALL_HSV_LOWER/UPPER`
