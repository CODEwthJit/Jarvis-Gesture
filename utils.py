"""
utils.py — Config, FPS counter, smoothing, HUD overlay.
"""

import cv2
import time
import numpy as np


class Config:
    # Camera
    CAMERA_INDEX      = 0
    FRAME_WIDTH       = 1280
    FRAME_HEIGHT      = 720
    CAMERA_FPS        = 30

    # MediaPipe
    MAX_HANDS         = 1
    MIN_DETECTION_CONF = 0.8
    MIN_TRACKING_CONF  = 0.7

  
    SMOOTHING_ALPHA   = 0.45
    SENSITIVITY       = 1.5
    GESTURE_COOLDOWN  = 0.6
    
    PINCH_THRESHOLD   = 45
    
    SWIPE_THRESHOLD   = 140   # pixels
    SWIPE_TIME        = 0.4   # seconds

    CALIBRATION_MODE   = False
    BRIGHTNESS_ALPHA   = 1.2  # contrast
    BRIGHTNESS_BETA    = 10   # brightness

    SOUND_ENABLED     = True



#  FPS COUNTER

class FPSCounter:
    """Rolling average FPS over last 30 frames."""

    def __init__(self, avg_over=30):
        self.avg_over = avg_over
        self.times    = []

    def update(self) -> float:
        self.times.append(time.time())
        if len(self.times) > self.avg_over:
            self.times.pop(0)
        if len(self.times) < 2:
            return 0.0
        elapsed = self.times[-1] - self.times[0]
        return (len(self.times) - 1) / elapsed if elapsed > 0 else 0.0



#  SMOOTHING HELPER

def smooth_value(current: float, target: float, alpha: float) -> float:
    """Exponential moving average: alpha=1 means no smoothing."""
    return alpha * target + (1 - alpha) * current



#  HUD OVERLAY

class HUDOverlay:
    """Draws the dark futuristic heads-up display on each frame."""

    TEAL    = (0, 255, 180)
    YELLOW  = (0, 220, 255)
    WHITE   = (220, 220, 220)
    DARK    = (10, 10, 10)
    RED     = (60, 60, 255)
    GREEN   = (60, 255, 60)

    def __init__(self, config: Config):
        self.config = config

    def draw(self, frame: np.ndarray,
             gesture: str,
             fps: float,
             debug_info: dict = None,
             state_info: dict = None) -> np.ndarray:

        h, w = frame.shape[:2]
        overlay = frame.copy()

     
        cv2.rectangle(overlay, (0, 0), (w, 65), (5, 10, 15), -1)


        cv2.rectangle(overlay, (0, h - 50), (w, h), (5, 10, 15), -1)

        # Blend
        frame = cv2.addWeighted(overlay, 0.75, frame, 0.25, 0)


        cv2.putText(frame, "JARVIS",
                    (15, 28), cv2.FONT_HERSHEY_SIMPLEX,
                    0.8, self.TEAL, 2, cv2.LINE_AA)

        cv2.putText(frame, f"GESTURE: {gesture}",
                    (15, 54), cv2.FONT_HERSHEY_SIMPLEX,
                    0.55, self.WHITE, 1, cv2.LINE_AA)

      
        fps_text = f"FPS: {fps:.0f}"
        (tw, th), _ = cv2.getTextSize(fps_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        fps_color = self.GREEN if fps >= 20 else self.RED
        cv2.putText(frame, fps_text,
                    (w - tw - 15, 38), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, fps_color, 2, cv2.LINE_AA)

    
        fingers_up = (debug_info or {}).get("fingers_up", [])
        labels = ["T", "I", "M", "R", "P"]
        dot_x = 20
        for i, label in enumerate(labels):
            is_up  = fingers_up[i] if i < len(fingers_up) else False
            color  = self.TEAL if is_up else (60, 60, 60)
            cv2.circle(frame, (dot_x + i * 40, h - 25), 10, color, -1)
            cv2.putText(frame, label,
                        (dot_x + i * 40 - 5, h - 20),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.35, self.DARK, 1, cv2.LINE_AA)

   
        if state_info:
            state_text = "  |  ".join(
                f"{k}: {v}" for k, v in state_info.items()
            )
            cv2.putText(frame, state_text,
                        (240, h - 18), cv2.FONT_HERSHEY_SIMPLEX,
                        0.42, self.YELLOW, 1, cv2.LINE_AA)

     
        cv2.rectangle(frame, (0, 0), (w - 1, h - 1), self.TEAL, 1)

        return frame



#  SOUND FEEDBACK

class SoundFeedback:
    """
    Plays a short Windows beep on gesture trigger.
    Uses winsound so no extra library is needed on Windows.
    """

    def __init__(self, config: Config):
        self.config   = config
        self.last_snd = 0.0

        try:
            import winsound
            self._winsound = winsound
            self._available = True
        except ImportError:
            self._available = False

        self.sounds = {
            "PINCH_CLICK":    (1200, 40),
            "RIGHT_CLICK":    (800,  60),
            "OPEN_PALM":      (900,  80),
            "SWIPE_LEFT":     (700,  50),
            "SWIPE_RIGHT":    (1000, 50),
            "FIST_START":     (600,  70),
            "FIST_END":       (500,  50),
            "VOLUME_CHANGE":  (1100, 30),
        }

    def play(self, gesture_name: str):
        if not self.config.SOUND_ENABLED or not self._available:
            return

        now = time.time()
        if now - self.last_snd < 0.3:
            return
        freq, dur = self.sounds.get(gesture_name, (0, 0))
        if freq:
            try:
                self._winsound.Beep(freq, dur)
                self.last_snd = now
            except Exception:
                pass