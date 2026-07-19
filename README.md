# IRON VISION
**Become Iron Man using only hand gestures.**

A real-time computer-vision project built with OpenCV + MediaPipe that turns a
webcam feed into an Iron Man style HUD you control entirely with hand
gestures — shields, repulsor blasts, lasers, missile locks, a two-hand
unibeam, an AI object scanner, and a drone-shooting game mode.

## Quick start

```bash
cd iron_vision
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

If you don't want the object-detection scanner, comment out `ultralytics` in
`requirements.txt` — everything else still runs. On first "AI Scanner" use,
`ultralytics` will auto-download the small `yolov8n.pt` weights.

## Controls

| Input | Action |
|---|---|
| 👍 Thumbs Up (on home screen) | Activate the suit |
| ✋ Open Palm | Raise energy shield (or fire repulsor if charged) |
| ✊ Closed Fist (hold) | Charge repulsor |
| ✋ after charging | Fire repulsor blast |
| ☝️ Index Finger | Laser beam |
| 🤏 Pinch | Charge an energy ball (distance = power) |
| ✌️ Victory | Lock target + launch missiles |
| 🖐️🖐️ Both Hands Open | UNIBEAM |
| `g` key | Toggle drone Game Mode |
| `s` key | Toggle AI Scanner (object detection) |
| `r` key | Reset / power down the suit |
| `ESC` / `q` | Quit |

## Project structure

```
iron_vision/
├── main.py                 # App state machine (HOME → ACTIVATING → ACTIVE) & render loop
├── hand_tracking.py        # MediaPipe wrapper → Hand objects (landmarks, angles, rotation, speed…)
├── gesture_detector.py     # Hand features → named gestures (static + swipe/push/pull)
├── hud.py                  # Home screen, activation sequence, always-on HUD (rings, compass, radar…)
├── effects.py               # Shield / repulsor / laser / pinch / missiles / unibeam
├── object_detection.py     # YOLOv8-powered "AI Scanner" mode
├── game_mode.py            # Drone-shooting arcade layer (score/accuracy/combo)
├── utils.py                 # Threaded camera, FPS counter, color/math helpers
├── particles/particle_system.py   # Glow/spark/smoke/electric/shockwave particle engine
├── sounds/sound_manager.py        # pygame SFX + pyttsx3 Jarvis-style voice lines
├── sounds/                  # Drop .wav files here (startup.wav, laser.wav, etc.)
├── assets/                  # Any images/fonts you want to add
└── models/                  # YOLO weights get cached here
```

## Notes for extending it

- **Adding a gesture**: extend `GestureDetector.classify_single` — all the raw
  hand math (finger extension, pinch distance, rotation, palm direction) is
  already computed on every `Hand` object in `hand_tracking.py`.
- **Adding a power**: add a method to `EffectsEngine` and wire it into the
  gesture dispatch in `main.py`'s `handle_active()`.
- **Sound**: the app runs silently if no `.wav` files are present — drop files
  matching the names in `sounds/sound_manager.py`'s `SFX` dict to enable them.
- **Performance**: capture runs on its own thread (`utils.ThreadedCamera`) so
  frame grabbing never blocks rendering; MediaPipe + the particle system are
  the main per-frame costs, and both are tunable (`max_hands`,
  `max_particles`).

This was built to be genuinely exploratory for students: every effect is
gesture → geometry → particles, so opening any one file explains one visible
piece of the "magic."
