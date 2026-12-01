import cv2


STATE_COLORS = {
    "IDLE": (160, 160, 160),
    "ARMING": (0, 220, 255),
    "ACTIVE": (0, 220, 100),
    "COOLDOWN": (255, 160, 0),
}


class OverlayDashboard:
    def __init__(self):
        self.last_banner_text = ""
        self.banner_expire_ts = 0.0

    def set_banner(self, text: str, now: float, duration: float = 1.0):
        self.last_banner_text = text
        self.banner_expire_ts = now + duration

    def render(self, frame, roi_manager, fps: float, state: str, gesture: str, arm_progress: float, now: float):
        color = STATE_COLORS.get(state, (0, 220, 120))
        roi_manager.draw_roi(frame, color=color, thickness=2)

        cv2.putText(
            frame,
            f"FPS: {fps:.1f} | State: {state} | Gesture: {gesture}",
            (20, 36),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (255, 255, 255),
            2,
        )

        if state == "ARMING":
            bar_w = int(200 * max(0.0, min(1.0, arm_progress)))
            cv2.rectangle(frame, (20, 52), (220, 70), (100, 100, 100), 1)
            cv2.rectangle(frame, (20, 52), (20 + bar_w, 70), (0, 220, 255), -1)

        if now < self.banner_expire_ts and self.last_banner_text:
            cv2.putText(
                frame,
                f"Action: {self.last_banner_text}",
                (20, 102),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 180),
                2,
            )

        cv2.putText(
            frame,
            "Open Palm=Arm | Swipe L/R=Win | Peace=Play | Point=Scroll | Fist=Stop | Q=Quit",
            (20, frame.shape[0] - 18),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (220, 220, 220),
            1,
        )