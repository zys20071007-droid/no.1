import csv
import os
from datetime import datetime


class SessionLogger:
    FIELDNAMES = [
        "frame_idx",
        "wall_time",
        "capture_ts",
        "infer_end_ts",
        "action_ts",
        "end_to_end_ms",
        "fps",
        "hand_in_roi",
        "fsm_state",
        "static_gesture",
        "dynamic_event",
        "triggered_action",
    ]

    def __init__(self, log_dir: str = "logs", prefix: str = "session"):
        os.makedirs(log_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.filepath = os.path.join(log_dir, f"{prefix}_{stamp}.csv")
        self._file = open(self.filepath, mode="w", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._file, fieldnames=self.FIELDNAMES)
        self._writer.writeheader()
        self._frame_idx = 0

    def log_frame(
        self,
        capture_ts: float,
        infer_end_ts: float,
        fps: float,
        hand_in_roi: bool,
        fsm_state: str,
        static_gesture: str,
        dynamic_event: str | None,
        triggered_action: str | None = None,
        action_ts: float | None = None,
    ) -> None:
        self._frame_idx += 1
        end_to_end_ms = ""
        action_ts_str = ""

        if triggered_action and action_ts is not None and capture_ts > 0:
            action_ts_str = f"{action_ts:.6f}"
            end_to_end_ms = f"{(action_ts - capture_ts) * 1000.0:.2f}"

        row = {
            "frame_idx": self._frame_idx,
            "wall_time": datetime.now().strftime("%H:%M:%S.%f")[:-3],
            "capture_ts": f"{capture_ts:.6f}",
            "infer_end_ts": f"{infer_end_ts:.6f}",
            "action_ts": action_ts_str,
            "end_to_end_ms": end_to_end_ms,
            "fps": f"{fps:.2f}",
            "hand_in_roi": int(bool(hand_in_roi)),
            "fsm_state": fsm_state,
            "static_gesture": static_gesture,
            "dynamic_event": dynamic_event or "",
            "triggered_action": triggered_action or "",
        }
        self._writer.writerow(row)

    def flush(self) -> None:
        if not self._file.closed:
            self._file.flush()

    def close(self) -> None:
        if not self._file.closed:
            self._file.flush()
            self._file.close()