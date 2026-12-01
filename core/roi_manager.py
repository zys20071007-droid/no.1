import os
import cv2
import numpy as np
import yaml


class ROIManager:
    DEFAULT_RECT = [320, 120, 960, 600]

    def __init__(self, rect=None, polygon=None, config_path: str = "config/settings.yaml"):
        self.rect = list(rect) if rect else list(self.DEFAULT_RECT)
        self.polygon = [[int(p[0]), int(p[1])] for p in polygon] if polygon else []
        self.config_path = config_path

        # "rect"（拖曳矩形）或 "polygon"（逐點點選多邊形）
        self.mode = "polygon" if len(self.polygon) >= 3 else "rect"

        # 矩形拖曳狀態
        self.selecting = False
        self.start_pt = None
        self.current_pt = None

        # 進行中的多邊形頂點暫存
        self.draft_polygon: list[list[int]] = []
        self.hover_pt = None

    def toggle_polygon_mode(self) -> str:
        """切換多邊形點選模式與矩形模式"""
        if self.mode == "polygon":
            self.mode = "rect"
            self.draft_polygon.clear()
            self.hover_pt = None
        else:
            self.mode = "polygon"
            self.selecting = False
            self.start_pt = None
            self.current_pt = None
            self.draft_polygon.clear()
        return self.mode

    def clear_reset_roi(self, reset_rect: bool = False) -> None:
        """清除多邊形與暫存頂點；若 reset_rect=True 則一併還原預設矩形"""
        self.polygon.clear()
        self.draft_polygon.clear()
        self.hover_pt = None
        self.selecting = False
        self.start_pt = None
        self.current_pt = None
        if reset_rect:
            self.rect = list(self.DEFAULT_RECT)
            self.mode = "rect"

    def crop_for_inference(self, frame: np.ndarray):
        h, w = frame.shape[:2]
        if len(self.polygon) >= 3:
            pts = np.array(self.polygon, dtype=np.int32)
            x, y, bw, bh = cv2.boundingRect(pts)
        else:
            x1, y1, x2, y2 = self.rect
            x, y = max(0, x1), max(0, y1)
            bw, bh = max(1, min(w, x2) - x), max(1, min(h, y2) - y)

        x_end = min(w, x + bw)
        y_end = min(h, y + bh)
        cropped = frame[y:y_end, x:x_end]
        return cropped, (x, y)

    def to_global_point(self, norm_x: float, norm_y: float, crop_w: int, crop_h: int, offset):
        ox, oy = offset
        gx = int(ox + norm_x * crop_w)
        gy = int(oy + norm_y * crop_h)
        return gx, gy

    def is_point_inside(self, gx: int, gy: int) -> bool:
        if len(self.polygon) >= 3:
            pts = np.array(self.polygon, dtype=np.int32)
            return cv2.pointPolygonTest(pts, (float(gx), float(gy)), False) >= 0
        x1, y1, x2, y2 = self.rect
        return x1 <= gx <= x2 and y1 <= gy <= y2

    def handle_mouse_event(self, event, x: int, y: int, frame_shape=None) -> str | None:
        """
        處理滑鼠事件：
        - 回傳 "rect_updated"：完成矩形框選
        - 回傳 "polygon_updated"：多邊形頂點更新（至少 3 點已套用）
        - 回傳 "polygon_cleared"：右鍵清除多邊形重設
        - 回傳 None：無需存檔的過程
        """
        if frame_shape is not None:
            h, w = frame_shape[:2]
            x = max(0, min(w - 1, x))
            y = max(0, min(h - 1, y))

        # 多邊形點選模式
        if self.mode == "polygon":
            if event == cv2.EVENT_MOUSEMOVE:
                self.hover_pt = (int(x), int(y))
                return None

            if event == cv2.EVENT_LBUTTONDOWN:
                self.draft_polygon.append([int(x), int(y)])
                if len(self.draft_polygon) >= 3:
                    self.polygon = [list(pt) for pt in self.draft_polygon]
                    return "polygon_updated"
                return None

            if event == cv2.EVENT_RBUTTONDOWN:
                self.clear_reset_roi(reset_rect=True)
                return "polygon_cleared"

            return None

        # 矩形拖曳模式
        if event == cv2.EVENT_LBUTTONDOWN:
            self.selecting = True
            self.start_pt = (x, y)
            self.current_pt = (x, y)
            return None

        if event == cv2.EVENT_MOUSEMOVE and self.selecting:
            self.current_pt = (x, y)
            return None

        if event == cv2.EVENT_LBUTTONUP and self.selecting:
            self.selecting = False
            self.current_pt = (x, y)
            if self.start_pt is not None:
                x1 = min(self.start_pt[0], self.current_pt[0])
                y1 = min(self.start_pt[1], self.current_pt[1])
                x2 = max(self.start_pt[0], self.current_pt[0])
                y2 = max(self.start_pt[1], self.current_pt[1])
                if (x2 - x1) >= 40 and (y2 - y1) >= 40:
                    self.rect = [int(x1), int(y1), int(x2), int(y2)]
                    self.polygon.clear()
                    self.draft_polygon.clear()
                    self.start_pt = None
                    self.current_pt = None
                    return "rect_updated"
            self.start_pt = None
            self.current_pt = None
            return None

        return None

    def save_to_config(self, config_path: str | None = None) -> bool:
        """將目前 ROI 設定寫回 settings.yaml"""
        path = config_path or self.config_path
        if not os.path.exists(path):
            return False

        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        roi_section = data.setdefault("roi", {})
        roi_section["rect"] = [int(v) for v in self.rect]
        roi_section["polygon"] = [[int(p[0]), int(p[1])] for p in self.polygon]

        with open(path, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)
        return True

    def draw_roi(self, frame: np.ndarray, color=(0, 255, 0), thickness: int = 2) -> None:
        if len(self.polygon) >= 3:
            pts = np.array(self.polygon, dtype=np.int32).reshape((-1, 1, 2))
            cv2.polylines(frame, [pts], isClosed=True, color=color, thickness=thickness)
            for px, py in self.polygon:
                cv2.circle(frame, (px, py), 4, color, -1)
        else:
            x1, y1, x2, y2 = self.rect
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, thickness)

        # 拖曳矩形預覽
        if self.mode == "rect" and self.selecting and self.start_pt and self.current_pt:
            cv2.rectangle(frame, self.start_pt, self.current_pt, (0, 255, 255), 2)

        # 多邊形點選預覽
        if self.mode == "polygon" and self.draft_polygon:
            for i, (px, py) in enumerate(self.draft_polygon):
                cv2.circle(frame, (px, py), 5, (0, 255, 255), -1)
                if i > 0:
                    prev = tuple(self.draft_polygon[i - 1])
                    cv2.line(frame, prev, (px, py), (0, 255, 255), 2)
            if self.hover_pt is not None:
                cv2.line(frame, tuple(self.draft_polygon[-1]), self.hover_pt, (255, 255, 0), 1)