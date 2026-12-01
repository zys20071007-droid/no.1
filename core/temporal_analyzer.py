import math
import time
from collections import deque


class TemporalAnalyzer:
    def __init__(self, window_size: int = 12, swipe_scale_factor: float = 1.6, hold_frames: int = 5):
        self.window_size = window_size
        self.swipe_scale_factor = swipe_scale_factor
        self.hold_frames = hold_frames
        self.history = deque(maxlen=window_size)
        self.gesture_buffer = deque(maxlen=hold_frames)
        self.last_swipe_time = 0.0

    def reset(self):
        self.history.clear()
        self.gesture_buffer.clear()

    def classify_static_gesture(self, feat: dict) -> str:
        ext = feat["extended"]  # [thumb, index, middle, ring, pinky]
        count = feat["extended_count"]

        if count == 0:
            return "FIST"
        if count == 5:
            return "OPEN_PALM"
        if ext[1] and not ext[2] and not ext[3] and not ext[4]:
            return "POINT_UP"
        if ext[1] and ext[2] and not ext[3] and not ext[4]:
            return "PEACE"
        return "OTHER"

    def update(self, feat: dict, now: float | None = None):
        """
        回傳字典:
          static_gesture: 經多幀確認後的靜態手勢
          dynamic_event: "SWIPE_LEFT" | "SWIPE_RIGHT" | "SWIPE_UP" | "SWIPE_DOWN" | None
          palm_delta: (dx, dy) 相對於前一幀的正規化位移
        """
        if now is None:
            now = time.perf_counter()

        palm_x, palm_y = feat["palm_center"]
        scale = max(feat["palm_scale"], 1e-4)

        prev_x, prev_y = (self.history[-1]["x"], self.history[-1]["y"]) if self.history else (palm_x, palm_y)
        dx = palm_x - prev_x
        dy = palm_y - prev_y

        self.history.append({"t": now, "x": palm_x, "y": palm_y, "scale": scale})

        raw_static = self.classify_static_gesture(feat)
        self.gesture_buffer.append(raw_static)

        confirmed_static = "NONE"
        if len(self.gesture_buffer) == self.hold_frames and len(set(self.gesture_buffer)) == 1:
            confirmed_static = self.gesture_buffer[0]

        dynamic_event = self._detect_swipe(now)

        return {
            "static_gesture": confirmed_static,
            "dynamic_event": dynamic_event,
            "palm_delta": (dx, dy),
        }

    def _detect_swipe(self, now: float) -> str | None:
        # 避免連續揮動在極短時間內重複觸發
        if now - self.last_swipe_time < 0.65:
            return None
        if len(self.history) < 6:
            return None

        first = self.history[0]
        last = self.history[-1]
        if last["t"] - first["t"] > 0.75:
            return None

        avg_scale = sum(item["scale"] for item in self.history) / len(self.history)
        threshold = avg_scale * self.swipe_scale_factor

        total_dx = last["x"] - first["x"]
        total_dy = last["y"] - first["y"]
        abs_dx = abs(total_dx)
        abs_dy = abs(total_dy)

        if abs_dx > threshold and abs_dx > abs_dy * 2.2:
            self.last_swipe_time = now
            self.history.clear()
            return "SWIPE_RIGHT" if total_dx > 0 else "SWIPE_LEFT"

        if abs_dy > threshold and abs_dy > abs_dx * 2.2:
            self.last_swipe_time = now
            self.history.clear()
            return "SWIPE_DOWN" if total_dy > 0 else "SWIPE_UP"

        return None