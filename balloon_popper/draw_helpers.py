import pygame

def draw_hit_x(surf, x, y, size=34, thickness=6,
               color=(255, 255, 255), outline=(0, 0, 0)):
    x, y = int(x), int(y)
    pygame.draw.line(surf, outline, (x - size, y - size), (x + size, y + size), thickness + 4)
    pygame.draw.line(surf, outline, (x - size, y + size), (x + size, y - size), thickness + 4)
    pygame.draw.line(surf, color,   (x - size, y - size), (x + size, y + size), thickness)
    pygame.draw.line(surf, color,   (x - size, y + size), (x + size, y - size), thickness)
