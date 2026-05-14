"""
main.py — Entry point. Runs the main webcam + gesture control loop.
"""

import cv2
from hand_tracker      import HandTracker
from gesture_controller import GestureController
from system_controls   import SystemControls
from utils             import Config, FPSCounter, HUDOverlay, SoundFeedback


def main():
    print("\n🖐  JARVIS Gesture Control — Starting...\n")

    # ── Load config ────────────────────────────────────────────────────
    config = Config()

    # ── Open webcam ────────────────────────────────────────────────────
    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  config.FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)
    cap.set(cv2.CAP_PROP_FPS,          config.CAMERA_FPS)
    cap.set(cv2.CAP_PROP_BUFFERSIZE,   1)   # Low latency

    if not cap.isOpened():
        print("❌  Cannot open webcam. Check CAMERA_INDEX in Config.")
        return

    # ── Init modules ───────────────────────────────────────────────────
    tracker    = HandTracker(config)
    controller = GestureController(config)
    sys_ctrl   = SystemControls(config)
    fps_ctr    = FPSCounter()
    hud        = HUDOverlay(config)
    sound      = SoundFeedback(config)

    print("✅  Ready! Controls:")
    print("   Q         → Quit")
    print("   C         → Toggle calibration")
    print("   + / -     → Sensitivity up/down\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        # Mirror the frame (feels natural)
        frame = cv2.flip(frame, 1)

        # Optional brightness/contrast fix for dark rooms
        if config.CALIBRATION_MODE:
            frame = cv2.convertScaleAbs(
                frame,
                alpha=config.BRIGHTNESS_ALPHA,
                beta=config.BRIGHTNESS_BETA
            )

        # ── Detect hands ───────────────────────────────────────────────
        frame, hands_data = tracker.find_hands(frame)

        # ── Classify gesture & execute action ──────────────────────────
        gesture = "NONE"
        if hands_data:
            gesture, action_taken = controller.process(hands_data, frame)

            # Always release drag if gesture changed away from FIST
            sys_ctrl.check_drag_release(gesture)

            if action_taken:
                sys_ctrl.execute(gesture, hands_data)
                sound.play(gesture)
        else:
            # No hand visible — release drag if active
            sys_ctrl.check_drag_release("NONE")

        # ── Draw HUD ───────────────────────────────────────────────────
        fps   = fps_ctr.update()
        frame = hud.draw(
            frame, gesture, fps,
            tracker.get_debug_info(),
            controller.get_state_info()
        )

        cv2.imshow("JARVIS — Gesture Control [Q to quit]", frame)

        # ── Key handling ───────────────────────────────────────────────
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            break
        elif key == ord('c'):
            config.CALIBRATION_MODE = not config.CALIBRATION_MODE
            status = "ON" if config.CALIBRATION_MODE else "OFF"
            print(f"📐  Calibration: {status}")
        elif key == ord('+'):
            config.SENSITIVITY = min(config.SENSITIVITY + 0.1, 3.0)
            print(f"🎚  Sensitivity: {config.SENSITIVITY:.1f}")
        elif key == ord('-'):
            config.SENSITIVITY = max(config.SENSITIVITY - 0.1, 0.2)
            print(f"🎚  Sensitivity: {config.SENSITIVITY:.1f}")

    cap.release()
    cv2.destroyAllWindows()
    print("\n👋  JARVIS shut down.\n")


if __name__ == "__main__":
    main()