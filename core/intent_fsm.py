import time


class IntentFSM:
    def __init__(
        self,
        arming_hold_sec: float = 0.5,
        cooldown_sec: float = 0.7,
        idle_timeout_sec: float = 5.0,
        missing_frame_tolerance: int = 5,
    ):
        self.arming_hold_sec = arming_hold_sec
        self.cooldown_sec = cooldown_sec
        self.idle_timeout_sec = idle_timeout_sec
        self.missing_frame_tolerance = missing_frame_tolerance

        self.state = "IDLE"  # IDLE | ARMING | ACTIVE | COOLDOWN
        self.arming_start_ts: float | None = None
        self.cooldown_end_ts: float = 0.0
        self.last_active_ts: float = 0.0
        self.missing_count: int = 0

    def reset_to_idle(self):
        self.state = "IDLE"
        self.arming_start_ts = None
        self.missing_count = 0

    def step(self, hand_in_roi: bool, static_gesture: str, dynamic_event: str | None, palm_delta, now: float | None = None):
        """
        回傳字典:
          state: 目前狀態
          action: 觸發的動作名稱或 None
          scroll_dy: 連續捲動增量（僅 ACTIVE 且 POINT_UP / PEACE 等條件下生效）
          arm_progress: 0.0 ~ 1.0 啟動進度
        """
        if now is None:
            now = time.perf_counter()

        action = None
        scroll_dy = 0.0
        arm_progress = 0.0

        if not hand_in_roi:
            self.missing_count += 1
            self.arming_start_ts = None
            if self.missing_count >= self.missing_frame_tolerance:
                self.reset_to_idle()
            return {
                "state": self.state,
                "action": None,
                "scroll_dy": 0.0,
                "arm_progress": 0.0,
            }

        self.missing_count = 0

        if self.state == "IDLE":
            if static_gesture == "OPEN_PALM":
                self.state = "ARMING"
                self.arming_start_ts = now
                arm_progress = 0.05

        elif self.state == "ARMING":
            if static_gesture != "OPEN_PALM":
                self.state = "IDLE"
                self.arming_start_ts = None
            else:
                elapsed = now - (self.arming_start_ts or now)
                arm_progress = min(1.0, elapsed / max(self.arming_hold_sec, 1e-3))
                if elapsed >= self.arming_hold_sec:
                    self.state = "ACTIVE"
                    self.last_active_ts = now
                    self.arming_start_ts = None
                    action = "MODE_ACTIVATED"

        elif self.state == "COOLDOWN":
            if now >= self.cooldown_end_ts:
                self.state = "ACTIVE"
                self.last_active_ts = now

        elif self.state == "ACTIVE":
            if static_gesture == "FIST":
                self.reset_to_idle()
                return {
                    "state": self.state,
                    "action": "MODE_DEACTIVATED",
                    "scroll_dy": 0.0,
                    "arm_progress": 0.0,
                }

            if now - self.last_active_ts > self.idle_timeout_sec:
                self.reset_to_idle()
                return {
                    "state": self.state,
                    "action": "MODE_TIMEOUT",
                    "scroll_dy": 0.0,
                    "arm_progress": 0.0,
                }

            # 單次觸發指令 -> 進入 COOLDOWN
            if dynamic_event == "SWIPE_LEFT":
                action = "PREV_WINDOW"
                self.state = "COOLDOWN"
                self.cooldown_end_ts = now + self.cooldown_sec
            elif dynamic_event == "SWIPE_RIGHT":
                action = "NEXT_WINDOW"
                self.state = "COOLDOWN"
                self.cooldown_end_ts = now + self.cooldown_sec
            elif static_gesture == "PEACE":
                action = "PLAY_PAUSE"
                self.state = "COOLDOWN"
                self.cooldown_end_ts = now + self.cooldown_sec

            # 連續控制指令（食指單指時依垂直位移捲動）
            elif static_gesture == "POINT_UP":
                _, dy = palm_delta
                if abs(dy) > 0.003:
                    scroll_dy = dy
                    self.last_active_ts = now

        return {
            "state": self.state,
            "action": action,
            "scroll_dy": scroll_dy,
            "arm_progress": arm_progress,
        }