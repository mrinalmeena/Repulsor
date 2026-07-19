"""
particles/particle_system.py
A small, dependency-free 2D particle system. Every "power" in Iron Vision
(shield, repulsor, laser, unibeam, missiles) spawns particles from here
instead of hand-rolling its own effect code.
"""

import random
import math
import cv2
import numpy as np


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "radius", "color", "kind", "gravity")

    def __init__(self, x, y, vx, vy, life, radius, color, kind="spark", gravity=0.0):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = life
        self.max_life = life
        self.radius = radius
        self.color = color
        self.kind = kind
        self.gravity = gravity

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.gravity * dt
        self.life -= dt
        if self.kind == "smoke":
            self.radius += 18 * dt
        return self.life > 0

    def draw(self, img):
        t = max(self.life / self.max_life, 0)
        alpha = t
        r = max(int(self.radius * (0.4 + 0.6 * t)), 1)
        color = tuple(int(c * (0.6 + 0.4 * t)) for c in self.color)

        overlay = img.copy()
        if self.kind == "smoke":
            cv2.circle(overlay, (int(self.x), int(self.y)), r, (60, 60, 60), -1, cv2.LINE_AA)
            cv2.addWeighted(overlay, alpha * 0.25, img, 1 - alpha * 0.25, 0, img)
        else:
            cv2.circle(overlay, (int(self.x), int(self.y)), r, color, -1, cv2.LINE_AA)
            cv2.addWeighted(overlay, alpha * 0.85, img, 1 - alpha * 0.85, 0, img)


class ParticleSystem:
    def __init__(self, max_particles=1500):
        self.particles = []
        self.max_particles = max_particles

    # --- emitters ------------------------------------------------------- #
    def emit_glow(self, x, y, color, n=6, speed=40, life=0.4, radius=6):
        for _ in range(n):
            ang = random.uniform(0, 2 * math.pi)
            spd = random.uniform(speed * 0.3, speed)
            self._add(Particle(x, y, math.cos(ang) * spd, math.sin(ang) * spd,
                                life, radius, color, "glow"))

    def emit_spark(self, x, y, color, n=10, speed=180):
        for _ in range(n):
            ang = random.uniform(0, 2 * math.pi)
            spd = random.uniform(speed * 0.4, speed)
            self._add(Particle(x, y, math.cos(ang) * spd, math.sin(ang) * spd,
                                random.uniform(0.2, 0.5), random.uniform(2, 4), color, "spark"))

    def emit_electric(self, x, y, color, n=8):
        for _ in range(n):
            ang = random.uniform(0, 2 * math.pi)
            spd = random.uniform(60, 220)
            self._add(Particle(x, y, math.cos(ang) * spd, math.sin(ang) * spd,
                                random.uniform(0.1, 0.25), random.uniform(1, 3), color, "spark"))

    def emit_smoke(self, x, y, n=4):
        for _ in range(n):
            self._add(Particle(x, y, random.uniform(-20, 20), random.uniform(-60, -20),
                                random.uniform(0.8, 1.6), random.uniform(6, 14),
                                (80, 80, 80), "smoke"))

    def emit_shockwave(self, x, y, color, n=40, speed=350):
        for i in range(n):
            ang = 2 * math.pi * i / n
            self._add(Particle(x, y, math.cos(ang) * speed, math.sin(ang) * speed,
                                0.35, 3, color, "spark"))

    def emit_trail(self, x, y, vx, vy, color):
        self._add(Particle(x, y, -vx * 0.1 + random.uniform(-15, 15),
                            -vy * 0.1 + random.uniform(-15, 15),
                            0.3, random.uniform(2, 5), color, "spark"))

    def _add(self, p):
        if len(self.particles) < self.max_particles:
            self.particles.append(p)

    # --- lifecycle -------------------------------------------------------#
    def update(self, dt):
        self.particles = [p for p in self.particles if p.update(dt)]

    def draw(self, img):
        for p in self.particles:
            p.draw(img)

    def clear(self):
        self.particles.clear()
