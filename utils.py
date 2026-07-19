"""
utils.py
Small shared helpers used across the whole project: vector math, color
lerps, FPS counting, and a tiny threaded camera reader so capture never
blocks the render loop.
"""

import time
import math
import threading
import cv2
import numpy as np


# --------------------------------------------------------------------------- #
# Colors (BGR, because OpenCV)
# --------------------------------------------------------------------------- #
class Colors:
    CYAN = (255, 255, 0)
    ARC_BLUE = (255, 191, 0)
    ELECTRIC_BLUE = (255, 144, 30)
    REPULSOR_BLUE = (255, 208, 90)
    RED = (0, 0, 255)
    HOT_ORANGE = (0, 140, 255)
    GOLD = (0, 191, 255)
    WHITE = (255, 255, 255)
    DARK_PANEL = (40, 20, 0)
    GREEN = (100, 255, 120)


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return tuple(int(lerp(c1[i], c2[i], t)) for i in range(3))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def distance(p1, p2):
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1])


def angle_between(p1, p2):
    """Angle in degrees between two points, screen space."""
    return math.degrees(math.atan2(p2[1] - p1[1], p2[0] - p1[0]))


# --------------------------------------------------------------------------- #
# FPS counter
# --------------------------------------------------------------------------- #
class FPSCounter:
    def __init__(self, smoothing=0.9):
        self.smoothing = smoothing
        self.fps = 0.0
        self._last = time.time()

    def tick(self):
        now = time.time()
        dt = now - self._last
        self._last = now
        if dt > 0:
            instant = 1.0 / dt
            self.fps = self.fps * self.smoothing + instant * (1 - self.smoothing)
        return self.fps


# --------------------------------------------------------------------------- #
# Threaded camera capture — keeps frame grabbing off the main render thread
# --------------------------------------------------------------------------- #
class ThreadedCamera:
    def __init__(self, src=0, width=1280, height=720):
        self.cap = cv2.VideoCapture(src, cv2.CAP_DSHOW if cv2.os.name == "nt" else 0) \
            if hasattr(cv2, "os") else cv2.VideoCapture(src)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        self.ret, self.frame = self.cap.read()
        self.running = True
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self._update, daemon=True)
        self.thread.start()

    def _update(self):
        while self.running:
            ret, frame = self.cap.read()
            if ret:
                with self.lock:
                    self.ret, self.frame = ret, frame

    def read(self):
        with self.lock:
            return self.ret, self.frame.copy() if self.frame is not None else None

    def isOpened(self):
        return self.cap.isOpened()

    def release(self):
        self.running = False
        self.thread.join(timeout=1)
        self.cap.release()


def overlay_transparent(bg, fg, x, y):
    """Alpha-blend an RGBA image `fg` onto `bg` at (x, y)."""
    h, w = fg.shape[:2]
    bh, bw = bg.shape[:2]
    if x >= bw or y >= bh or x + w <= 0 or y + h <= 0:
        return bg

    x1, y1 = max(x, 0), max(y, 0)
    x2, y2 = min(x + w, bw), min(y + h, bh)
    fx1, fy1 = x1 - x, y1 - y
    fx2, fy2 = fx1 + (x2 - x1), fy1 + (y2 - y1)

    alpha = fg[fy1:fy2, fx1:fx2, 3:4] / 255.0
    bg[y1:y2, x1:x2] = bg[y1:y2, x1:x2] * (1 - alpha) + fg[fy1:fy2, fx1:fx2, :3] * alpha
    return bg


def draw_glow_circle(img, center, radius, color, intensity=0.5, layers=4):
    """Cheap glow: draw several additive translucent circles of shrinking radius."""
    overlay = img.copy()
    for i in range(layers, 0, -1):
        r = int(radius * (1 + i * 0.35))
        alpha = intensity / (i + 1)
        cv2.circle(overlay, center, r, color, -1, lineType=cv2.LINE_AA)
        img[:] = cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0)
    cv2.circle(img, center, radius, color, -1, lineType=cv2.LINE_AA)
    return img
