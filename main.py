import time
import cv2
import yaml
from core.camera_worker import CameraWorker
from core.roi_manager import ROIManager
from core.hand_tracker import HandTracker
from core.feature_extractor import FeatureExtractor
from core.temporal_analyzer import TemporalAnalyzer
from core.intent_fsm import IntentFSM
from actions.os_executor import OSExecutor
from ui.overlay_dashboard import OverlayDashboard
from benchmark.logger import SessionLogger


def load_config(path: str = "config/settings.yaml") -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def main():
    cfg_path = "config/settings.yaml"
    cfg = load_config(cfg_path)
    cam_cfg = cfg.get("camera", {})
    roi_cfg = cfg.get("roi", {})
    fsm_cfg = cfg.get("fsm", {})

    cam = CameraWorker(
        device_index=cam_cfg.get("device_index", 0),
        width=cam_cfg.get("width", 1280),
        height=cam_cfg.get("height", 720),
    )
    roi = ROIManager(
        rect=roi_cfg.get("rect", [320, 120, 960, 600]),
        polygon=roi_cfg.get("polygon", []),
        config_path=cfg_path,
    )
    tracker = HandTracker(max_num_hands=2)
    extractor = FeatureExtractor()
    analyzer = TemporalAnalyzer()
    fsm = IntentFSM(
        arming_hold_sec=fsm_cfg.get("arming_hold_sec", 0.5),
        cooldown_sec=fsm_cfg.get("cooldown_sec", 0.7),
        idle_timeout_sec=fsm_cfg.get("idle_timeout_sec", 5.0),
        missing_frame_tolerance=fsm_cfg.get("missing_frame_tolerance", 5),
    )
    executor = OSExecutor()
    dashboard = OverlayDashboard()
    logger = SessionLogger(log_dir="logs", prefix="hci_run")
    print(f"紀錄檔已建立：{logger.filepath}")

    if not cam.start():
        logger.close()
        print("無法開啟攝影機，請檢查裝置編號或權限。")
        return

    window_name = "Vision Intent HCI - Pipeline"
    cv2.namedWindow(window_name)
    latest_shape = {"shape": (cam_cfg.get("height", 720), cam_cfg.get("width", 1280), 3)}

    def on_mouse(event, x, y, flags, param):
        status = roi.handle_mouse_event(event, x, y, frame_shape=latest_shape["shape"])
        if status in ("rect_updated", "polygon_updated", "polygon_cleared"):
            saved = roi.save_to_config()
            msg = f"ROI ({status}) Saved" if saved else f"ROI ({status})"
            print(msg)
            dashboard.set_banner(msg, now=time.perf_counter(), duration=1.5)

    cv2.setMouseCallback(window_name, on_mouse)

    prev_time = time.perf_counter()
    fps = 0.0

    try:
        while True:
            frame, capture_ts = cam.get_latest_frame()
            if frame is None:
                time.sleep(0.005)
                continue

            latest_shape["shape"] = frame.shape
            now = time.perf_counter()
            dt = now - prev_time
            if dt > 0:
                fps = 0.9 * fps + 0.1 * (1.0 / dt) if fps > 0 else (1.0 / dt)
            prev_time = now

            cropped, offset = roi.crop_for_inference(frame)
            hands_data, results = tracker.detect(cropped)

            hand_in_roi = False
            static_gesture = "NONE"
            dynamic_event = None
            palm_delta = (0.0, 0.0)

            if hands_data:
                primary_hand = hands_data[0]
                landmarks = primary_hand["landmarks"] if isinstance(primary_hand, dict) else primary_hand
                feat = extractor.extract(landmarks)
                nx, ny = feat["palm_center"]
                ch, cw = cropped.shape[:2]
                gx, gy = roi.to_global_point(nx, ny, cw, ch, offset)
                hand_in_roi = roi.is_point_inside(gx, gy)

                if hand_in_roi:
                    tracker.draw_landmarks(frame, results, offset=offset, crop_shape=cropped.shape)
                    cv2.circle(frame, (gx, gy), 7, (0, 0, 255), -1)
                    temp_out = analyzer.update(feat, now=now)
                    static_gesture = temp_out["static_gesture"]
                    dynamic_event = temp_out["dynamic_event"]
                    palm_delta = temp_out["palm_delta"]
                else:
                    analyzer.reset()
            else:
                analyzer.reset()

            infer_end_ts = time.perf_counter()

            fsm_out = fsm.step(
                hand_in_roi=hand_in_roi,
                static_gesture=static_gesture,
                dynamic_event=dynamic_event,
                palm_delta=palm_delta,
                now=infer_end_ts,
            )

            banner = executor.execute_action(fsm_out["action"])
            action_ts = time.perf_counter() if fsm_out["action"] else None
            if banner:
                dashboard.set_banner(banner, now=infer_end_ts)

            if fsm_out["state"] == "ACTIVE" and fsm_out["scroll_dy"] != 0.0:
                if executor.execute_scroll(fsm_out["scroll_dy"], now=infer_end_ts) and action_ts is None:
                    action_ts = time.perf_counter()

            logger.log_frame(
                capture_ts=capture_ts,
                infer_end_ts=infer_end_ts,
                fps=fps,
                hand_in_roi=hand_in_roi,
                fsm_state=fsm_out["state"],
                static_gesture=static_gesture,
                dynamic_event=dynamic_event,
                triggered_action=fsm_out["action"],
                action_ts=action_ts,
            )

            display_label = dynamic_event if dynamic_event else static_gesture
            dashboard.render(
                frame=frame,
                roi_manager=roi,
                fps=fps,
                state=fsm_out["state"],
                gesture=display_label,
                arm_progress=fsm_out["arm_progress"],
                now=infer_end_ts,
            )

            cv2.imshow(window_name, frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("p"):
                new_mode = roi.toggle_polygon_mode()
                msg = f"ROI Mode: {new_mode.upper()}"
                print(msg)
                dashboard.set_banner(msg, now=time.perf_counter(), duration=1.2)
            elif key == ord("c"):
                roi.clear_reset_roi(reset_rect=True)
                saved = roi.save_to_config()
                msg = "ROI Cleared & Reset" if saved else "ROI Cleared"
                print(msg)
                dashboard.set_banner(msg, now=time.perf_counter(), duration=1.2)
            elif key == ord("q"):
                break
            if cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
                break
    finally:
        logger.close()
        tracker.close()
        cam.stop()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()