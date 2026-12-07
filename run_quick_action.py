import time
from actions.os_executor import OSExecutor


def main():
    executor = OSExecutor(config_path="config/gestures.yaml")

    print("=== 3 秒後開始測試 OSExecutor 動作執行 ===")
    for i in range(3, 0, -1):
        print(f"{i}...")
        time.sleep(1)

    # 1. 測試狀態提示與 gestures.yaml 中的已啟用動作（視需要改成你設定檔裡的鍵名）
    test_actions = ["MODE_ACTIVATED", "SWIPE_RIGHT", "PEACE", "MODE_DEACTIVATED"]
    for act in test_actions:
        res = executor.execute_action(act)
        print(f"動作 [{act}] -> 回傳結果：{res}")
        time.sleep(1.0)

    # 2. 測試捲動（scroll_dy 為正負微幅位移，依 gestures.yaml 的 gain 計算 ticks）
    scrolled = executor.execute_scroll(scroll_dy=0.05)
    print(f"捲動測試 -> 是否執行：{scrolled}")


if __name__ == "__main__":
    main()
