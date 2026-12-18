import time
from actions.os_executor import OSExecutor


import time
from actions.os_executor import OSExecutor


def main():
    executor = OSExecutor()
    print("3 秒後開始測試動作執行器（請勿移動滑鼠鍵盤）...")
    time.sleep(3)

    print("1. 測試向下捲動...")
    executor.execute_scroll(0.05, now=time.perf_counter())
    time.sleep(0.5)

    print("2. 測試啟動記事本...")
    res = executor.execute_action("LAUNCH_NOTEPAD")
    print("結果：", res)


if __name__ == "__main__":
    main()