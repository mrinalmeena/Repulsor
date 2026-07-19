"""
gesture_detector.py
Turns processed Hand objects (from hand_tracking.py) into named gestures,
including simple temporal gestures like swipes that need a short history.
"""

import time
from collections import deque


class GestureDetector:
    def __init__(self, history_len=12):
        self.history = deque(maxlen=history_len)   # (timestamp, hands snapshot)
        self.last_gesture = "NONE"
        self.last_swipe_time = 0

    # ------------------------------------------------------------------ #
    # Single-hand static gestures
    # ------------------------------------------------------------------ #
    def classify_single(self, hand):
        f = hand.finger_states

        if f["thumb"] and not any(f[n] for n in ("index", "middle", "ring", "pinky")):
            # distinguish thumbs up / down by tip vs wrist Y
            if hand.finger_tips["thumb"][1] < hand.palm_center[1] - 20:
                return "THUMBS_UP"
            elif hand.finger_tips["thumb"][1] > hand.palm_center[1] + 20:
                return "THUMBS_DOWN"

        if all(f.values()):
            return "OPEN_PALM"

        if not any(f.values()):
            return "CLOSED_FIST"

        if f["index"] and f["middle"] and not f["ring"] and not f["pinky"]:
            return "VICTORY"

        if f["index"] and not any(f[n] for n in ("middle", "ring", "pinky")):
            return "INDEX_POINT"

        if f["index"] and f["pinky"] and not f["middle"] and not f["ring"]:
            return "ROCK"

        if f["thumb"] and f["pinky"] and not f["index"] and not f["middle"] and not f["ring"]:
            return "CALL_ME"

        # Pinch: thumb+index close, other fingers curled
        if hand.pinch_distance < 45 and not f["middle"] and not f["ring"] and not f["pinky"]:
            return "PINCH"

        return "UNKNOWN"

    # ------------------------------------------------------------------ #
    # Two-hand gestures
    # ------------------------------------------------------------------ #
    def classify_two(self, hand_a, hand_b):
        ga, gb = self.classify_single(hand_a), self.classify_single(hand_b)
        if ga == "OPEN_PALM" and gb == "OPEN_PALM":
            return "BOTH_OPEN"
        return None

    # ------------------------------------------------------------------ #
    # Temporal gestures (swipe, push, pull) — needs recent history
    # ------------------------------------------------------------------ #
    def update_history(self, hands):
        self.history.append((time.time(), [h.palm_center for h in hands]))

    def detect_swipe(self, hand):
        """Look back over history for a fast, mostly-horizontal movement."""
        if len(self.history) < 4:
            return None
        now_t, _ = self.history[-1]
        # find a sample ~0.25s ago
        ref = None
        for t, centers in reversed(self.history):
            if now_t - t >= 0.18 and centers:
                ref = centers[0]
                break
        if ref is None or not self.history[-1][1]:
            return None
        cur = self.history[-1][1][0]
        dx = cur[0] - ref[0]
        dy = cur[1] - ref[1]
        if abs(dx) > 120 and abs(dx) > abs(dy) * 1.8:
            if time.time() - self.last_swipe_time < 0.5:
                return None
            self.last_swipe_time = time.time()
            return "SWIPE_RIGHT" if dx > 0 else "SWIPE_LEFT"
        return None

    def detect_push_pull(self, hand, prev_z):
        """Push forward / pull back using wrist z (relative depth from MediaPipe)."""
        if prev_z is None:
            return None
        wrist_z = hand.landmarks[0][2]
        dz = wrist_z - prev_z
        if dz < -0.06:
            return "PUSH_FORWARD"
        if dz > 0.06:
            return "PULL_BACK"
        return None

    # ------------------------------------------------------------------ #
    # Main entry point
    # ------------------------------------------------------------------ #
    def detect(self, hands):
        """
        hands: list[Hand]
        Returns a dict: {
            "primary": gesture_name,
            "per_hand": [gesture_name, ...],
            "swipe": name or None,
        }
        """
        self.update_history(hands)

        if not hands:
            self.last_gesture = "NONE"
            return {"primary": "NONE", "per_hand": [], "swipe": None}

        per_hand = [self.classify_single(h) for h in hands]

        primary = per_hand[0]
        if len(hands) == 2:
            two_hand = self.classify_two(hands[0], hands[1])
            if two_hand:
                primary = two_hand

        swipe = self.detect_swipe(hands[0]) if hands else None

        self.last_gesture = primary
        return {"primary": primary, "per_hand": per_hand, "swipe": swipe}
