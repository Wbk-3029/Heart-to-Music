# sensor_reader.py

import os
import time
import numpy as np
import serial
from scipy import signal
import scipy.stats as stats


class SensorReader:
    def __init__(self, port=None, baudrate=None, window_size=512):
        # 优先使用传入参数，其次环境变量，最后默认值
        self.port = port or os.getenv("GSR_PORT", 'COM4')
        self.baudrate = baudrate or int(os.getenv("GSR_BAUDRATE", "115200"))
        self.window_size = window_size
        self.ser = None

        self.gsr_window = []
        self.baseline = 480.0

        # Butterworth 低通滤波器
        self.cutoff = 1.0
        self.fs = 20.0
        self.order = 4
        self.b, self.a = signal.butter(
            self.order,
            self.cutoff / (self.fs / 2),
            btype='low'
        )

        # 模拟模式参数
        self.session_step = 0
        self.demo_cycle_length = 800     # 一个完整 demo 周期约 400 秒

        self.connect()

    def connect(self):
        try:
            self.ser = serial.Serial(self.port, self.baudrate, timeout=1)
            print(f"✅ GSR 传感器已成功连接（端口: {self.port}）")
        except Exception as e:
            print(f"⚠️ 无法打开串口 {self.port}: {e}")
            print("   → 自动进入 GSR 模拟模式（动态演示模式）")
            self.ser = None

    def _get_simulated_anxiety(self) -> float:
        """
        根据当前模拟阶段，直接返回预期焦虑分数(0-100)。
        用于演示模式：绕过 AI 模型对 512 点窗口的慢速响应，
        让前端能快速看到明显的焦虑变化曲线。
        """
        s = self.session_step
        cycle = self.demo_cycle_length
        phase = s % cycle

        if phase < 60:                     # 0-30s: 快速上升到高焦虑
            return 50.0 + phase * 0.5      # 50 -> 80
        elif phase < 200:                  # 30-100s: 高焦虑波动期
            return 75.0 + np.sin(phase * 0.15) * 8.0  # 67-83 波动
        elif phase < 500:                  # 100-250s: 逐渐恢复
            progress = (phase - 200) / 300.0
            return 75.0 - progress * 55.0  # 75 -> 20
        else:                              # 250s+: 平稳放松
            return 20.0 + np.sin(phase * 0.05) * 3.0  # 17-23

    def _simulate_gsr(self) -> float:
        """
        动态演示模式：模拟一个完整的 "高焦虑 → 音乐干预 → 恢复 → 平稳" 周期。
        GSR 值与焦虑分数对应，用于填充窗口和前端显示。
        """
        self.session_step += 1
        anxiety = self._get_simulated_anxiety()
        s = self.session_step
        cycle = self.demo_cycle_length
        phase = s % cycle

        # 高焦虑期 GSR 高且波动大，平稳期 GSR 低且稳定
        if phase < 200:
            base = 400 + (anxiety - 50) * 1.5
            noise_std = 18.0
        else:
            base = 320 + (anxiety - 20) * 1.5
            noise_std = 6.0

        gsr = base + np.random.normal(0, noise_std)
        return float(np.clip(gsr, 280, 520))

    def read_gsr(self) -> float:
        if self.ser is None:
            value = self._simulate_gsr()
        else:
            try:
                line = self.ser.readline().decode('utf-8').strip()
                value = float(line) if line else 480.0
            except Exception:
                value = 480.0

        self.gsr_window.append(value)
        if len(self.gsr_window) > self.window_size:
            self.gsr_window.pop(0)

        self.baseline = 0.98 * self.baseline + 0.02 * value
        return float(value)

    def get_gsr_window(self):
        if len(self.gsr_window) < self.window_size:
            padded = self.gsr_window[:]
            if len(padded) < self.window_size:
                padded = [self.baseline] * (self.window_size - len(padded)) + padded
            return padded[-self.window_size:]

        raw = np.array(self.gsr_window, dtype=np.float32)
        try:
            filtered = signal.filtfilt(self.b, self.a, raw)
            return filtered.tolist()
        except Exception:
            return raw.tolist()

    def get_features(self):
        if len(self.gsr_window) == 0:
            return np.zeros(8).tolist()

        data = np.array(self.gsr_window, dtype=np.float32)
        diff = np.diff(data) if len(data) > 1 else np.array([0.0], dtype=np.float32)

        features = [
            float(np.mean(data)),
            float(np.std(data)),
            float(np.max(data) - np.min(data)),
            float(np.mean(np.abs(diff))),
            float(np.sum(diff > 5)),
            float(stats.skew(data)) if len(data) > 2 else 0.0,
            float(stats.kurtosis(data)) if len(data) > 3 else 0.0,
            float(self.baseline)
        ]
        return features

    def close(self):
        if self.ser:
            self.ser.close()
            self.ser = None
        print("SensorReader 已关闭")


if __name__ == "__main__":
    reader = SensorReader()
    print("开始测试 GSR 读取...")
    try:
        for i in range(100):
            gsr = reader.read_gsr()
            if i % 10 == 0:
                print(f"{i:03d} | GSR={gsr:.2f}")
            time.sleep(0.05)
    except KeyboardInterrupt:
        pass
    finally:
        reader.close()