"""
gesture_controller.py — Classifies hand data into named gestures.
Handles: pinch, swipe, finger count, cooldown, confidence filter.
"""

import time
import math
from collections import deque
from utils import Config


class GestureController:
    """
    Takes HandTracker output and returns the active gesture name.
    Applies cooldown + consecutive-frame confidence filtering.
    """

    def __init__(self, config: Config):
        self.config = config

        # Cooldown tracker: gesture_name -> last trigger time
        self._last_trigger: dict = {}

        # Confidence filter: last N gesture labels
        self._history = deque(maxlen=4)

        # Swipe tracking: recent wrist X positions with timestamps
        self._swipe_buf = deque(maxlen=20)

        # Drag state
        self.dragging = False

        # State exposed to HUD
        self._state = {}

    
    def process(self, hands_data: list, frame=None):
        """
        Main entry. Returns (gesture_name, action_taken).
        gesture_name is always the current classification (for HUD).
        action_taken is True only when cooldown/confidence pass.
        """
        hand = hands_data[0]
        lm   = hand["lm_px"]
        fu   = hand["fingers_up"]   # [thumb, index, middle, ring, pinky]

        # ── Pinch distance (thumb tip ↔ index tip) 
        pinch_dist = math.hypot(
            lm[4][0] - lm[8][0],
            lm[4][1] - lm[8][1]
        )
        pinch_active = pinch_dist < self.config.PINCH_THRESHOLD

        # ── Swipe tracking (wrist X over time) 
        self._swipe_buf.append((lm[0][0], time.time()))
        swipe = self._detect_swipe()

        # ── Classify raw gesture 
        raw = self._classify(fu, pinch_active, swipe, lm)

        # ── Confidence filter (must appear N times in a row) 
        self._history.append(raw)
        stable = raw if self._history.count(raw) >= 3 else "NONE"

        # ── Cooldown check 
        action_taken = False
        if stable not in ("NONE", "POINT", "TWO_FINGER_SCROLL"):
            # POINT and TWO_FINGER_SCROLL are continuous — no cooldown
            now  = time.time()
            last = self._last_trigger.get(stable, 0)
            if now - last >= self.config.GESTURE_COOLDOWN:
                self._last_trigger[stable] = now
                action_taken = True
        elif stable in ("POINT", "TWO_FINGER_SCROLL"):
            action_taken = True   # continuous gestures always active

        # ── State for HUD 
        self._state = {
            "pinch": f"{pinch_dist:.0f}px",
            "drag":  "ON" if self.dragging else "off",
        }

        return stable, action_taken

    
    def _classify(self, fu: list, pinch: bool, swipe: str, lm: list) -> str:
        """
        Core classification logic.
        fu = [thumb, index, middle, ring, pinky]  (True = up)
        """
        t, i, m, r, p = fu
        count = sum(fu)

        # ── Swipe overrides everything 
        if swipe == "LEFT":
            return "SWIPE_LEFT"
        if swipe == "RIGHT":
            return "SWIPE_RIGHT"

        # ── Fist (all down) 
        if count == 0:
            return "FIST"

        # ── Open palm (all up) 
        if count == 5:
            return "OPEN_PALM"

        # ── Point (only index up) 
        if fu == [False, True, False, False, False]:
            if pinch:
                return "PINCH_CLICK"
            return "POINT"

        # ── Two fingers (index + middle up) 
        if fu == [False, True, True, False, False]:
            return "TWO_FINGER_SCROLL"

        # ── Pinch with no other finger extended 
        if pinch and not i and not m:
            return "PINCH_CLICK"

        # ── Gun shape (thumb + index up) 
        if fu == [True, True, False, False, False]:
            return "RIGHT_CLICK"

        # ── Rock sign (index + pinky) 
        if fu == [False, True, False, False, True]:
            return "ALT_TAB"

        # ── Three fingers 
        if fu == [False, True, True, True, False]:
            return "TASK_VIEW"

        # ── Thumb only
        if fu == [True, False, False, False, False]:
            return "THUMBS_UP"

        return "NONE"

    
    def _detect_swipe(self) -> str:
        """
        Checks swipe buffer for fast horizontal wrist movement.
        Returns 'LEFT', 'RIGHT', or ''.
        """
        if len(self._swipe_buf) < 5:
            return ""

        oldest_x, oldest_t = self._swipe_buf[0]
        newest_x, newest_t = self._swipe_buf[-1]
        elapsed = newest_t - oldest_t

        if elapsed > self.config.SWIPE_TIME:
            return ""

        delta = newest_x - oldest_x

        if delta > self.config.SWIPE_THRESHOLD:
            self._swipe_buf.clear()
            return "RIGHT"
        if delta < -self.config.SWIPE_THRESHOLD:
            self._swipe_buf.clear()
            return "LEFT"

        return ""

   
    def get_state_info(self) -> dict:
        return self._state