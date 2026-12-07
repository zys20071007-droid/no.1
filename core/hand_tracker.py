import os
import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]


class HandTracker:
    def __init__(
        self,
        max_num_hands: int = 2,
        min_detection_confidence: float = 0.7,
        min_tracking_confidence: float = 0.6,
        model_path: str = "models/hand_landmarker.task",
    ):
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"找不到模型檔: {model_path}")

        base_options = python.BaseOptions(model_asset_path=model_path)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.IMAGE,
            num_hands=max_num_hands,
            min_hand_detection_confidence=min_detection_confidence,
            min_hand_presence_confidence=min_tracking_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self.landmarker = vision.HandLandmarker.create_from_options(options)

    def detect(self, bgr_frame):
        """
        回傳:
          hands_data: [{"handedness": "Left"/"Right", "landmarks": [(x, y, z), ...]}, ...]
          raw_results: HandLandmarker 原始結果
        """
        if bgr_frame is None or bgr_frame.size == 0:
            return [], None

        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        results = self.landmarker.detect(mp_image)

        hands_data = []
        if results.hand_landmarks:
            for idx, hand_lms in enumerate(results.hand_landmarks):
                pts = [(lm.x, lm.y, lm.z) for lm in hand_lms]
                label = "Unknown"
                if results.handedness and idx < len(results.handedness) and results.handedness[idx]:
                    label = results.handedness[idx][0].category_name
                hands_data.append({
                    "handedness": label,
                    "landmarks": pts,
                })

        return hands_data, results

    def draw_landmarks(self, target_frame, results, offset=(0, 0), crop_shape=(0, 0)):
        if not results or not results.hand_landmarks:
            return
        ox, oy = offset
        ch, cw = crop_shape[:2]
        for hand_lms in results.hand_landmarks:
            pts = [(int(ox + lm.x * cw), int(oy + lm.y * ch)) for lm in hand_lms]
            for start_idx, end_idx in HAND_CONNECTIONS:
                cv2.line(target_frame, pts[start_idx], pts[end_idx], (255, 200, 0), 2)
            for gx, gy in pts:
                cv2.circle(target_frame, (gx, gy), 3, (0, 255, 255), -1)

    def close(self):
        self.landmarker.close()