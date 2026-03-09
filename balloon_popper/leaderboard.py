import os, json
from .config import LEADERBOARD_FILE, LEADERBOARD_SIZE

def _lb_path():
    base = os.path.dirname(os.path.abspath(__file__))
    # leaderboard.json sits next to the package folder when running from repo root,
    # so we store it in the repo root by default:
    root = os.path.dirname(base)
    return os.path.join(root, LEADERBOARD_FILE)

def load_leaderboard():
    path = _lb_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            out = []
            for row in data:
                if not isinstance(row, dict):
                    continue
                name = str(row.get("name", ""))[:18]
                score = int(row.get("score", 0))
                out.append({"name": name, "score": score})
            out.sort(key=lambda r: r["score"], reverse=True)
            return out[:LEADERBOARD_SIZE]
    except Exception:
        pass
    return []

def save_leaderboard(rows):
    path = _lb_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(rows[:LEADERBOARD_SIZE], f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[leaderboard] failed to save: {e}")

def leaderboard_best(rows):
    return int(rows[0]["score"]) if rows else 0

def add_score_to_leaderboard(rows, name, score):
    name = (name or "").strip() or "PLAYER"
    rows = list(rows)
    rows.append({"name": name[:18], "score": int(score)})
    rows.sort(key=lambda r: r["score"], reverse=True)
    return rows[:LEADERBOARD_SIZE]
