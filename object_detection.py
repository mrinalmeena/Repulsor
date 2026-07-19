"""
object_detection.py
"AI Scanner" mode — triggered by an open-palm (five fingers) gesture.
Uses YOLOv8 (ultralytics) if installed; otherwise degrades gracefully
and tells the HUD the scanner is offline instead of crashing.
"""

import cv2
from utils import Colors
from hud import draw_text

try:
    from ultralytics import YOLO
    _YOLO_OK = True
except ImportError:
    _YOLO_OK = False

TARGET_CLASSES = {"bottle", "laptop", "chair", "person", "cell phone", "mouse", "keyboard", "cup", "book"}


class ObjectScanner:
    def __init__(self, model_path="models/yolov8n.pt"):
        self.available = _YOLO_OK
        self.model = None
        if self.available:
            try:
                self.model = YOLO(model_path if model_path else "yolov8n.pt")
            except Exception:
                self.available = False

    def scan(self, frame):
        """Returns list of dicts: {box, label, conf}. Empty if unavailable."""
        if not self.available or self.model is None:
            return []
        results = self.model.predict(frame, verbose=False, conf=0.4)[0]
        detections = []
        for box in results.boxes:
            cls_id = int(box.cls[0])
            label = self.model.names.get(cls_id, str(cls_id))
            if label not in TARGET_CLASSES:
                continue
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            conf = float(box.conf[0])
            detections.append({"box": (x1, y1, x2, y2), "label": label, "conf": conf})
        return detections

    def draw(self, img, detections):
        for d in detections:
            x1, y1, x2, y2 = d["box"]
            cv2.rectangle(img, (x1, y1), (x2, y2), Colors.CYAN, 2, cv2.LINE_AA)
            # corner brackets, sci-fi style
            tick = 12
            for cx, cy, dx, dy in [(x1, y1, 1, 1), (x2, y1, -1, 1), (x1, y2, 1, -1), (x2, y2, -1, -1)]:
                cv2.line(img, (cx, cy), (cx + dx * tick, cy), Colors.CYAN, 3)
                cv2.line(img, (cx, cy), (cx, cy + dy * tick), Colors.CYAN, 3)
            # fake distance estimate from box size (bigger = closer)
            box_h = y2 - y1
            distance_m = max(0.3, round(180.0 / max(box_h, 1), 1))
            label = f"{d['label'].upper()} {d['conf']*100:.0f}% | {distance_m}m"
            draw_text(img, label, (x1, max(y1 - 10, 15)), 0.5, Colors.CYAN, 1)
        if not self.available:
            draw_text(img, "AI SCANNER OFFLINE (install ultralytics)", (20, img.shape[0] - 15),
                      0.5, Colors.RED, 1)
        return img
