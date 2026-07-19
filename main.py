"""
main.py
IRON VISION — Become Iron Man using only hand gestures.

Run:  python main.py
Quit: press ESC or 'q'
Keys: 'g' toggle Game Mode | 's' toggle AI Scanner | 'r' reset suit
"""

import time
import cv2
import numpy as np

from utils import ThreadedCamera, FPSCounter, Colors
from hand_tracking import HandTracker
from gesture_detector import GestureDetector
from hud import HUD, draw_text
from effects import EffectsEngine
from particles.particle_system import ParticleSystem
from sounds.sound_manager import SoundManager
from object_detection import ObjectScanner
from game_mode import GameMode

STATE_HOME = "HOME"
STATE_ACTIVATING = "ACTIVATING"
STATE_ACTIVE = "ACTIVE"

ACTIVATION_DURATION = 2.2


class IronVisionApp:
    def __init__(self, cam_index=0, width=1280, height=720):
        self.cam = ThreadedCamera(cam_index, width, height)
        self.width, self.height = width, height

        self.tracker = HandTracker(max_hands=2)
        self.gestures = GestureDetector()
        self.hud = HUD(width, height)
        self.particles = ParticleSystem()
        self.effects = EffectsEngine(self.particles)
        self.sound = SoundManager()
        self.scanner = ObjectScanner()
        self.game = GameMode(width, height)

        self.fps_counter = FPSCounter()
        self.state = STATE_HOME
        self.activation_start = None

        self.power = 100.0
        self.battery = 100.0
        self.scanner_on = False

        self._prev_wrist_z = {}
        self._last_time = time.time()
        self._voice_said = set()

    # ------------------------------------------------------------------ #
    def _say_once(self, key, line):
        if key not in self._voice_said:
            self._voice_said.add(key)
            self.sound.speak(line)

    # ------------------------------------------------------------------ #
    def handle_home(self, frame, hands, gesture_info):
        self.hud.draw_home_screen(frame, self.hud.elapsed())
        if gesture_info["primary"] == "THUMBS_UP":
            self.state = STATE_ACTIVATING
            self.activation_start = time.time()
            self.sound.play("startup")
        return frame

    def handle_activating(self, frame):
        progress = (time.time() - self.activation_start) / ACTIVATION_DURATION
        self.hud.draw_activation(frame, min(progress, 1.0))
        if progress >= 1.0:
            self.state = STATE_ACTIVE
            self._say_once("activated", "Suit activated. Welcome, Commander.")
        return frame

    # ------------------------------------------------------------------ #
    def handle_active(self, frame, hands, gesture_info, dt):
        t = self.hud.elapsed()
        primary = gesture_info["primary"]
        per_hand = gesture_info["per_hand"]

        # slow power drain + battery so the HUD feels alive
        self.power = max(0, self.power - dt * 0.4)
        self.battery = max(0, self.battery - dt * 0.15)
        if self.power < 15 and "low_power" not in self._voice_said:
            self._say_once("low_power", "Warning. Power low.")

        # ---- Game over -> fist gesture restarts -----------------------
        if self.game.game_over and primary == "CLOSED_FIST":
            self.game.start()
            self.sound.speak("Reactor back online.")

        detections = []
        if self.scanner_on:
            detections = self.scanner.scan(frame)
            self.scanner.draw(frame, detections)

        # ---- Per-hand power resolution -------------------------------
        if len(hands) == 2 and primary == "BOTH_OPEN":
            frame = self.effects.draw_unibeam(frame, hands[0], hands[1], t)
            if self.effects.unibeam_active_since and time.time() - self.effects.unibeam_active_since > 1.2:
                center = ((hands[0].palm_center[0] + hands[1].palm_center[0]) // 2,
                          (hands[0].palm_center[1] + hands[1].palm_center[1]) // 2)
                killed = self.game.register_aoe(center, radius=220, points=250)
                if killed:
                    self.sound.play("explosion")
        else:
            self.effects.reset_unibeam()

            for hand, g in zip(hands, per_hand):
                if g == "OPEN_PALM" and self.effects.repulsor_charge > 0.05:
                    frame = self.effects.fire_repulsor(frame, hand)
                    self.sound.play("repulsor_fire")
                    killed = self.game.register_aoe(hand.palm_center, radius=150, points=100)
                    if killed:
                        self.sound.play("explosion")
                elif g == "OPEN_PALM":
                    frame = self.effects.draw_shield(frame, hand, t)

                elif g == "CLOSED_FIST":
                    self.effects.charge_repulsor(hand, dt)
                    frame = self.effects.draw_repulsor_charge(frame, hand, t)

                elif g == "INDEX_POINT":
                    frame = self.effects.draw_laser(frame, hand)
                    tip = hand.finger_tips["index"][:2]
                    pip = hand.landmarks[6][:2]
                    dx, dy = tip[0] - pip[0], tip[1] - pip[1]
                    length = (dx ** 2 + dy ** 2) ** 0.5 or 1
                    direction = (dx / length, dy / length)
                    killed_id = self.game.register_laser_aim(tip, direction)
                    if killed_id:
                        self.sound.play("explosion")

                elif g == "PINCH":
                    center, energy = self.effects.update_pinch(hand)
                    frame = self.effects.draw_pinch_ball(frame, center, energy)

                elif g == "VICTORY":
                    target = self.game.core if self.game.active else (self.width // 2, self.height // 2)
                    frame = self.effects.draw_target_lock(frame, target, t)
                    self.effects.launch_missiles(hand, target)
                    self.sound.play("missile")

        # missiles resolve against the game's target on impact
        self._prev_missile_count = len(self.effects.missiles)
        self.effects.update_missiles(frame, dt)
        if len(self.effects.missiles) < self._prev_missile_count:
            killed = self.game.register_missile_kill(self.game.core, radius=70)
            if killed:
                self.sound.play("explosion")

        self.game.update(dt)
        self.game.draw(frame, t)
        if not self.game.active and not self.game.game_over:
            draw_text(frame, f"PRESS 'G' TO START DRONE DEFENSE  (BEST: {self.game.leaderboard.best_score()})",
                      (self.width // 2 - 260, 40), 0.55, Colors.GOLD, 1)

        stats = {
            "power": self.power,
            "fps": self.fps_counter.fps,
            "gesture": primary,
            "ai_status": "SCANNING" if self.scanner_on else "ONLINE",
            "weapon": "REPULSOR",
            "temp": 36 + int(self.effects.repulsor_charge * 12),
            "threat": "HIGH" if self.game.active and self.game.drones else "LOW",
            "battery": int(self.battery),
            "heart_rate": 72 + int(self.effects.repulsor_charge * 30),
            "hands_count": len(hands),
        }
        self.hud.draw_main_hud(frame, stats)
        return frame

    # ------------------------------------------------------------------ #
    def run(self):
        cv2.namedWindow("IRON VISION", cv2.WINDOW_NORMAL)
        while True:
            ret, frame = self.cam.read()
            if not ret or frame is None:
                continue
            frame = cv2.flip(frame, 1)
            frame = cv2.resize(frame, (self.width, self.height))

            now = time.time()
            dt = now - self._last_time
            self._last_time = now
            self.fps_counter.tick()

            hands = self.tracker.process(frame)
            gesture_info = self.gestures.detect(hands)

            self.particles.update(dt)

            if self.state == STATE_HOME:
                frame = self.handle_home(frame, hands, gesture_info)
            elif self.state == STATE_ACTIVATING:
                frame = self.handle_activating(frame)
            elif self.state == STATE_ACTIVE:
                frame = self.handle_active(frame, hands, gesture_info, dt)

            self.particles.draw(frame)

            # screen shake: small translate of the whole frame
            dx, dy = self.effects.frame_offset()
            if dx or dy:
                shift_matrix = np.float32([[1, 0, dx], [0, 1, dy]])
                frame = cv2.warpAffine(frame, shift_matrix, (self.width, self.height),
                                        borderMode=cv2.BORDER_REFLECT)

            cv2.imshow("IRON VISION", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q")):
                break
            elif key == ord("g"):
                if self.state != STATE_ACTIVE:
                    self._say_once("game_needs_suit", "Activate the suit first.")
                elif self.game.active:
                    self.game.stop()
                else:
                    self.game.start()
            elif key == ord("s"):
                self.scanner_on = not self.scanner_on
            elif key == ord("r"):
                self.state = STATE_HOME
                self.power = 100.0
                self._voice_said.clear()

        self.tracker.close()
        self.cam.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    app = IronVisionApp()
    app.run()
