import random
from .entities import Balloon
from ..config import BAD_BALLOON_PROB, JOKER_BALLOON_PROB

def random_good_balloon_color():
    # Good balloons are explicitly NOT red.
    return random.choice([
        (255, 160, 60),   # orange
        (90, 220, 120),   # green
        (70, 180, 255),   # blue
        (165, 100, 255),  # purple
        (255, 110, 210),  # pink
        (80, 255, 230),   # cyan
    ])

def make_balloon(x, y):
    r = random.random()
    if r < JOKER_BALLOON_PROB:
        return Balloon(x, y, (245, 245, 245), points=3, kind="joker")
    if random.random() < BAD_BALLOON_PROB:
        return Balloon(x, y, (235, 40, 40), points=-1, kind="bad")
    return Balloon(x, y, random_good_balloon_color(), points=1, kind="good")

def next_spawn_ms(spawn_min_ms, spawn_max_ms):
    return random.randint(spawn_min_ms, spawn_max_ms)
