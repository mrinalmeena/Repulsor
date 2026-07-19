"""
hud.py
Everything that draws the Iron Man style heads-up display: the home
screen, the suit-activation sequence, and the always-on HUD (power,
FPS, gesture name, compass, radar, crosshair, glass panels).
"""

import time
import math
import cv2
import numpy as np

from utils import Colors, lerp, clamp, draw_glow_circle

FONT = cv2.FONT_HERSHEY_SIMPLEX
FONT_THIN = cv2.FONT_HERSHEY_DUPLEX


def glass_panel(img, x, y, w, h, color=Colors.CYAN, alpha=0.18, border=True):
    overlay = img.copy()
    cv2.rectangle(overlay, (x, y), (x + w, y + h), (20, 20, 20), -1)
    cv2.addWeighted(overlay, alpha + 0.35, img, 1 - (alpha + 0.35), 0, img)
    overlay2 = img.copy()
    cv2.rectangle(overlay2, (x, y), (x + w, y + h), color, -1)
    cv2.addWeighted(overlay2, alpha * 0.3, img, 1 - alpha * 0.3, 0, img)
    if border:
        cv2.rectangle(img, (x, y), (x + w, y + h), color, 1, cv2.LINE_AA)
        # corner ticks for a sci-fi look
        tick = 10
        for cx, cy, dx, dy in [(x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)]:
            cv2.line(img, (cx, cy), (cx + dx * tick, cy), color, 2)
            cv2.line(img, (cx, cy), (cx, cy + dy * tick), color, 2)
    return img


def draw_text(img, text, pos, scale=0.55, color=Colors.CYAN, thickness=1, font=FONT):
    cv2.putText(img, text, pos, font, scale, (0, 0, 0), thickness + 2, cv2.LINE_AA)
    cv2.putText(img, text, pos, font, scale, color, thickness, cv2.LINE_AA)
    return img


def draw_rotating_ring(img, center, radius, angle_deg, color=Colors.CYAN, thickness=2,
                        arc_len=270, gap_deg=90):
    start = angle_deg
    end = angle_deg + arc_len
    cv2.ellipse(img, center, (radius, radius), 0, start, end, color, thickness, cv2.LINE_AA)
    return img


def draw_hexagon(img, center, radius, color, thickness=2, rotation=0):
    pts = []
    for i in range(6):
        a = math.radians(60 * i + rotation)
        pts.append((int(center[0] + radius * math.cos(a)), int(center[1] + radius * math.sin(a))))
    pts = np.array(pts, np.int32)
    cv2.polylines(img, [pts], True, color, thickness, cv2.LINE_AA)
    return img


