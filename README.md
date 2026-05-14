# 🖐 JARVIS — AI Gesture Control System

Control your Windows PC with hand gestures using your laptop webcam.

## Features
- Air mouse — move cursor with index finger
- Left click — pinch gesture
- Right click — thumb + index
- Drag & Drop — closed fist
- Scroll — two fingers
- Play/Pause — open palm
- Volume control — thumb up + pinch distance
- Browser navigation — swipe left/right
- Alt+Tab — index + pinky
- Task View — three fingers

## Installation

```bash
pip install opencv-python mediapipe==0.10.9 pyautogui pynput numpy comtypes pycaw
```

## Run

```bash
python main.py
```

## Gesture Map

| Gesture | Action |
|---|---|
| ☝️ Index only | Move cursor |
| 🤏 Pinch | Left click |
| 👍 Thumb only | Volume control |
| 🖐 Open palm | Play/Pause |
| ✊ Fist | Drag & Drop |
| ✌️ Two fingers | Scroll |
| 👈👉 Swipe | Browser back/forward |
| 🤘 Index+pinky | Alt+Tab |
| 3 fingers | Task View |

## Controls
- Q → Quit
- C → Toggle calibration mode
- \+ / - → Adjust sensitivity

## Built With
- OpenCV
- MediaPipe
- PyAutoGUI
- pycaw