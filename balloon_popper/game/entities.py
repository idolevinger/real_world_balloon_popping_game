import math, random
import pygame

from ..config import (
    BALLOON_RADIUS, BALLOON_OUTLINE, BALLOON_STRING_LEN,
    SPEED_MIN, SPEED_MAX, POP_PARTICLES, POP_LIFETIME,
)

class Balloon:
    def __init__(self, x, y, color, points=1, kind="good"):
        self.x = float(x); self.y = float(y); self.color = color
        self.points = int(points)
        self.kind = str(kind)
        self.is_bad = (self.points < 0)

        self.rx = float(BALLOON_RADIUS)
        self.ry = float(BALLOON_RADIUS * 1.25)
        self.speed = random.uniform(SPEED_MIN, SPEED_MAX)
        self.drift = random.uniform(-30, 30)
        self.phase = random.uniform(0, math.tau)
        self.wobble_amp  = random.uniform(6, 16)
        self.wobble_freq = random.uniform(0.8, 1.4)

    def update(self, dt):
        self.y -= self.speed * dt
        self.x += self.drift * dt
        self.phase += math.tau * self.wobble_freq * dt
        self.x += math.sin(self.phase) * self.wobble_amp * dt

    def is_offscreen(self):
        return self.y + self.ry < -20

    def hit_test(self, px, py, hit_r=0):
        dx = (px - self.x) / (self.rx + hit_r)
        dy = (py - self.y) / (self.ry + hit_r)
        return dx * dx + dy * dy <= 1.0

    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        body = pygame.Rect(0, 0, int(2 * self.rx), int(2 * self.ry))
        body.center = (cx, cy)

        pygame.draw.ellipse(surf, self.color, body)

        hlc = tuple(min(255, int(c * 1.15 + 20)) for c in self.color)
        hl = pygame.Rect(0, 0, int(2 * self.rx * 0.45), int(2 * self.ry * 0.35))
        hl.center = (int(self.x - self.rx * 0.25), int(self.y - self.ry * 0.25))
        pygame.draw.ellipse(surf, hlc, hl)

        pygame.draw.ellipse(surf, (0, 0, 0), body, BALLOON_OUTLINE)

        ky = int(self.y + self.ry * 0.85)
        knot = [(int(self.x - 14), ky), (int(self.x + 14), ky), (int(self.x), ky + 24)]
        pygame.draw.polygon(surf, self.color, knot)
        pygame.draw.polygon(surf, (0, 0, 0), knot, 2)

        st = (int(self.x), ky + 24)
        sb = (int(self.x + math.sin(self.phase) * 12), ky + 24 + BALLOON_STRING_LEN)
        pygame.draw.line(surf, (220, 220, 220), st, sb, 2)

        # Joker badge (shows it's worth +3)
        if self.kind == "joker":
            badge = pygame.Rect(0, 0, int(self.rx * 0.95), int(self.ry * 0.45))
            badge.center = (cx, int(cy - self.ry * 0.10))
            pygame.draw.ellipse(surf, (255, 255, 255), badge)
            pygame.draw.ellipse(surf, (0, 0, 0), badge, 3)
            txt = pygame.font.SysFont(None, max(28, int(self.ry * 0.35))).render("+3", True, (0, 0, 0))
            surf.blit(txt, (badge.centerx - txt.get_width() // 2, badge.centery - txt.get_height() // 2))


class PopEffect:
    def __init__(self, x, y, color):
        self.x = float(x); self.y = float(y); self.color = color; self.t = 0.0
        self.particles = []
        for _ in range(POP_PARTICLES):
            ang = random.uniform(0, math.tau); spd = random.uniform(220, 520)
            self.particles.append([math.cos(ang) * spd, math.sin(ang) * spd, random.randint(3, 7)])

    def update(self, dt):
        self.t += dt

    def alive(self):
        return self.t < POP_LIFETIME

    def draw(self, surf):
        a = max(0.0, 1.0 - self.t / POP_LIFETIME)
        for vx, vy, r in self.particles:
            px = self.x + vx * self.t
            py = self.y + vy * self.t + 220 * self.t ** 2
            c = tuple(max(0, min(255, int(ch * (0.55 + 0.45 * a)))) for ch in self.color)
            pygame.draw.circle(surf, c, (int(px), int(py)), max(1, int(r * a)))