class HUD:
    def __init__(self, frame_w, frame_h):
        self.w, self.h = frame_w, frame_h
        self.start_time = time.time()
        self.suit_activated = False
        self.activation_progress = 0.0   # 0..1 during boot animation
        self.compass_heading = 0.0

    # ------------------------------------------------------------------ #
    def elapsed(self):
        return time.time() - self.start_time

    # ------------------------------------------------------------------ #
    # HOME SCREEN
    # ------------------------------------------------------------------ #
    def draw_home_screen(self, img, t):
        overlay = img.copy()
        cv2.rectangle(overlay, (0, 0), (self.w, self.h), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.45, img, 0.55, 0, img)

        cx, cy = self.w // 2, self.h // 2 - 40

        # rotating rings behind title
        draw_rotating_ring(img, (cx, cy), 160, (t * 60) % 360, Colors.CYAN, 2)
        draw_rotating_ring(img, (cx, cy), 190, (-t * 40) % 360, Colors.ARC_BLUE, 1, arc_len=180)
        draw_hexagon(img, (cx, cy), 130, Colors.CYAN, 1, rotation=t * 20)

        draw_glow_circle(img, (cx, cy), 8, Colors.CYAN, intensity=0.5)

        title = "IRON VISION"
        (tw, th), _ = cv2.getTextSize(title, FONT, 2.0, 4)
        draw_text(img, title, (cx - tw // 2, cy + 8), 2.0, Colors.CYAN, 4)

        sub = "POWERED BY COMPUTER VISION"
        (sw, sh), _ = cv2.getTextSize(sub, FONT, 0.6, 1)
        draw_text(img, sub, (cx - sw // 2, cy + 45), 0.6, Colors.WHITE, 1)

        pulse = (math.sin(t * 3) + 1) / 2
        prompt = "RAISE THUMB UP TO ACTIVATE SUIT"
        (pw, ph), _ = cv2.getTextSize(prompt, FONT, 0.7, 2)
        color = tuple(int(c * (0.5 + 0.5 * pulse)) for c in Colors.HOT_ORANGE)
        draw_text(img, prompt, (cx - pw // 2, self.h - 60), 0.7, color, 2)

        # scanning line
        scan_y = int((math.sin(t * 1.2) * 0.5 + 0.5) * self.h)
        cv2.line(img, (0, scan_y), (self.w, scan_y), Colors.CYAN, 1, cv2.LINE_AA)

        # floating particles (cheap decorative dots)
        for i in range(30):
            px = int((math.sin(t * 0.5 + i) * 0.5 + 0.5) * self.w)
            py = int((i * 37 + t * 30) % self.h)
            cv2.circle(img, (px, py), 1, Colors.CYAN, -1)

        return img

    # ------------------------------------------------------------------ #
    # SUIT ACTIVATION SEQUENCE
    # ------------------------------------------------------------------ #
    def draw_activation(self, img, progress):
        """progress: 0..1"""
        cx, cy = self.w // 2, self.h // 2
        overlay = img.copy()
        cv2.rectangle(overlay, (0, 0), (self.w, self.h), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.5, img, 0.5, 0, img)

        radius = int(lerp(20, 260, min(progress * 1.4, 1.0)))
        draw_glow_circle(img, (cx, cy), int(20 + 40 * progress), Colors.CYAN, intensity=0.6)
        cv2.circle(img, (cx, cy), radius, Colors.ARC_BLUE, 2, cv2.LINE_AA)
        draw_rotating_ring(img, (cx, cy), radius + 20, progress * 720 % 360, Colors.CYAN, 2)

        lines = ["IDENTITY VERIFIED", "POWER CORE ONLINE", "SUIT ACTIVATED", "WELCOME COMMANDER"]
        shown = int(progress * len(lines) * 1.3)
        for i, line in enumerate(lines[:shown]):
            y = cy + 140 + i * 30
            draw_text(img, line, (cx - 120, y), 0.65, Colors.GREEN, 2)

        return img

    # ------------------------------------------------------------------ #
    # MAIN HUD (always-on overlay once suit is active)
    # ------------------------------------------------------------------ #
    def draw_main_hud(self, img, stats):
        """
        stats: dict with keys -> power, fps, gesture, ai_status, weapon,
               temp, heart_rate, threat, battery, hands_count
        """
        t = self.elapsed()
        w, h = self.w, self.h

        # ---- Top-left: system status panel -----------------------------
        glass_panel(img, 15, 15, 260, 130)
        draw_text(img, "IRON VISION OS", (28, 40), 0.55, Colors.CYAN, 1)
        draw_text(img, f"FPS: {stats.get('fps', 0):.0f}", (28, 65), 0.5, Colors.WHITE, 1)
        draw_text(img, f"GESTURE: {stats.get('gesture', 'NONE')}", (28, 88), 0.5, Colors.GOLD, 1)
        draw_text(img, f"AI STATUS: {stats.get('ai_status', 'ONLINE')}", (28, 111), 0.5, Colors.GREEN, 1)
        draw_text(img, f"HANDS: {stats.get('hands_count', 0)}", (28, 132), 0.45, Colors.WHITE, 1)

        # ---- Top-right: threat / weapon panel ---------------------------
        glass_panel(img, w - 275, 15, 260, 130, color=Colors.HOT_ORANGE)
        draw_text(img, "COMBAT SYSTEMS", (w - 262, 40), 0.55, Colors.HOT_ORANGE, 1)
        draw_text(img, f"WEAPON: {stats.get('weapon', 'REPULSOR')}", (w - 262, 65), 0.5, Colors.WHITE, 1)
        draw_text(img, f"THREAT LEVEL: {stats.get('threat', 'LOW')}", (w - 262, 88), 0.5, Colors.RED, 1)
        draw_text(img, f"TEMP: {stats.get('temp', 36)} C", (w - 262, 111), 0.5, Colors.WHITE, 1)
        clock_str = time.strftime("%H:%M:%S")
        draw_text(img, clock_str, (w - 262, 132), 0.45, Colors.CYAN, 1)

        # ---- Bottom-left: power meter -----------------------------------
        power = clamp(stats.get("power", 0), 0, 100)
        bar_x, bar_y, bar_w, bar_h = 30, h - 70, 220, 22
        glass_panel(img, bar_x - 10, bar_y - 25, bar_w + 20, bar_h + 40, color=Colors.ARC_BLUE)
        draw_text(img, f"POWER CORE {int(power)}%", (bar_x, bar_y - 8), 0.5, Colors.ARC_BLUE, 1)
        cv2.rectangle(img, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), Colors.WHITE, 1)
        fill_w = int(bar_w * power / 100)
        bar_color = Colors.GREEN if power > 40 else Colors.RED
        cv2.rectangle(img, (bar_x, bar_y), (bar_x + fill_w, bar_y + bar_h), bar_color, -1)

        # ---- Bottom-right: battery + heart reactor -----------------------
        glass_panel(img, w - 250, h - 95, 235, 65, color=Colors.CYAN)
        draw_text(img, f"BATTERY: {stats.get('battery', 100)}%", (w - 238, h - 70), 0.5, Colors.WHITE, 1)
        hr = stats.get("heart_rate", 72)
        pulse = int((math.sin(t * 4) + 1) / 2 * 8)
        draw_text(img, f"REACTOR: {hr} bpm", (w - 238, h - 48), 0.5, Colors.RED, 1)
        cv2.circle(img, (w - 30, h - 55), 5 + pulse // 3, Colors.RED, -1)

        # ---- Center crosshair ---------------------------------------------
        cx, cy = w // 2, h // 2
        cv2.line(img, (cx - 15, cy), (cx - 5, cy), Colors.CYAN, 1)
        cv2.line(img, (cx + 5, cy), (cx + 15, cy), Colors.CYAN, 1)
        cv2.line(img, (cx, cy - 15), (cx, cy - 5), Colors.CYAN, 1)
        cv2.line(img, (cx, cy + 5), (cx, cy + 15), Colors.CYAN, 1)
        cv2.circle(img, (cx, cy), 22, Colors.CYAN, 1, cv2.LINE_AA)

        # ---- Compass (top center) ------------------------------------------
        self.compass_heading = (self.compass_heading + 0.2) % 360
        comp_cx, comp_y = w // 2, 35
        comp_w = 220
        cv2.rectangle(img, (comp_cx - comp_w // 2, comp_y - 12), (comp_cx + comp_w // 2, comp_y + 12),
                      (30, 30, 30), -1)
        cv2.rectangle(img, (comp_cx - comp_w // 2, comp_y - 12), (comp_cx + comp_w // 2, comp_y + 12),
                      Colors.CYAN, 1)
        dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
        for i, d in enumerate(dirs):
            ang = i * 45 - self.compass_heading
            x = int(comp_cx + ang * 1.2)
            if comp_cx - comp_w // 2 < x < comp_cx + comp_w // 2:
                draw_text(img, d, (x - 5, comp_y + 5), 0.4, Colors.CYAN, 1)
        cv2.line(img, (comp_cx, comp_y - 12), (comp_cx, comp_y + 12), Colors.HOT_ORANGE, 1)

        # ---- Mini radar (bottom center) -------------------------------------
        rad_cx, rad_cy, rad_r = w // 2, h - 90, 45
        cv2.circle(img, (rad_cx, rad_cy), rad_r, Colors.CYAN, 1, cv2.LINE_AA)
        cv2.circle(img, (rad_cx, rad_cy), rad_r * 2 // 3, Colors.CYAN, 1, cv2.LINE_AA)
        sweep_ang = (t * 90) % 360
        ex = int(rad_cx + rad_r * math.cos(math.radians(sweep_ang)))
        ey = int(rad_cy + rad_r * math.sin(math.radians(sweep_ang)))
        cv2.line(img, (rad_cx, rad_cy), (ex, ey), Colors.GREEN, 1, cv2.LINE_AA)

        return img
