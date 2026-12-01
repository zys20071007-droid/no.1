import math


class FeatureExtractor:
    # 指尖與對應近端關節索引
    FINGER_TIPS = [4, 8, 12, 16, 20]
    FINGER_PIPS = [3, 6, 10, 14, 18]

    @staticmethod
    def _dist2d(p1, p2) -> float:
        return math.hypot(p1[0] - p2[0], p1[1] - p2[1])

    def extract(self, landmarks):
        """
        輸入單手 21 個正規化關鍵點 [(x, y, z), ...]
        回傳字典:
          palm_center: (nx, ny) 正規化掌心座標
          palm_scale: 手腕(0) 到中指根部(9) 的 2D 距離
          extended: [thumb, index, middle, ring, pinky] 布林清單
          extended_count: 伸直手指數量 (0~5)
        """
        wrist = landmarks[0]
        middle_mcp = landmarks[9]
        palm_scale = max(self._dist2d(wrist, middle_mcp), 1e-5)

        palm_x = (wrist[0] + middle_mcp[0]) * 0.5
        palm_y = (wrist[1] + middle_mcp[1]) * 0.5

        extended = []
        # 拇指：比較指尖(4)與食指根部(5)距離 vs 拇指關節(3)與食指根部(5)距離（抗手掌旋轉較穩）
        index_mcp = landmarks[5]
        thumb_tip = landmarks[4]
        thumb_ip = landmarks[3]
        thumb_ext = self._dist2d(thumb_tip, index_mcp) > self._dist2d(thumb_ip, index_mcp) * 1.1
        extended.append(thumb_ext)

        # 其餘四指：指尖到手腕距離 > PIP 關節到手腕距離
        for tip_idx, pip_idx in zip(self.FINGER_TIPS[1:], self.FINGER_PIPS[1:]):
            tip = landmarks[tip_idx]
            pip = landmarks[pip_idx]
            is_ext = self._dist2d(tip, wrist) > self._dist2d(pip, wrist) * 1.05
            extended.append(is_ext)

        return {
            "palm_center": (palm_x, palm_y),
            "palm_scale": palm_scale,
            "extended": extended,
            "extended_count": sum(1 for x in extended if x),
        }