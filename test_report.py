# test_report.py
# 最终稳定测试版

import os
import json
import numpy as np
from report_generator import ReportGenerator


def generate_realistic_gsr_data():
    np.random.seed(42)
    time_points = list(range(0, 1801))

    gsr = []
    anxiety = []
    for t in time_points:
        if t < 480:
            val = 920 + np.random.normal(0, 18)
            anx = 85 + np.random.normal(0, 5)
        elif t < 1380:
            val = 920 - (t - 480) * 0.48 + np.random.normal(0, 14)
            anx = 85 - (t - 480) * 0.055 + np.random.normal(0, 4)
        else:
            val = 438 + np.random.normal(0, 9)
            anx = 32 + np.random.normal(0, 3)

        val = max(385, min(975, val))
        anx = max(28, min(95, anx))

        gsr.append(round(val, 2))
        anxiety.append(round(anx, 1))

    return gsr, anxiety


def create_test_data():
    print("🚀 正在生成30分钟真实模拟GSR数据...")

    gsr, anxiety = generate_realistic_gsr_data()

    arousal_history = []
    for i in range(10):
        idx = i * 150 + 50
        initial_anxiety = round(anxiety[idx], 1)
        delta = round(8 + i * 2.2 + np.random.normal(0, 2), 1)
        arousal_history.append((initial_anxiety, delta))

    test_profile = {"arousal_history": arousal_history}

    profile_path = "user_profiles/user_001_profile.json"
    os.makedirs("user_profiles", exist_ok=True)

    with open(profile_path, "w", encoding="utf-8") as f:
        json.dump(test_profile, f, ensure_ascii=False, indent=2)

    print(f"✅ 测试数据已生成 → {profile_path}")
    return profile_path


def main():
    print("=" * 60)
    print("🚀 开始测试 ReportGenerator 模块")
    print("=" * 60)

    create_test_data()

    print("\n📄 正在生成PDF报告...")
    report = ReportGenerator(user_id="user_001")  # 关键：只传 user_id
    report.generate_pdf()

    print("\n🎉 测试结束！请查看 reports 文件夹")


if __name__ == "__main__":
    main()