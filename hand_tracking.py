"""
hand_tracking.py
Wraps MediaPipe Hands and turns its raw landmark output into the rich,
game-ready features Iron Vision needs: palm center, fingertip positions,
per-finger angles/extension, rotation, pinch distance, palm direction,
and movement speed (via simple frame-to-frame delta).
"""

import time
import math
import cv2
import mediapipe as mp
import numpy as np

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils

FINGER_TIPS = [4, 8, 12, 16, 20]
FINGER_PIPS = [3, 6, 10, 14, 18]
FINGER_MCPS = [1, 5, 9, 13, 17]
FINGER_NAMES = ["thumb", "index", "middle", "ring", "pinky"]


class Hand:
    """A single processed hand: landmarks + derived features."""

    def __init__(self, landmarks_px, handedness, frame_w, frame_h):
        self.landmarks = landmarks_px             # list[(x, y, z)] in pixel space
        self.handedness = handedness               # "Left" / "Right"
        self.frame_w = frame_w
        self.frame_h = frame_h

        self.palm_center = self._compute_palm_center()
        self.finger_states = self._compute_finger_states()   # bool extended, per finger
        self.finger_tips = {name: landmarks_px[FINGER_TIPS[i]] for i, name in enumerate(FINGER_NAMES)}
        self.pinch_distance = self._dist(landmarks_px[4], landmarks_px[8])
        self.rotation = self._compute_rotation()
        self.palm_direction = self._compute_palm_direction()
        self.extended_count = sum(self.finger_states.values())

        self.speed = 0.0        # filled in by HandTracker (needs history)

    def _dist(self, a, b):
        return math.hypot(a[0] - b[0], a[1] - b[1])

    def _compute_palm_center(self):
        idxs = [0, 5, 9, 13, 17]
        xs = [self.landmarks[i][0] for i in idxs]
        ys = [self.landmarks[i][1] for i in idxs]
        return (int(sum(xs) / len(xs)), int(sum(ys) / len(ys)))

    def _compute_finger_states(self):
        """Extended vs. curled, per finger, tolerant of hand rotation."""
        states = {}
        wrist = self.landmarks[0]

        # Thumb: compare tip distance from pinky-MCP vs IP joint distance (works across rotation)
        thumb_tip = self.landmarks[4]
        thumb_ip = self.landmarks[3]
        pinky_mcp = self.landmarks[17]
        states["thumb"] = self._dist(thumb_tip, pinky_mcp) > self._dist(thumb_ip, pinky_mcp) * 1.05

        for i, name in enumerate(FINGER_NAMES[1:], start=1):
            tip = self.landmarks[FINGER_TIPS[i]]
            pip = self.landmarks[FINGER_PIPS[i]]
            mcp = self.landmarks[FINGER_MCPS[i]]
            # Extended if tip is further from wrist than the pip joint
            states[name] = self._dist(tip, wrist) > self._dist(pip, wrist) > self._dist(mcp, wrist)
        return states

    def _compute_rotation(self):
        """Rough wrist rotation angle in degrees, using wrist->middle_mcp vector."""
        wrist = self.landmarks[0]
        middle_mcp = self.landmarks[9]
        return math.degrees(math.atan2(middle_mcp[1] - wrist[1], middle_mcp[0] - wrist[0]))

    def _compute_palm_direction(self):
        """Approximate palm normal direction using cross product of two edge vectors (z-based)."""
        wrist = np.array(self.landmarks[0])
        index_mcp = np.array(self.landmarks[5])
        pinky_mcp = np.array(self.landmarks[17])
        v1 = index_mcp - wrist
        v2 = pinky_mcp - wrist
        normal = np.cross(v1, v2)
        norm = np.linalg.norm(normal)
        if norm == 0:
            return (0, 0, 1)
        return tuple((normal / norm).tolist())

    def finger_angle(self, finger_name):
        """Angle (degrees) between the finger's proximal and distal segments — a bend measure."""
        i = FINGER_NAMES.index(finger_name)
        tip = np.array(self.landmarks[FINGER_TIPS[i]])
        pip = np.array(self.landmarks[FINGER_PIPS[i]])
        mcp = np.array(self.landmarks[FINGER_MCPS[i]])
        v1 = pip - mcp
        v2 = tip - pip
        cos_a = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6)
        return math.degrees(math.acos(np.clip(cos_a, -1.0, 1.0)))


class HandTracker:
    """High-level tracker: feed it frames, get back a list of Hand objects."""

    def __init__(self, max_hands=2, detection_conf=0.7, tracking_conf=0.6):
        self.hands_model = mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=max_hands,
            min_detection_confidence=detection_conf,
            min_tracking_confidence=tracking_conf,
        )
        self._last_centers = {}   # handedness -> (pos, timestamp)

    def process(self, frame_bgr):
        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self.hands_model.process(rgb)

        hands_out = []
        if results.multi_hand_landmarks:
            for lm_set, handed in zip(results.multi_hand_landmarks, results.multi_handedness):
                pts = [(int(l.x * w), int(l.y * h), l.z) for l in lm_set.landmark]
                label = handed.classification[0].label  # "Left"/"Right" (mirrored, since selfie view)
                hand = Hand(pts, label, w, h)

                # movement speed via previous frame center
                now = time.time()
                prev = self._last_centers.get(label)
                if prev:
                    prev_pos, prev_t = prev
                    dt = max(now - prev_t, 1e-3)
                    hand.speed = math.hypot(
                        hand.palm_center[0] - prev_pos[0], hand.palm_center[1] - prev_pos[1]
                    ) / dt
                self._last_centers[label] = (hand.palm_center, now)

                hands_out.append(hand)
        return hands_out

    def draw_landmarks(self, frame, mp_results_hand_landmarks):
        # kept for optional debug drawing via raw mediapipe results if needed
        mp_draw.draw_landmarks(frame, mp_results_hand_landmarks, mp_hands.HAND_CONNECTIONS)

    def close(self):
        self.hands_model.close()
