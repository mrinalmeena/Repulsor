"""
effects.py
Implements each "superpower": takes the current gesture + hand data and
draws the corresponding cinematic effect, driving the particle system
from particles/particle_system.py.
"""

import time
import math
import random
import cv2
import numpy as np

from utils import Colors, lerp, clamp, draw_glow_circle
from particles.particle_system import ParticleSystem
from hud import draw_hexagon, draw_rotating_ring, draw_text


class EffectsEngine:
    def __init__(self, particle_system: ParticleSystem):
        self.ps = particle_system
        self.repulsor_charge = 0.0     # 0..1, builds while fist is held
        self.pinch_energy = 0.0
        self.missiles = []             # active missile projectiles
        self.last_missile_launch = 0
        self.unibeam_active_since = None
        self.screen_shake = 0.0        # magnitude, decays each frame

    # ------------------------------------------------------------------ #
    def frame_offset(self):
        """Call once per frame to get a (dx, dy) shake offset, and decay it."""
        if self.screen_shake <= 0:
            return 0, 0
        dx = random.uniform(-1, 1) * self.screen_shake
        dy = random.uniform(-1, 1) * self.screen_shake
        self.screen_shake *= 0.85
        if self.screen_shake < 0.5:
            self.screen_shake = 0
        return int(dx), int(dy)

    # ------------------------------------------------------------------ #
    # 2. PALM FORWARD -> Blue energy shield
    # ------------------------------------------------------------------ #
    def draw_shield(self, img, hand, t):
        cx, cy = hand.palm_center
        radius = 90
        draw_glow_circle(img, (cx, cy), radius, Colors.ARC_BLUE, intensity=0.35, layers=3)
        draw_rotating_ring(img, (cx, cy), radius, (t * 80) % 360, Colors.CYAN, 2)
        draw_hexagon(img, (cx, cy), radius - 15, Colors.CYAN, 1, rotation=t * 30)
        draw_hexagon(img, (cx, cy), radius - 15, Colors.CYAN, 1, rotation=-t * 20)
        cv2.circle(img, (cx, cy), radius, Colors.ARC_BLUE, 2, cv2.LINE_AA)
        if random.random() < 0.5:
            self.ps.emit_glow(cx, cy, Colors.CYAN, n=2, speed=60, radius=4)
        return img

    # ------------------------------------------------------------------ #
    # 3 & 4. CLOSED FIST -> charge repulsor, OPEN PALM after -> fire
    # ------------------------------------------------------------------ #
    def charge_repulsor(self, hand, dt):
        self.repulsor_charge = clamp(self.repulsor_charge + dt * 0.6, 0, 1)
        cx, cy = hand.palm_center
        if random.random() < 0.6:
            self.ps.emit_electric(cx, cy, Colors.CYAN, n=int(4 + self.repulsor_charge * 6))
        self.screen_shake = max(self.screen_shake, self.repulsor_charge * 2)
        return self.repulsor_charge

    def draw_repulsor_charge(self, img, hand, t):
        cx, cy = hand.palm_center
        r = int(15 + 40 * self.repulsor_charge)
        draw_glow_circle(img, (cx, cy), r, Colors.ELECTRIC_BLUE, intensity=0.5)
        draw_text(img, f"CHARGING {int(self.repulsor_charge * 100)}%", (cx - 50, cy - r - 15),
                  0.5, Colors.CYAN, 1)
        # power ring
        cv2.ellipse(img, (cx, cy), (r + 10, r + 10), 0, 0, int(360 * self.repulsor_charge),
                    Colors.CYAN, 3, cv2.LINE_AA)
        return img

    def fire_repulsor(self, img, hand):
        """Fires a beam from the palm outward (up/forward on screen) and resets charge."""
        cx, cy = hand.palm_center
        power = self.repulsor_charge
        self.repulsor_charge = 0.0
        self.screen_shake = 12 * power

        end = (cx, max(cy - 500, 0))
        thickness = int(8 + 24 * power)
        overlay = img.copy()
        cv2.line(overlay, (cx, cy), end, Colors.WHITE, thickness, cv2.LINE_AA)
        cv2.line(overlay, (cx, cy), end, Colors.CYAN, max(thickness - 6, 2), cv2.LINE_AA)
        cv2.addWeighted(overlay, 0.85, img, 0.15, 0, img)

        self.ps.emit_shockwave(cx, cy, Colors.CYAN, n=int(30 + 30 * power), speed=300 + 200 * power)
        self.ps.emit_smoke(cx, cy, n=6)
        draw_glow_circle(img, (cx, cy), int(20 + 30 * power), Colors.WHITE, intensity=0.6)
        return img

    # ------------------------------------------------------------------ #
    # 5. INDEX FINGER -> laser beam
    # ------------------------------------------------------------------ #
    def draw_laser(self, img, hand):
        tip = hand.finger_tips["index"][:2]
        pip = hand.landmarks[6][:2]
        dx, dy = tip[0] - pip[0], tip[1] - pip[1]
        length = math.hypot(dx, dy) or 1
        dirx, diry = dx / length, dy / length
        end = (int(tip[0] + dirx * 600), int(tip[1] + diry * 600))

        overlay = img.copy()
        cv2.line(overlay, tip, end, Colors.RED, 6, cv2.LINE_AA)
        cv2.line(overlay, tip, end, (200, 200, 255), 2, cv2.LINE_AA)
        cv2.addWeighted(overlay, 0.8, img, 0.2, 0, img)

        draw_glow_circle(img, tip, 8, Colors.RED, intensity=0.6)
        if random.random() < 0.7:
            self.ps.emit_spark(end[0], end[1], Colors.RED, n=6, speed=120)
        return img

    # ------------------------------------------------------------------ #
    # 6. PINCH -> energy ball that grows with distance, release = pulse
    # ------------------------------------------------------------------ #
    def update_pinch(self, hand):
        cx, cy = (hand.finger_tips["thumb"][0] + hand.finger_tips["index"][0]) // 2, \
                 (hand.finger_tips["thumb"][1] + hand.finger_tips["index"][1]) // 2
        self.pinch_energy = clamp(hand.pinch_distance / 150, 0, 1)
        return (cx, cy), self.pinch_energy

    def draw_pinch_ball(self, img, center, energy):
        r = int(10 + 40 * energy)
        draw_glow_circle(img, center, r, Colors.ELECTRIC_BLUE, intensity=0.5)
        if random.random() < 0.7:
            self.ps.emit_electric(center[0], center[1], Colors.CYAN, n=4)
        return img

    def release_pulse(self, img, center, energy):
        self.ps.emit_shockwave(center[0], center[1], Colors.CYAN, n=int(20 + 30 * energy),
                                speed=250 + 200 * energy)
        draw_glow_circle(img, center, int(20 + 30 * energy), Colors.WHITE, intensity=0.7)
        self.screen_shake = max(self.screen_shake, 6 * energy)
        return img

    # ------------------------------------------------------------------ #
    # 7. VICTORY -> launch missiles at a locked target (screen center demo)
    # ------------------------------------------------------------------ #
    def launch_missiles(self, hand, target):
        now = time.time()
        if now - self.last_missile_launch < 1.2:
            return
        self.last_missile_launch = now
        origin = hand.palm_center
        for i in range(2):
            self.missiles.append({
                "pos": [origin[0] + i * 20 - 10, origin[1]],
                "target": target,
                "born": now,
                "life": 1.0,
            })

    def update_missiles(self, img, dt):
        alive = []
        for m in self.missiles:
            tx, ty = m["target"]
            px, py = m["pos"]
            dx, dy = tx - px, ty - py
            dist = math.hypot(dx, dy) or 1
            speed = 700
            m["pos"][0] += dx / dist * speed * dt
            m["pos"][1] += dy / dist * speed * dt
            self.ps.emit_trail(m["pos"][0], m["pos"][1], dx / dist, dy / dist, Colors.HOT_ORANGE)
            cv2.circle(img, (int(m["pos"][0]), int(m["pos"][1])), 5, Colors.HOT_ORANGE, -1)
            if dist < 25:
                self.ps.emit_shockwave(tx, ty, Colors.HOT_ORANGE, n=40, speed=350)
                self.ps.emit_smoke(tx, ty, n=10)
                self.screen_shake = max(self.screen_shake, 10)
            else:
                alive.append(m)
        self.missiles = alive

    def draw_target_lock(self, img, target, t):
        cx, cy = target
        r = 40 + int(5 * math.sin(t * 6))
        cv2.rectangle(img, (cx - r, cy - r), (cx + r, cy + r), Colors.RED, 2)
        for corner in [(-r, -r), (r, -r), (-r, r), (r, r)]:
            x, y = cx + corner[0], cy + corner[1]
            cv2.line(img, (x, y), (x - 10 * np.sign(corner[0] or 1), y), Colors.RED, 3)
        draw_text(img, "TARGET LOCKED", (cx - 60, cy - r - 15), 0.5, Colors.RED, 2)
        return img

    # ------------------------------------------------------------------ #
    # 8. BOTH HANDS OPEN -> UNIBEAM
    # ------------------------------------------------------------------ #
    def draw_unibeam(self, img, hand_a, hand_b, t):
        if self.unibeam_active_since is None:
            self.unibeam_active_since = time.time()
        charge_t = clamp(time.time() - self.unibeam_active_since, 0, 1.2) / 1.2

        cx = (hand_a.palm_center[0] + hand_b.palm_center[0]) // 2
        cy = (hand_a.palm_center[1] + hand_b.palm_center[1]) // 2

        if charge_t < 1.0:
            draw_glow_circle(img, (cx, cy), int(20 + 60 * charge_t), Colors.WHITE, intensity=0.5)
            draw_text(img, "UNIBEAM CHARGING", (cx - 90, cy - 90), 0.6, Colors.CYAN, 2)
            self.ps.emit_electric(cx, cy, Colors.CYAN, n=10)
        else:
            self.screen_shake = 15
            overlay = img.copy()
            end = (cx, 0)
            cv2.line(overlay, (cx, cy), end, Colors.WHITE, 60, cv2.LINE_AA)
            cv2.line(overlay, (cx, cy), end, Colors.CYAN, 30, cv2.LINE_AA)
            cv2.addWeighted(overlay, 0.9, img, 0.1, 0, img)
            self.ps.emit_shockwave(cx, cy, Colors.WHITE, n=50, speed=400)
            flash = img.copy()
            flash[:] = Colors.WHITE
            cv2.addWeighted(flash, 0.15, img, 0.85, 0, img)
        return img

    def reset_unibeam(self):
        self.unibeam_active_since = None
