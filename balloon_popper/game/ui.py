import math, random, time
import pygame

from ..config import BALLOON_RADIUS, CONFETTI_PARTICLES, LEADERBOARD_SIZE

def draw_calibration_screen(screen, W, H, font_big, font_small, done_a, done_b):
    screen.fill((245, 245, 245))
    m = 40
    for (x, y) in [(m, m), (W - m, m), (W - m, H - m), (m, H - m)]:
        pygame.draw.circle(screen, (40, 40, 40), (x, y), 18)
        pygame.draw.circle(screen, (255, 60, 60), (x, y), 12)
        pygame.draw.circle(screen, (255, 255, 255), (x, y), 6)

    t = font_big.render("DUAL-CAMERA CALIBRATION", True, (20, 20, 20))
    screen.blit(t, (W // 2 - t.get_width() // 2, 40))

    s = lambda d: "✅ Done" if d else "⏳ Waiting…"
    y = 160
    for line in [
        f"Camera A  (side / distance):      {s(done_a)}",
        f"Camera B  (wall-facing / X+Y):    {s(done_b)}",
        "",
        "In each camera window: click 4 wall corners (TL→TR→BR→BL) then press 'c'.",
        "ESC to quit.",
    ]:
        surf = font_small.render(line, True, (30, 30, 30))
        screen.blit(surf, (W // 2 - surf.get_width() // 2, y))
        y += 42

    if done_a and done_b:
        msg = font_big.render("Both cameras ready!  Press SPACE to start.", True, (40, 140, 60))
        screen.blit(msg, (W // 2 - msg.get_width() // 2, H - 180))


def draw_start_button(screen, W, H, font_mid, mouse):
    r = pygame.Rect(0, 0, 280, 90)
    r.center = (W // 2, H - 90)
    col = (30, 190, 110) if r.collidepoint(mouse) else (40, 160, 90)
    pygame.draw.rect(screen, col, r, border_radius=18)
    pygame.draw.rect(screen, (20, 20, 20), r, 3, border_radius=18)

    t = font_mid.render("START", True, (255, 255, 255))
    screen.blit(t, (r.centerx - t.get_width() // 2, r.centery - t.get_height() // 2 - 8))

    font_hint = pygame.font.SysFont(None, 26)
    h = font_hint.render("SPACE", True, (235, 235, 235))
    screen.blit(h, (r.centerx - h.get_width() // 2, r.bottom - h.get_height() - 10))
    return r


def draw_balloon_backdrop(screen, W, H):
    top = (120, 180, 255)
    bot = (225, 240, 255)
    for y in range(H):
        t = y / max(1, H - 1)
        c = (
            int(top[0] * (1 - t) + bot[0] * t),
            int(top[1] * (1 - t) + bot[1] * t),
            int(top[2] * (1 - t) + bot[2] * t),
        )
        pygame.draw.line(screen, c, (0, y), (W, y))

    # clouds
    cloud_color = (255, 255, 255)
    for i in range(9):
        cx = int((i + 1) * W / 10 + (math.sin(time.time() * 0.18 + i) * 28))
        cy = int(H * 0.14 + (i % 3) * 58)
        for r in [105, 84, 68, 78]:
            s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*cloud_color, 70), (r, r), r)
            screen.blit(s, (cx - r + (i * 13) % 46, cy - r))

    def _draw_pretty_balloon(cx, cy, rx, ry, col, outline=3):
        body = pygame.Rect(0, 0, 2 * rx, 2 * ry)
        body.center = (cx, cy)
        pygame.draw.ellipse(screen, col, body)
        pygame.draw.ellipse(screen, (0, 0, 0), body, outline)

        hl = pygame.Surface((2 * rx, 2 * ry), pygame.SRCALPHA)
        pygame.draw.ellipse(
            hl,
            (255, 255, 255, 85),
            pygame.Rect(int(0.25 * rx), int(0.22 * ry), int(0.55 * rx), int(0.65 * ry)),
        )
        screen.blit(hl, (body.x, body.y))

        knot = [(cx - 10, cy + ry - 8), (cx + 10, cy + ry - 8), (cx, cy + ry + 10)]
        pygame.draw.polygon(screen, col, knot)
        pygame.draw.polygon(screen, (0, 0, 0), knot, 2)

        endx = cx + int(random.uniform(-22, 22))
        endy = cy + ry + int(random.uniform(140, 200))
        pygame.draw.line(screen, (70, 70, 80), (cx, cy + ry + 6), (endx, endy), 2)

    deco_colors = [
        (255, 160, 60), (90, 220, 120), (70, 180, 255),
        (165, 100, 255), (255, 110, 210), (80, 255, 230), (240, 240, 240)
    ]

    random.seed(1234)
    for _ in range(18):
        x = random.randint(90, W - 90)
        y = random.randint(90, int(H * 0.68))
        rx = random.randint(48, 92)
        ry = int(rx * random.uniform(1.18, 1.34))
        col = random.choice(deco_colors)
        _draw_pretty_balloon(x, y, rx, ry, col, outline=3)
    random.seed()


def draw_leaderboard(screen, W, H, font_title, font_row, rows, center_x, y):
    panel_w = int(W * 0.46)
    panel_h = 560
    panel = pygame.Rect(0, 0, panel_w, panel_h)
    panel.center = (center_x, y + panel_h // 2)

    pygame.draw.rect(screen, (16, 20, 30), panel, border_radius=22)
    pygame.draw.rect(screen, (90, 170, 255), panel.inflate(8, 8), 2, border_radius=26)
    pygame.draw.rect(screen, (70, 90, 120), panel, 2, border_radius=22)

    random.seed(2026)
    mini_cols = [
        (255, 160, 60), (90, 220, 120), (70, 180, 255),
        (165, 100, 255), (255, 110, 210), (80, 255, 230), (240, 240, 240)
    ]
    for _ in range(10):
        bx = random.randint(panel.x + 50, panel.right - 50)
        by = random.randint(panel.y + 120, panel.bottom - 40)
        rx = random.randint(14, 22)
        ry = int(rx * 1.25)
        col = random.choice(mini_cols)
        body = pygame.Rect(0, 0, 2 * rx, 2 * ry)
        body.center = (bx, by)
        pygame.draw.ellipse(screen, col, body)
        pygame.draw.ellipse(screen, (0, 0, 0), body, 2)
        hl = pygame.Surface((2 * rx, 2 * ry), pygame.SRCALPHA)
        pygame.draw.ellipse(hl, (255, 255, 255, 70), pygame.Rect(int(0.35 * rx), int(0.25 * ry), int(0.45 * rx), int(0.55 * ry)))
        screen.blit(hl, (body.x, body.y))
        pygame.draw.line(screen, (80, 80, 90), (bx, by + ry - 2), (bx + random.randint(-14, 14), by + ry + 55), 1)
    random.seed()

    title_bar = pygame.Rect(panel.x, panel.y, panel.w, 80)
    pygame.draw.rect(screen, (55, 110, 210), title_bar, border_radius=22)
    pygame.draw.rect(screen, (55, 110, 210), pygame.Rect(panel.x, panel.y + 48, panel.w, 32))

    title = font_title.render("🏆  LEADERBOARD  (TOP 10)", True, (245, 245, 255))
    screen.blit(title, (panel.x + 18, panel.y + 18))

    y0 = panel.y + 104
    if not rows:
        t = font_row.render("No scores yet — be the first!", True, (220, 220, 230))
        screen.blit(t, (panel.x + 18, y0))
        return

    rank_colors = [
        (255, 160, 60),
        (190, 210, 230),
        (220, 140, 110),
    ]
    alt_bg = [(24, 30, 46), (18, 24, 38)]

    for i, r in enumerate(rows[:LEADERBOARD_SIZE], start=1):
        row_rect = pygame.Rect(panel.x + 10, y0 - 6, panel.w - 20, 38)
        pygame.draw.rect(screen, alt_bg[i % 2], row_rect, border_radius=12)

        medal = "🥇" if i == 1 else ("🥈" if i == 2 else ("🥉" if i == 3 else "•"))
        rc = rank_colors[i - 1] if i <= 3 else (210, 210, 220)

        left = font_row.render(f"{medal}  {i:>2}. {r['name']}", True, rc)
        right = font_row.render(f"{r['score']}", True, (245, 245, 255))

        screen.blit(left, (row_rect.x + 12, row_rect.y + 7))
        screen.blit(right, (row_rect.right - right.get_width() - 12, row_rect.y + 7))
        y0 += 44


def draw_game_over(screen, W, H, font_big, font_mid, font_small,
                   font_lb_title, font_lb_row,
                   score, name_input, rows, is_record):
    draw_balloon_backdrop(screen, W, H)

    t = font_big.render("TIME'S UP!", True, (255, 255, 255))
    screen.blit(t, (W // 2 - t.get_width() // 2, 40))

    s = font_mid.render(f"Score: {score}", True, (245, 245, 245))
    screen.blit(s, (W // 2 - s.get_width() // 2, 130))

    if is_record:
        r = font_mid.render("NEW RECORD! 🎉", True, (255, 230, 120))
        screen.blit(r, (W // 2 - r.get_width() // 2, 195))

    prompt = font_small.render("Enter your name and press ENTER:", True, (220, 220, 220))
    screen.blit(prompt, (W // 2 - prompt.get_width() // 2, 260))

    box = pygame.Rect(0, 0, 520, 64)
    box.center = (W // 2, 330)
    pygame.draw.rect(screen, (35, 35, 40), box, border_radius=12)
    pygame.draw.rect(screen, (220, 220, 220), box, 2, border_radius=12)

    caret = "_" if (time.time() * 2) % 2 < 1 else " "
    name_surf = font_mid.render((name_input + caret)[:18], True, (255, 255, 255))
    screen.blit(name_surf, (box.x + 18, box.y + (box.h - name_surf.get_height()) // 2))

    draw_leaderboard(screen, W, H, font_lb_title, font_lb_row, rows, center_x=W // 2, y=430)

    # Restart button
    btn = pygame.Rect(0, 0, 360, 86)
    btn.center = (W // 2, H - 140)
    mx, my = pygame.mouse.get_pos()
    hover = btn.collidepoint((mx, my))
    base_col = (70, 210, 120) if not hover else (90, 235, 140)
    pygame.draw.rect(screen, base_col, btn, border_radius=18)
    pygame.draw.rect(screen, (10, 30, 18), btn, 3, border_radius=18)

    bt = font_mid.render("RESTART  ␣", True, (10, 18, 12))
    screen.blit(bt, (btn.centerx - bt.get_width() // 2, btn.centery - bt.get_height() // 2))

    hint = font_small.render("ESC to quit | SPACE or click RESTART", True, (190, 190, 200))
    screen.blit(hint, (W // 2 - hint.get_width() // 2, H - 70))

    return btn
