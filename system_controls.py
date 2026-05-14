"""
system_controls.py — Translates gestures into OS actions.
Handles cursor movement, clicking, scrolling, volume, media keys.
"""

import pyautogui
import time
import math
import ctypes
import numpy as np
from utils import Config

pyautogui.PAUSE    = 0
pyautogui.FAILSAFE = False

try:
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from comtypes   import CLSCTX_ALL
    PYCAW_AVAILABLE = True
except Exception:
    PYCAW_AVAILABLE = False
    print("⚠️  pycaw not available — volume control disabled.")


class SystemControls:
    """
    Executes system actions based on recognised gesture names.
    """

    def __init__(self, config: Config):
        self.config = config

        # Screen resolution
        self.screen_w, self.screen_h = pyautogui.size()

        # Camera frame size (used for coordinate mapping)
        self.frame_w = config.FRAME_WIDTH
        self.frame_h = config.FRAME_HEIGHT

        # Cursor smoothing state
        self._cx = self.screen_w  // 2
        self._cy = self.screen_h  // 2

        # Drag state
        self._dragging = False

        # Scroll state
        self._last_scroll_y  = None
        self._last_scroll_t  = 0.0

        # Volume control
        self._vol_interface = None
        if PYCAW_AVAILABLE:
            try:
                devices   = AudioUtilities.GetSpeakers()
                interface = devices.Activate(
                    IAudioEndpointVolume._iid_, CLSCTX_ALL, None
                )
                self._vol_interface = interface.QueryInterface(IAudioEndpointVolume)
                self._vol_min, self._vol_max, _ = \
                    self._vol_interface.GetVolumeRange()
            except Exception as e:
                print(f"⚠️  Volume init failed: {e}")

        # Timestamp of last volume change (throttle)
        self._last_vol_t = 0.0

    def execute(self, gesture: str, hands_data: list):
        """Route gesture to the right action."""
        hand = hands_data[0]
        lm   = hand["lm_px"]

        if gesture == "POINT":
            self._move_cursor(lm)

        elif gesture == "PINCH_CLICK":
            self._left_click()

        elif gesture == "RIGHT_CLICK":
            self._right_click()

        elif gesture == "FIST":
            self._drag(lm)

        elif gesture == "OPEN_PALM":
            self._play_pause()

        elif gesture == "TWO_FINGER_SCROLL":
            self._scroll(lm)

        elif gesture == "SWIPE_LEFT":
            self._browser_back()

        elif gesture == "SWIPE_RIGHT":
            self._browser_forward()

        elif gesture == "ALT_TAB":
            self._alt_tab()

        elif gesture == "TASK_VIEW":
            self._task_view()

        elif gesture == "THUMBS_UP":
            # Map pinch distance to volume
            pinch_dist = math.hypot(
                lm[4][0] - lm[8][0],
                lm[4][1] - lm[8][1]
            )
            self._set_volume(pinch_dist)

    
    # CURSOR MOVEMENT

    def _move_cursor(self, lm: list):
        """
        Map index fingertip pixel position (in camera frame)
        to screen coordinates, with smoothing.
        """
        ix, iy = lm[8]   # Index fingertip

        # Map camera coords → screen coords
        # Use centre 60% of frame to avoid edge jitter
        margin_x = int(self.frame_w * 0.2)
        margin_y = int(self.frame_h * 0.2)

        mapped_x = np.interp(ix,
                              [margin_x, self.frame_w - margin_x],
                              [0, self.screen_w])
        mapped_y = np.interp(iy,
                              [margin_y, self.frame_h - margin_y],
                              [0, self.screen_h])

        # Apply sensitivity around screen centre
        mapped_x = self.screen_w / 2 + \
                   (mapped_x - self.screen_w / 2) * self.config.SENSITIVITY
        mapped_y = self.screen_h / 2 + \
                   (mapped_y - self.screen_h / 2) * self.config.SENSITIVITY

        # Clamp to screen
        mapped_x = max(0, min(self.screen_w  - 1, mapped_x))
        mapped_y = max(0, min(self.screen_h - 1, mapped_y))

        # Smooth cursor (EMA)
        a = self.config.SMOOTHING_ALPHA
        self._cx = a * mapped_x + (1 - a) * self._cx
        self._cy = a * mapped_y + (1 - a) * self._cy

        pyautogui.moveTo(int(self._cx), int(self._cy))

   
    # CLICK ACTIONS
   
    def _left_click(self):
        pyautogui.click()

    def _right_click(self):
        pyautogui.rightClick()

   
    # DRAG & DROP
  
    def _drag(self, lm: list):
        """Hold mouse button while fist is active, move cursor."""
        if not self._dragging:
            pyautogui.mouseDown()
            self._dragging = True
        self._move_cursor(lm)   # Move while dragging

    def _end_drag(self):
        if self._dragging:
            pyautogui.mouseUp()
            self._dragging = False

    # Call this when any non-FIST gesture appears to release drag
    def check_drag_release(self, gesture: str):
        if gesture != "FIST" and self._dragging:
            self._end_drag()

  
    # SCROLLING

    def _scroll(self, lm: list):
        """
        Scroll based on vertical movement of index fingertip.
        Throttled to avoid too-fast scrolling.
        """
        iy = lm[8][1]   # Index tip Y

        now = time.time()
        if self._last_scroll_y is None:
            self._last_scroll_y = iy
            return

        delta_y = self._last_scroll_y - iy   # Positive = move up = scroll up
        self._last_scroll_y = iy

        # Only scroll every 0.05s
        if now - self._last_scroll_t < 0.05:
            return
        self._last_scroll_t = now

        if abs(delta_y) > 5:   # Dead zone to filter noise
            scroll_amt = int(delta_y / 15)
            if scroll_amt != 0:
                pyautogui.scroll(scroll_amt)

    
    # MEDIA CONTROLS

    def _play_pause(self):
        pyautogui.press('playpause')

    def _next_track(self):
        pyautogui.press('nexttrack')

    def _prev_track(self):
        pyautogui.press('prevtrack')


    # BROWSER / DESKTOP NAVIGATION
    
    def _browser_back(self):
        pyautogui.hotkey('alt', 'left')

    def _browser_forward(self):
        pyautogui.hotkey('alt', 'right')

    def _alt_tab(self):
        pyautogui.hotkey('alt', 'tab')

    def _task_view(self):
        pyautogui.hotkey('win', 'tab')


    # VOLUME CONTROL

    def _set_volume(self, pinch_dist: float):
        """
        Map pinch distance (30–200 px range) to system volume (0.0–1.0).
        Throttled to avoid rapid changes.
        """
        now = time.time()
        if now - self._last_vol_t < 0.08:
            return
        self._last_vol_t = now

        if not self._vol_interface:
            return

        # Map distance to 0.0–1.0
        vol = np.interp(pinch_dist, [30, 200], [0.0, 1.0])
        vol = float(np.clip(vol, 0.0, 1.0))

        try:
            self._vol_interface.SetMasterVolumeLevelScalar(vol, None)
        except Exception:
            pass