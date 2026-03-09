import time, math, random, threading, queue

import numpy as np
import cv2
import pygame

from balloon_popper.config import (
    PROJECTOR_DISPLAY_INDEX, FPS, BG_COLOR,
    SPAWN_MIN_MS, SPAWN_MAX_MS, MAX_BALLOONS,
    HIT_RADIUS_PX, POP_COOLDOWN_SEC, HIT_DRAW_SEC, DEBUG_DRAW_HIT_MARKER,
    GAME_DURATION_SEC,
    CONFETTI_PARTICLES, CONFETTI_SHOW_SEC,
)
from balloon_popper.game.entities import Balloon, PopEffect
from balloon_popper.game.effects import ConfettiBurst, FloatingText
from balloon_popper.game.factory import make_balloon, next_spawn_ms
from balloon_popper.game.ui import (
    draw_calibration_screen, draw_start_button, draw_game_over
)
from balloon_popper.leaderboard import (
    load_leaderboard, save_leaderboard, leaderboard_best, add_score_to_leaderboard
)
from balloon_popper.cameras.state import CamBState
from balloon_popper.cameras.worker_a import CameraAWorker
from balloon_popper.cameras.worker_b import CameraBWorker

def main():
    pygame.init()
    pygame.display.set_caption("Balloon Popper – Dual Camera Predictive (Split)")
    screen = pygame.display.set_mode((0, 0), pygame.NOFRAME, display=PROJECTOR_DISPLAY_INDEX)
    W, H = screen.get_size()
    clock = pygame.time.Clock()

    font_big   = pygame.font.SysFont(None, 84)
    font_hud   = pygame.font.SysFont(None, 60)
    font_mid   = pygame.font.SysFont(None, 56)
    font_small = pygame.font.SysFont(None, 34)

    font_lb_title = pygame.font.SysFont(None, 66)
    font_lb_row   = pygame.font.SysFont(None, 44)

    hit_q      = queue.Queue(maxsize=256)
    stop_event = threading.Event()
    calib_a    = threading.Event()
    calib_b    = threading.Event()

    cam_b_state = CamBState()

    cam_a = CameraAWorker(cam_b_state, hit_q, stop_event, calib_a, W, H)
    cam_b = CameraBWorker(cam_b_state, stop_event, calib_b, W, H)
    cam_a.start()
    cam_b.start()

    leaderboard = load_leaderboard()
    best_before = leaderboard_best(leaderboard)

    balloons: list[Balloon] = []
    pops: list[PopEffect] = []
    confetti: list[ConfettiBurst] = []
    floaters: list[FloatingText] = []

    score = 0
    spawn_timer = next_spawn_ms(SPAWN_MIN_MS, SPAWN_MAX_MS)
    last_pop_t = 0.0
    last_hit_pt = None
    last_hit_t = 0.0
    game_start_t = None

    state = "CALIBRATING"
    running = True
    name_input = ""
    score_saved = False
    broke_record = False
    confetti_start_t = None
    confetti_next_spawn_t = 0.0

    def reset_game():
        nonlocal score, spawn_timer, last_pop_t, last_hit_pt, last_hit_t, game_start_t
        nonlocal name_input, score_saved, broke_record, confetti_start_t, confetti_next_spawn_t
        balloons.clear(); pops.clear(); confetti.clear(); floaters.clear()
        score = 0
        spawn_timer = next_spawn_ms(SPAWN_MIN_MS, SPAWN_MAX_MS)
        last_pop_t = 0.0
        last_hit_pt = None
        last_hit_t = 0.0
        game_start_t = time.time()
        name_input = ""
        score_saved = False
        broke_record = False
        confetti_start_t = None
        confetti_next_spawn_t = 0.0

    while running:
        dt_ms = clock.tick(FPS)
        dt = dt_ms / 1000.0
        both = calib_a.is_set() and calib_b.is_set()

        # Events
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                running = False

            if state in ("CALIBRATING", "READY"):
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_SPACE and both:
                    state = "RUNNING"
                    reset_game()
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and both:
                    r = pygame.Rect(0, 0, 280, 90); r.center = (W // 2, H - 90)
                    if r.collidepoint(pygame.mouse.get_pos()):
                        state = "RUNNING"
                        reset_game()

            elif state == "RUNNING":
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_r:
                    reset_game()

            elif state == "GAME_OVER":
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_SPACE:
                        state = "RUNNING"
                        reset_game()
                    elif ev.key == pygame.K_RETURN:
                        if not score_saved:
                            leaderboard[:] = add_score_to_leaderboard(leaderboard, name_input, score)
                            save_leaderboard(leaderboard)
                            score_saved = True
                    elif ev.key == pygame.K_BACKSPACE:
                        name_input = name_input[:-1]
                    else:
                        ch = ev.unicode
                        if ch and ch.isprintable() and len(name_input) < 18:
                            if ch.isalnum() or ch in " _-.":
                                name_input += ch

                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    btn = pygame.Rect(0, 0, 360, 86); btn.center = (W // 2, H - 140)
                    if btn.collidepoint(pygame.mouse.get_pos()):
                        state = "RUNNING"
                        reset_game()

        if state == "CALIBRATING" and both:
            state = "READY"

        if state in ("CALIBRATING", "READY"):
            draw_calibration_screen(screen, W, H, font_big, font_small, calib_a.is_set(), calib_b.is_set())
            if both:
                draw_start_button(screen, W, H, font_mid, pygame.mouse.get_pos())
            pygame.display.flip()
            continue

        # RUNNING
        if state == "RUNNING":
            now = time.time()
            elapsed = 0.0 if game_start_t is None else (now - game_start_t)
            remaining = max(0.0, GAME_DURATION_SEC - elapsed)

            if remaining <= 0.0:
                state = "GAME_OVER"
                score_saved = False
                name_input = ""
                broke_record = (score > best_before)
                if broke_record:
                    confetti_start_t = now
                    confetti_next_spawn_t = now
                    confetti.append(ConfettiBurst(W, H))
                    confetti.append(ConfettiBurst(W, H, n=int(CONFETTI_PARTICLES * 0.7)))
                    confetti.append(ConfettiBurst(W, H, n=int(CONFETTI_PARTICLES * 0.7)))
                continue

            # read newest hit
            last_hit = None
            while True:
                try:
                    last_hit = hit_q.get_nowait()
                except queue.Empty:
                    break

            if last_hit is not None:
                last_hit_pt = last_hit
                last_hit_t = now

            # hit -> pop
            if last_hit is not None and (now - last_pop_t) >= POP_COOLDOWN_SEC:
                hx, hy = last_hit
                idx = None
                for i in range(len(balloons) - 1, -1, -1):
                    if balloons[i].hit_test(hx, hy, hit_r=HIT_RADIUS_PX):
                        idx = i
                        break

                if idx is not None:
                    b = balloons.pop(idx)
                    pops.append(PopEffect(b.x, b.y, b.color))
                    delta = int(getattr(b, "points", 1))
                    score += delta

                    if delta >= 3:
                        txt_col = (245, 245, 255)
                    elif delta > 0:
                        txt_col = (120, 255, 160)
                    else:
                        txt_col = (255, 120, 120)
                    floaters.append(FloatingText(b.x, b.y - 10, f"{delta:+d}", txt_col, lifetime=0.95))

                    last_pop_t = now

            # spawn
            spawn_timer -= dt_ms
            if spawn_timer <= 0:
                if len(balloons) < MAX_BALLOONS:
                    x = random.randint(140 + 40, W - 140 - 40)
                    balloons.append(make_balloon(x, H + 140 + 10))
                spawn_timer = next_spawn_ms(SPAWN_MIN_MS, SPAWN_MAX_MS)

            # update
            for b in balloons:
                b.update(dt)
            balloons[:] = [b for b in balloons if not b.is_offscreen()]

            for p in pops:
                p.update(dt)
            pops[:] = [p for p in pops if p.alive()]

            for f in floaters:
                f.update(dt)
            floaters[:] = [f for f in floaters if f.alive()]

            # draw
            screen.fill(BG_COLOR)
            for b in balloons: b.draw(screen)
            for p in pops:     p.draw(screen)
            for f in floaters: f.draw(screen, font_mid)

            if DEBUG_DRAW_HIT_MARKER and last_hit_pt and (time.time() - last_hit_t) <= HIT_DRAW_SEC:
                # enable if you want: from balloon_popper.draw_helpers import draw_hit_x
                pass

            # HUD
            screen.blit(font_hud.render(f"Score: {score}", True, (0, 0, 0)), (26, 22))
            screen.blit(font_hud.render(f"Score: {score}", True, (255, 255, 255)), (24, 20))

            screen.blit(font_hud.render(f"Time: {remaining:0.0f}s", True, (0, 0, 0)), (26, 72))
            screen.blit(font_hud.render(f"Time: {remaining:0.0f}s", True, (255, 255, 255)), (24, 70))

            pygame.display.flip()
            continue

        # GAME OVER
        if state == "GAME_OVER":
            now = time.time()

            if broke_record and confetti_start_t is not None and (now - confetti_start_t) < CONFETTI_SHOW_SEC:
                if now >= confetti_next_spawn_t:
                    confetti.append(ConfettiBurst(W, H, n=int(CONFETTI_PARTICLES * 0.6)))
                    confetti_next_spawn_t = now + 0.55

            for c in confetti:
                c.update(dt)
            confetti[:] = [c for c in confetti if c.alive()]

            draw_game_over(
                screen, W, H, font_big, font_mid, font_small, font_lb_title, font_lb_row,
                score, name_input, leaderboard, broke_record
            )
            for c in confetti:
                c.draw(screen)

            pygame.display.flip()
            continue

    stop_event.set()
    pygame.quit()

if __name__ == "__main__":
    main()
