import argparse
import csv
import glob
import math
import os
import statistics


def find_latest_log(log_dir: str = "logs") -> str | None:
    pattern = os.path.join(log_dir, "*.csv")
    files = glob.glob(pattern)
    if not files:
        return None
    files.sort(key=os.path.getmtime, reverse=True)
    return files[0]


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    if len(s) == 1:
        return s[0]
    idx = (len(s) - 1) * (pct / 100.0)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (idx - lo)


def analyze_csv(filepath: str) -> None:
    if not os.path.exists(filepath):
        print(f"找不到檔案：{filepath}")
        return

    total_frames = 0
    in_roi_frames = 0
    fps_list: list[float] = []
    latency_list: list[float] = []
    state_counts: dict[str, int] = {}
    action_counts: dict[str, int] = {}
    dynamic_counts: dict[str, int] = {}

    with open(filepath, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_frames += 1

            roi_val = str(row.get("hand_in_roi", "0")).strip()
            if roi_val in ("1", "True", "true"):
                in_roi_frames += 1

            fps_str = str(row.get("fps", "")).strip()
            if fps_str:
                try:
                    fps_val = float(fps_str)
                    if fps_val > 0:
                        fps_list.append(fps_val)
                except ValueError:
                    pass

            state_name = str(row.get("fsm_state", "UNKNOWN")).strip() or "UNKNOWN"
            state_counts[state_name] = state_counts.get(state_name, 0) + 1

            dyn_name = str(row.get("dynamic_event", "")).strip()
            if dyn_name:
                dynamic_counts[dyn_name] = dynamic_counts.get(dyn_name, 0) + 1

            act_name = str(row.get("triggered_action", "")).strip()
            if act_name:
                action_counts[act_name] = action_counts.get(act_name, 0) + 1

            lat_str = str(row.get("end_to_end_ms", "")).strip()
            if lat_str:
                try:
                    latency_list.append(float(lat_str))
                except ValueError:
                    pass

    print("=" * 56)
    print(f"分析檔案：{filepath}")
    print("=" * 56)

    if total_frames == 0:
        print("此 CSV 沒有任何影格紀錄。")
        return

    roi_ratio = (in_roi_frames / total_frames) * 100.0
    print(f"總影格數：{total_frames} | ROI 內影格：{in_roi_frames} ({roi_ratio:.1f}%)")

    print("\n[FPS 統計]")
    if fps_list:
        print(
            f"  平均 FPS：{statistics.mean(fps_list):.2f} | "
            f"中位數：{statistics.median(fps_list):.2f} | "
            f"最低：{min(fps_list):.2f} | 最高：{max(fps_list):.2f}"
        )
    else:
        print("  無有效 FPS 數值")

    print("\n[端到端延遲 end_to_end_ms]")
    if latency_list:
        print(
            f"  樣本數：{len(latency_list)} | "
            f"平均：{statistics.mean(latency_list):.2f} ms | "
            f"P50：{percentile(latency_list, 50):.2f} ms | "
            f"P95：{percentile(latency_list, 95):.2f} ms | "
            f"最大：{max(latency_list):.2f} ms"
        )
    else:
        print("  尚無觸發動作的延遲紀錄（需進入 ACTIVE 並觸發指令後才會產生 end_to_end_ms）")

    print("\n[動作觸發次數]")
    if action_counts:
        for act, cnt in sorted(action_counts.items(), key=lambda x: (-x[1], x[0])):
            print(f"  {act}：{cnt} 次")
    else:
        print("  無觸發動作")

    print("\n[動態手勢事件次數]")
    if dynamic_counts:
        for dyn, cnt in sorted(dynamic_counts.items(), key=lambda x: (-x[1], x[0])):
            print(f"  {dyn}：{cnt} 次")
    else:
        print("  無動態手勢事件")

    print("\n[狀態機影格分布]")
    for st, cnt in sorted(state_counts.items(), key=lambda x: (-x[1], x[0])):
        pct = (cnt / total_frames) * 100.0
        print(f"  {st}：{cnt} 幀 ({pct:.1f}%)")

    print("=" * 56)


def main():
    parser = argparse.ArgumentParser(description="分析 Vision Intent HCI 實驗 CSV 紀錄檔")
    parser.add_argument(
        "--file",
        type=str,
        default="",
        help="指定 CSV 檔案路徑；未指定時自動選取 logs/ 下最新的 CSV",
    )
    parser.add_argument(
        "--log-dir",
        type=str,
        default="logs",
        help="紀錄檔目錄（預設：logs）",
    )
    args = parser.parse_args()

    target = args.file.strip() or find_latest_log(args.log_dir)
    if not target:
        print(f"在 '{args.log_dir}' 找不到任何 .csv 檔案，請先執行 main.py 產生紀錄。")
        return

    analyze_csv(target)


if __name__ == "__main__":
    main()