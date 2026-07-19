"""
game_mode.py
IRON VISION — DRONE DEFENSE

Drones spawn at the screen edge and fly toward your arc reactor (screen
center). You defend it by:
  - Aiming the INDEX FINGER laser at a drone and holding it there —
    sustained aim burns the drone down (a lock-on ring fills up).
  - Firing the REPULSOR (charge fist, release palm) for an AOE blast
    that instantly destroys everything in range — good for swarms.
  - MISSILES (victory sign) one-shot whatever is target-locked.

If a drone reaches the reactor, you take damage. Health hits 0 -> game
over screen. Waves get faster/denser the longer you survive. This is
the actual "game" — the powers from effects.py are the verbs, this file
is what gives them a reason to exist.
"""

import time
import random
import math
import cv2

from utils import Colors, distance, clamp
from hud import draw_text, glass_panel, draw_glow_circle
from leaderboard import Leaderboard

CORE_HEALTH_MAX = 100
LASER_LOCK_TIME = 0.55      # seconds of sustained aim needed to kill a drone with laser
DRONE_BASE_SPEED = 55
DRONE_HIT_RADIUS = 30


class Drone:
    _id_counter = 0

    def __init__(self, w, h, core, speed_mult=1.0):
        Drone._id_counter += 1
        self.id = Drone._id_counter

        edge = random.choice(["top", "bottom", "left", "right"])
        if edge == "top":
            self.x, self.y = random.uniform(0, w), -30
        elif edge == "bottom":
            self.x, self.y = random.uniform(0, w), h + 30
        elif edge == "left":
            self.x, self.y = -30, random.uniform(0, h)
        else:
            self.x, self.y = w + 30, random.uniform(0, h)

        self.core = core
        self.speed = DRONE_BASE_SPEED * speed_mult * random.uniform(0.85, 1.2)
        self.radius = DRONE_HIT_RADIUS
        self.alive = True
        self.spawn_time = time.time()
        self.laser_lock = 0.0
        self.hp = 1

    def update(self, dt):
        dx = self.core[0] - self.x
        dy = self.core[1] - self.y
        dist = math.hypot(dx, dy) or 1
        self.x += dx / dist * self.speed * dt
        self.y += dy / dist * self.speed * dt
        return dist

    def draw(self, img, t):
        cx, cy = int(self.x), int(self.y)
        pulse = int(3 * math.sin(t * 6 + self.spawn_time))
        color = Colors.RED if self.laser_lock < 0.05 else Colors.HOT_ORANGE
        cv2.circle(img, (cx, cy), self.radius + pulse, color, 2, cv2.LINE_AA)
        cv2.circle(img, (cx, cy), 4, color, -1)
        cv2.line(img, (cx - 26, cy), (cx + 26, cy), color, 1)
        cv2.line(img, (cx, cy - 26), (cx, cy + 26), color, 1)

        if self.laser_lock > 0.02:
            end_angle = int(360 * self.laser_lock)
            cv2.ellipse(img, (cx, cy), (self.radius + 12, self.radius + 12), -90, 0, end_angle,
                        Colors.CYAN, 3, cv2.LINE_AA)


