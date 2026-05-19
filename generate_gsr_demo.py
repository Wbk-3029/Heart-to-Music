import numpy as np
import csv

# ================== 生成真实模拟GSR数据 ==================
np.random.seed(42)
time = list(range(0, 1801))  # 0~1800秒（30分钟）

gsr = []
for t in time:
    if t < 480:  # 前8分钟：高焦虑
        val = 920 + np.random.normal(0, 18)
    elif t < 1380:  # 中间15分钟：音乐治疗下降
        val = 920 - (t - 480) * 0.48 + np.random.normal(0, 14)
    else:  # 最后7分钟：深度放松
        val = 438 + np.random.normal(0, 9)

    val = max(385, min(975, val))  # 限制合理范围
    gsr.append(round(val, 2))

# ================== 写入CSV文件 ==================
with open('gsr_demo_30min.csv', 'w', newline='', encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['time_seconds', 'gsr_value', 'anxiety_index', 'stage'])

    for i, val in enumerate(gsr):
        anxiety = int((val - 400) / 6)
        anxiety = max(28, min(95, anxiety))
        stage = "高焦虑期" if i < 480 else "治疗中" if i < 1380 else "深度放松期"
        writer.writerow([i, val, anxiety, stage])

print("✅ 生成成功！文件已保存为：gsr_demo_30min.csv")
print("   总时长：30分钟（1800秒），可直接用于演示视频")