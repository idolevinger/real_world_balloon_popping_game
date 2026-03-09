import math, random
import pygame

from ..config import CONFETTI_PARTICLES, CONFETTI_LIFETIME

class FloatingText:
    def __init__(self, x, y, text, color, lifetime=0.9):
        self.x = float(x); self.y = float(y)
        self.text = str(text)
        self.color = tuple(color)
        self.t = 0.0
        self.lifetime = float(lifetime)
        self.vy = -90.0
        self.vx = random.uniform(-25, 25)

    def update(self, dt):
        self.t += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy *= 0.98

    def alive(self):
        return self.t < self.lifetime

    def draw(self, surf, font):
        a = max(0.0, 1.0 - self.t / self.lifetime)
        img = font.render(self.text, True, self.color).convert_alpha()
        img.set_alpha(int(255 * a))
        surf.blit(img, (int(self.x - img.get_width() // 2), int(self.y - img.get_height() // 2)))


class ConfettiBurst:
    def __init__(self, w, h, n=CONFETTI_PARTICLES):
        self.w = int(w); self.h = int(h)
        self.t = 0.0
        self.parts = []
        for _ in range(int(n)):
            x = random.uniform(-0.05 * self.w, 1.05 * self.w)
            y = random.uniform(-0.25 * self.h, 0.05 * self.h)
            vx = random.uniform(-320, 320)
            vy = random.uniform(60, 520)
            size = random.randint(6, 14)
            shape = random.choice(["rect", "circle"])
            c = (random.randint(80, 255), random.randint(80, 255), random.randint(80, 255))
            self.parts.append([x, y, vx, vy, size, c, shape])

    def update(self, dt):
        self.t += dt
        g = 980.0
        wind = 40.0 * math.sin(self.t * 2.2)
        for p in self.parts:
            p[2] += wind * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += g * dt
            if p[0] < -80: p[0] = self.w + 80
            if p[0] > self.w + 80: p[0] = -80

    def alive(self):
        return self.t < CONFETTI_LIFETIME

    def draw(self, surf):
        a = max(0.0, 1.0 - self.t / CONFETTI_LIFETIME)
        alpha = int(255 * min(1.0, max(0.0, a)))
        for x, y, _, _, sz, c, shape in self.parts:
            col = (c[0], c[1], c[2], alpha)
            if shape == "circle":
                s = pygame.Surface((sz * 2, sz * 2), pygame.SRCALPHA)
                pygame.draw.circle(s, col, (sz, sz), sz)
                surf.blit(s, (int(x - sz), int(y - sz)))
            else:
                s = pygame.Surface((sz, sz), pygame.SRCALPHA)
                pygame.draw.rect(s, col, pygame.Rect(0, 0, sz, sz), border_radius=3)
                surf.blit(s, (int(x), int(y)))
