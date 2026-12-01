import os
import shlex
import subprocess
import time
import yaml
from pynput.keyboard import Controller as KeyController, Key
from pynput.mouse import Controller as MouseController


KEY_NAME_MAP = {
    "alt": Key.alt,
    "shift": Key.shift,
    "ctrl": Key.ctrl,
    "control": Key.ctrl,
    "cmd": Key.cmd,
    "win": Key.cmd,
    "tab": Key.tab,
    "enter": Key.enter,
    "esc": Key.esc,
    "space": Key.space,
    "left": Key.left,
    "right": Key.right,
    "up": Key.up,
    "down": Key.down,
}

MEDIA_KEY_MAP = {
    "play_pause": Key.media_play_pause,
    "volume_up": Key.media_volume_up,
    "volume_down": Key.media_volume_down,
    "mute": Key.media_volume_mute,
}


def load_gesture_config(path: str = "config/gestures.yaml") -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


class OSExecutor:
    def __init__(self, config_path: str = "config/gestures.yaml"):
        cfg = load_gesture_config(config_path)
        scroll_cfg = cfg.get("scroll", {})
        self.scroll_gain = float(scroll_cfg.get("gain", -120.0))
        self.scroll_min_interval = float(scroll_cfg.get("min_interval_sec", 0.03))
        self.bindings = cfg.get("bindings", {})

        self.kb = KeyController()
        self.mouse = MouseController()
        self.last_scroll_ts = 0.0

    def _press_hotkey(self, keys: list[str]) -> bool:
        resolved = []
        for name in keys:
            low = str(name).lower().strip()
            if low in KEY_NAME_MAP:
                resolved.append(KEY_NAME_MAP[low])
            elif len(low) == 1:
                resolved.append(low)
        if not resolved:
            return False

        modifiers = resolved[:-1]
        main_key = resolved[-1]

        if modifiers:
            with self.kb.pressed(*modifiers):
                self.kb.press(main_key)
                self.kb.release(main_key)
        else:
            self.kb.press(main_key)
            self.kb.release(main_key)
        return True

    def _press_media(self, media_name: str) -> bool:
        key = MEDIA_KEY_MAP.get(str(media_name).lower().strip())
        if not key:
            return False
        self.kb.press(key)
        self.kb.release(key)
        return True

    def _launch_app(self, command) -> bool:
        if not command:
            return False
        try:
            if isinstance(command, list):
                args = command
            else:
                args = shlex.split(str(command), posix=False)
            if not args:
                return False
            subprocess.Popen(args, shell=False)
            return True
        except OSError:
            return False

    def execute_action(self, action: str | None) -> str | None:
        if not action:
            return None

        if action == "MODE_ACTIVATED":
            return "System ARMED"
        if action == "MODE_DEACTIVATED":
            return "System IDLE"
        if action == "MODE_TIMEOUT":
            return "Idle Timeout -> IDLE"

        rule = self.bindings.get(action)
        if not isinstance(rule, dict):
            return None

        act_type = str(rule.get("type", "")).strip()
        label = str(rule.get("label", action))

        if act_type == "hotkey":
            if self._press_hotkey(rule.get("keys", [])):
                return label
        elif act_type == "media":
            if self._press_media(rule.get("key", "")):
                return label
        elif act_type == "launch_app":
            if self._launch_app(rule.get("command")):
                return label

        return None

    def execute_scroll(self, scroll_dy: float, now: float | None = None) -> bool:
        if abs(scroll_dy) < 1e-5:
            return False
        if now is None:
            now = time.perf_counter()
        if now - self.last_scroll_ts < self.scroll_min_interval:
            return False

        ticks = int(scroll_dy * self.scroll_gain)
        if ticks != 0:
            self.mouse.scroll(0, ticks)
            self.last_scroll_ts = now
            return True
        return False