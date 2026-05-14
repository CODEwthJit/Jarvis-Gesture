"""
hand_tracker.py — MediaPipe hand detection, landmark smoothing, drawing.
"""

import cv2
import mediapipe as mp
import numpy as np
import math
from utils import Config


class HandTracker:
    """
    Detects hands using MediaPipe and returns clean landmark data
    with smoothing applied.
    """

    # Key landmark indices (MediaPipe numbering)
    WRIST      = 0
    THUMB_TIP  = 4
    THUMB_IP   = 3
    INDEX_TIP  = 8
    INDEX_PIP  = 6
    INDEX_MCP  = 5
    MIDDLE_TIP = 12
    MIDDLE_PIP = 10
    RING_TIP   = 16
    RING_PIP   = 14
    PINKY_TIP  = 20
    PINKY_PIP  = 18

    FINGER_TIPS = [4, 8, 12, 16, 20]
    FINGER_PIPS = [3, 6, 10, 14, 18]

    def __init__(self, config: Config):
        self.config = config
        self._debug = {}

        self.mp_hands   = mp.solutions.hands
        self.mp_drawing = mp.solutions.drawing_utils

        self.hands = self.mp_hands.Hands(
            static_image_mode        = False,
            max_num_hands            = config.MAX_HANDS,
            min_detection_confidence = config.MIN_DETECTION_CONF,
            min_tracking_confidence  = config.MIN_TRACKING_CONF,
            model_complexity         = 1,
        )

        # Smoothing buffer: {hand_id: {landmark_idx: [sx, sy]}}
        self._buf: dict = {}


    def find_hands(self, frame: np.ndarray):
        """
        Process frame and detect hands.

        Returns:
            frame       – annotated frame (BGR)
            hands_data  – list of dicts with landmark info
        """
        h, w = frame.shape[:2]

        # MediaPipe needs RGB
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        results = self.hands.process(rgb)

        hands_data = []

        if not results.multi_hand_landmarks:
            self._debug = {"hands": 0, "fingers_up": []}
            return frame, hands_data

        for idx, (hand_lms, handedness) in enumerate(
            zip(results.multi_hand_landmarks,
                results.multi_handedness)
        ):
            label = handedness.classification[0].label  # "Right" or "Left"

            # Raw pixel coords
            lm_px = [
                (int(lm.x * w), int(lm.y * h))
                for lm in hand_lms.landmark
            ]

            # Apply smoothing
            lm_px = self._smooth(idx, lm_px)

            # Bounding box
            xs  = [p[0] for p in lm_px]
            ys  = [p[1] for p in lm_px]
            pad = 20
            bx  = max(0, min(xs) - pad)
            by  = max(0, min(ys) - pad)
            bw  = min(w, max(xs) + pad) - bx
            bh  = min(h, max(ys) + pad) - by

            # Finger state
            fingers_up = self._get_fingers_up(lm_px, label)

            hands_data.append({
                "lm_px":      lm_px,
                "fingers_up": fingers_up,
                "handedness": label,
                "bbox":       (bx, by, bw, bh),
                "center":     (bx + bw // 2, by + bh // 2),
            })

            # Draw skeleton on frame
            frame = self._draw(frame, lm_px, fingers_up)

        self._debug = {
            "hands":      len(hands_data),
            "fingers_up": hands_data[0]["fingers_up"] if hands_data else [],
        }

        return frame, hands_data


    def _smooth(self, hand_id: int, lm_px: list) -> list:
        """Exponential moving average per landmark."""
        a   = self.config.SMOOTHING_ALPHA
        buf = self._buf.setdefault(hand_id, {})
        out = []
        for i, (x, y) in enumerate(lm_px):
            if i not in buf:
                buf[i] = [float(x), float(y)]
            else:
                buf[i][0] = a * x + (1 - a) * buf[i][0]
                buf[i][1] = a * y + (1 - a) * buf[i][1]
            out.append((int(buf[i][0]), int(buf[i][1])))
        return out


    def _get_fingers_up(self, lm_px: list, hand: str) -> list:
        """
        Returns [thumb, index, middle, ring, pinky] as booleans.
        True = finger extended/up.
        """
        up = []

        # Thumb: horizontal check (mirrored camera)
        tx = lm_px[self.THUMB_TIP][0]
        mx = lm_px[self.INDEX_MCP][0]
        up.append(tx < mx if hand == "Right" else tx > mx)

        # Other four fingers: tip above pip = up
        for tip, pip in zip(self.FINGER_TIPS[1:], self.FINGER_PIPS[1:]):
            up.append(lm_px[tip][1] < lm_px[pip][1])

        return up  # [thumb, index, middle, ring, pinky]


    def _draw(self, frame: np.ndarray, lm_px: list, fingers_up: list) -> np.ndarray:
        """Draw teal skeleton with glowing raised fingertips."""
        CONNECTIONS = self.mp_hands.HAND_CONNECTIONS

        # Bone lines
        for c in CONNECTIONS:
            cv2.line(frame, lm_px[c[0]], lm_px[c[1]],
                     (0, 180, 140), 2, cv2.LINE_AA)

        # Joints
        for i, (px, py) in enumerate(lm_px):
            is_tip = i in self.FINGER_TIPS
            radius = 5 if is_tip else 3
            # Check if this tip's finger is up
            tip_map = {4: 0, 8: 1, 12: 2, 16: 3, 20: 4}
            is_up = fingers_up[tip_map[i]] if i in tip_map else False
            color = (0, 255, 200) if (is_tip and is_up) else (0, 140, 100)
            cv2.circle(frame, (px, py), radius + 2, (0, 40, 30), -1)
            cv2.circle(frame, (px, py), radius, color, -1)

        # Glow ring on raised tips
        for tip_idx, is_up in zip(self.FINGER_TIPS, fingers_up):
            if is_up:
                px, py = lm_px[tip_idx]
                cv2.circle(frame, (px, py), 12,
                           (80, 255, 210), 1, cv2.LINE_AA)

        return frame

   
    def get_debug_info(self) -> dict:
        return self._debug

   
    @staticmethod
    def distance(p1: tuple, p2: tuple) -> float:
        return math.hypot(p2[0] - p1[0], p2[1] - p1[1])