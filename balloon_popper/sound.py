import os
import pygame

_POP = None
_END_ENTER = None
_END_NOENTER = None
_READY = False


def init(asset_dir: str):
    """
    Initializes pygame mixer and loads sounds from asset_dir.
    Missing files are allowed (sound will just be skipped).
    """
    global _POP, _END_ENTER, _END_NOENTER, _READY

    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        _READY = True
    except Exception:
        _READY = False
        return

    def load(name: str):
        path = os.path.join(asset_dir, name)
        if os.path.exists(path):
            try:
                return pygame.mixer.Sound(path)
            except Exception:
                return None
        return None

    _POP = load("pop.wav")
    _END_ENTER = load("end_enter.wav")
    _END_NOENTER = load("end_noenter.wav")


def play_pop():
    if _READY and _POP:
        try:
            _POP.play()
        except Exception:
            pass


def play_end(entered_leaderboard: bool):
    if not _READY:
        return
    s = _END_ENTER if entered_leaderboard else _END_NOENTER
    if s:
        try:
            s.play()
        except Exception:
            pass