class GameMode:
    def __init__(self, frame_w, frame_h):
        self.w, self.h = frame_w, frame_h
        self.core = (frame_w // 2, frame_h // 2)

        self.active = False
        self.game_over = False
        self.drones = []
        self.score = 0
        self.kills = 0
        self.combo = 0
        self.last_kill_time = 0
        self.health = CORE_HEALTH_MAX

        self.wave = 0
        self.wave_speed_mult = 1.0
        self.next_wave_time = 0
        self._spawn_queue = 0

        self.leaderboard = Leaderboard()
        self.last_rank = None
        self.last_is_high_score = False
        self._submitted_this_run = False

    # ------------------------------------------------------------------ #
    def start(self):
        self.active = True
        self.game_over = False
        self.score = 0
        self.kills = 0
        self.combo = 0
        self.health = CORE_HEALTH_MAX
        self.drones = []
        self.wave = 0
        self._submitted_this_run = False
        self.last_rank = None
        self.last_is_high_score = False
        self._start_next_wave()

    def stop(self):
        self.active = False
        self.drones = []

    def _start_next_wave(self):
        self.wave += 1
        self.wave_speed_mult = 1.0 + (self.wave - 1) * 0.12
        self._spawn_queue = 3 + self.wave

    # ------------------------------------------------------------------ #
    def update(self, dt):
        if not self.active or self.game_over:
            return

        if self._spawn_queue > 0 and random.random() < dt * 1.5:
            self.drones.append(Drone(self.w, self.h, self.core, self.wave_speed_mult))
            self._spawn_queue -= 1

        breached = []
        for d in self.drones:
            dist_to_core = d.update(dt)
            if dist_to_core < 35:
                breached.append(d)
            d.laser_lock = max(0.0, d.laser_lock - dt * 0.8)

        for d in breached:
            self.drones.remove(d)
            self.health = clamp(self.health - 12, 0, CORE_HEALTH_MAX)
            self.combo = 0
            if self.health <= 0:
                self.game_over = True
                self.active = False
                if not self._submitted_this_run:
                    self.last_rank, self.last_is_high_score = self.leaderboard.submit(
                        self.score, self.wave, self.kills
                    )
                    self._submitted_this_run = True

        if not self.drones and self._spawn_queue == 0:
            if self.next_wave_time == 0:
                self.next_wave_time = time.time() + 1.6
            elif time.time() >= self.next_wave_time:
                self.next_wave_time = 0
                self._start_next_wave()

    # ------------------------------------------------------------------ #
    def _register_kill(self, drone, points=100):
        if drone in self.drones:
            self.drones.remove(drone)
        now = time.time()
        self.combo = self.combo + 1 if now - self.last_kill_time < 1.5 else 1
        self.last_kill_time = now
        self.kills += 1
        self.score += points * max(self.combo, 1)

    def register_laser_aim(self, tip, direction, max_range=900):
        """Call every frame the INDEX_POINT gesture is active. Ray from `tip`
        along unit `direction`; the nearest drone within a small threshold
        gets lock progress. Returns hit drone id or None."""
        if not self.active or self.game_over:
            return None
        best, best_dist = None, 40
        for d in self.drones:
            to_drone = (d.x - tip[0], d.y - tip[1])
            proj = to_drone[0] * direction[0] + to_drone[1] * direction[1]
            if proj < 0 or proj > max_range:
                continue
            closest = (tip[0] + direction[0] * proj, tip[1] + direction[1] * proj)
            perp_dist = distance((d.x, d.y), closest)
            if perp_dist < best_dist:
                best_dist = perp_dist
                best = d

        if best:
            dt = 1 / 60
            best.laser_lock = clamp(best.laser_lock + dt / LASER_LOCK_TIME, 0, 1)
            if best.laser_lock >= 1.0:
                self._register_kill(best, points=150)
                return best.id
        return None

    def register_aoe(self, center, radius=140, points=100):
        """Repulsor blast / unibeam — instakill everything in radius."""
        if not self.active or self.game_over:
            return 0
        hit = [d for d in self.drones if distance((d.x, d.y), center) < radius]
        for d in hit:
            self._register_kill(d, points=points)
        return len(hit)

    def register_missile_kill(self, target, radius=60):
        if not self.active or self.game_over:
            return 0
        hit = [d for d in self.drones if distance((d.x, d.y), target) < radius]
        for d in hit:
            self._register_kill(d, points=200)
        return len(hit)

    # ------------------------------------------------------------------ #
    def draw(self, img, t):
        if not self.active and not self.game_over:
            return img

        pulse = int(4 * math.sin(t * 3))
        draw_glow_circle(img, self.core, 14 + pulse, Colors.ARC_BLUE, intensity=0.4)
        cv2.circle(img, self.core, 30, Colors.CYAN, 1, cv2.LINE_AA)

        for d in self.drones:
            d.draw(img, t)

        glass_panel(img, self.w // 2 - 160, 60, 320, 90, color=Colors.HOT_ORANGE)
        draw_text(img, f"WAVE {self.wave}", (self.w // 2 - 145, 82), 0.55, Colors.GOLD, 1)
        draw_text(img, f"SCORE {self.score}   COMBO x{self.combo}", (self.w // 2 - 145, 105),
                  0.5, Colors.WHITE, 1)
        draw_text(img, f"BEST {self.leaderboard.best_score()}", (self.w // 2 + 70, 82), 0.45,
                  Colors.CYAN, 1)

        bar_x, bar_y, bar_w, bar_h = self.w // 2 - 145, 118, 290, 16
        cv2.rectangle(img, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), Colors.WHITE, 1)
        fill = int(bar_w * self.health / CORE_HEALTH_MAX)
        color = Colors.GREEN if self.health > 40 else Colors.RED
        cv2.rectangle(img, (bar_x, bar_y), (bar_x + fill, bar_y + bar_h), color, -1)
        draw_text(img, f"REACTOR {int(self.health)}%", (bar_x + bar_w + 8, bar_y + 13), 0.4, Colors.WHITE, 1)

        if self.game_over:
            overlay = img.copy()
            cv2.rectangle(overlay, (0, 0), (self.w, self.h), (0, 0, 0), -1)
            cv2.addWeighted(overlay, 0.6, img, 0.4, 0, img)
            cx, cy = self.w // 2, self.h // 2
            draw_text(img, "REACTOR BREACHED", (cx - 160, cy - 90), 1.0, Colors.RED, 2)
            draw_text(img, f"FINAL SCORE: {self.score}   WAVE REACHED: {self.wave}",
                      (cx - 200, cy - 50), 0.6, Colors.WHITE, 1)

            if self.last_is_high_score:
                draw_text(img, "NEW HIGH SCORE!", (cx - 110, cy - 20), 0.7, Colors.GOLD, 2)
            elif self.last_rank:
                draw_text(img, f"RANK #{self.last_rank} ON THE LEADERBOARD", (cx - 150, cy - 20),
                          0.55, Colors.CYAN, 1)

            draw_text(img, "TOP RUNS", (cx - 60, cy + 15), 0.55, Colors.GOLD, 1)
            for i, entry in enumerate(self.leaderboard.top(5)):
                y = cy + 42 + i * 24
                line = f"{i+1}.  {entry['score']:>6}  pts   WAVE {entry['wave']:<3}  KILLS {entry['kills']}"
                color = Colors.GOLD if entry["score"] == self.score and self.last_is_high_score else Colors.WHITE
                draw_text(img, line, (cx - 190, y), 0.48, color, 1)

            draw_text(img, "SHOW A FIST TO RESTART", (cx - 150, cy + 42 + 5 * 24 + 25), 0.55, Colors.CYAN, 1)

        return img
