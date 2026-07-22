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
source venv/bin/activate     
pip install -r requirements.txt
python main.py
```

If you don't want the object-detection scanner, comment out `ultralytics` in
`requirements.txt` — everything else still runs. On first "AI Scanner" use,
`ultralytics` will auto-download the small `yolov8n.pt` weights.

## Python Compatibility


This project has been tested and verified to work with:

```bash

- **Python 3.11** (Recommended)

Some users may encounter compatibility issues when using **Python 3.12 or newer**, particularly with the `mediapipe` package.

### Common Error

If you see the following error while running the project:

```text
File "/path/to/hand_tracking.py", line 8, in <module>
    mp_hands = mp.solutions.hands
AttributeError: module 'mediapipe' has no attribute 'solutions'
```

it is most likely due to MediaPipe compatibility with your Python version.

### Recommended Solution

Use **Python 3.11** to create a virtual environment and install the project dependencies:

```bash
python3.11 -m venv venv

# Linux/macOS
source venv/bin/activate

# Windows
venv\Scripts\activate

pip install -r requirements.txt
```

Verify your Python version:

```bash
python --version
```

Expected output:

```text
Python 3.11.x
```

> **Note:** If you are using Python 3.12 or newer and encounter this issue, consider using Python 3.11 until MediaPipe provides full compatibility.



## Controls

| Input | Action |
|---|---|
| Thumbs Up (on home screen) | Activate the suit |
| Open Palm | Raise energy shield (or fire repulsor if charged) |
| Closed Fist (hold) | Charge repulsor |
| after charging | Fire repulsor blast |
| Index Finger | Laser beam |
| Pinch | Charge an energy ball (distance = power) |
| Victory | Lock target + launch missiles |
|  Both Hands Open | UNIBEAM |
| `g` key | Toggle drone Game Mode |
| `s` key | Toggle AI Scanner (object detection) |
| `r` key | Reset / power down the suit |
| `ESC` / `q` | Quit |

## Project structure

```
iron_vision/
├── main.py                
├── hand_tracking.py       
├── gesture_detector.py    
├── hud.py                  
├── effects.py              
├── object_detection.py   
├── game_mode.py            
├── utils.py              
├── particles/particle_system.py   
├── sounds/sound_manager.py       
├── sounds/                  
├── assets/                 
└── models/                 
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
