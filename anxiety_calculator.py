# anxiety_calculator.py

import os
import pickle
import torch
import numpy as np
from feature_extractor import extract_gsr_features

try:
    from models.FeelTransformer import FeelTransformer
except Exception:
    FeelTransformer = None


class Configs:
    def __init__(self):
        self.seq_len = 512
        self.label_len = 0
        self.pred_len = 0
        self.output_attention = False
        self.enc_in = 1
        self.dec_in = 1
        self.c_out = 1
        self.d_model = 512
        self.n_heads = 8
        self.e_layers = 2
        self.d_layers = 1
        self.d_ff = 2048
        self.dropout = 0.0
        self.factor = 5
        self.activation = 'gelu'
        self.embed = 'timeF'
        self.freq = 'h'
        self.distil = True
        self.device = 'cpu'
        self.moving_avg = 25
        self.features = 'M'
        self.inverse = False
        self.stacks = 2
        self.auto = False
        self.num_kernels = 6
        self.p_hidden_dims = [64, 64]


class AnxietyCalculator:
    def __init__(
        self,
        model_path="feel_transformer_trained.pth",
        scaler_path="gsr_scaler.pkl"
    ):
        self.model_path = model_path
        self.scaler_path = scaler_path
        self.use_ai = False
        self.model = None
        self.last_score = None
        self.scaler = None

        self._load_scaler()
        self._load_model()

    def _load_scaler(self):
        if os.path.exists(self.scaler_path):
            try:
                with open(self.scaler_path, "rb") as f:
                    self.scaler = pickle.load(f)
                print(f"✅ 训练用 scaler 已加载！（文件: {self.scaler_path}）")
            except Exception as e:
                print(f"⚠️ scaler 加载失败: {e}，将使用窗口内标准化")
                self.scaler = None
        else:
            print("⚠️ 未检测到 gsr_scaler.pkl，将使用窗口内标准化")

    def _load_model(self):
        if os.path.exists(self.model_path) and FeelTransformer is not None:
            try:
                self.configs = Configs()
                self.model = FeelTransformer(self.configs)
                self.model.load_state_dict(torch.load(self.model_path, map_location='cpu'))
                self.model.eval()
                self.use_ai = True
                print(f"✅ FeelTransformer AI 模型已加载！（文件: {self.model_path}）")
            except Exception as e:
                print(f"⚠️ 模型加载失败: {e}，将使用规则兜底模式")
                self.use_ai = False
        else:
            print("⚠️ 未检测到可用 AI 模型，将使用规则兜底模式")

    def _classify_level(self, anxiety_score: float) -> str:
        if anxiety_score >= 80:
            return "High Stress"
        elif anxiety_score >= 60:
            return "Anxious"
        elif anxiety_score >= 40:
            return "Mild Stress"
        elif anxiety_score >= 20:
            return "Relaxed"
        return "Very Relaxed"

    def _fallback_score(self, features) -> float:
        """
        更保守的规则兜底，避免轻易饱和到 100
        """
        mean_val = float(features[0])
        std_val = float(features[1])
        range_val = float(features[4])

        score = (
            (mean_val - 350.0) * 0.18 +
            std_val * 1.2 +
            range_val * 0.08
        )

        score = max(0.0, min(100.0, score))
        return float(score)

    def _smooth(self, score: float) -> float:
        if self.last_score is None:
            self.last_score = score
            return score

        smoothed = 0.8 * self.last_score + 0.2 * score
        self.last_score = smoothed
        return float(smoothed)

    def _normalize_window(self, x_np: np.ndarray) -> np.ndarray:
        """
        优先使用训练阶段保存的 scaler；
        如果没有 scaler，则退回窗口内 z-score 标准化。
        """
        if self.scaler is not None:
            try:
                x_scaled = self.scaler.transform(x_np.reshape(-1, 1)).flatten()
                return x_scaled.astype(np.float32)
            except Exception as e:
                print(f"⚠️ scaler.transform 失败，改用窗口内标准化: {e}")

        mean = float(np.mean(x_np))
        std = float(np.std(x_np))
        x_scaled = (x_np - mean) / (std + 1e-6)
        return x_scaled.astype(np.float32)

    def _calibrate_model_output(self, raw_output: float) -> float:
        """
        将模型原始输出压缩映射到 0~100。
        这里先使用 sigmoid 压缩，避免大量值被直接截断成 100。
        20.0 是经验温度，可后续根据实际输出再微调。
        """
        score = 100.0 / (1.0 + np.exp(-raw_output / 20.0))
        return float(score)

    def calculate_anxiety_index(self, window):
        if window is None or len(window) == 0:
            return 29.0, "Relaxed"

        x_np = np.array(window, dtype=np.float32)
        if np.any(np.isnan(x_np)) or np.any(np.isinf(x_np)):
            return 29.0, "Relaxed"

        features = extract_gsr_features(x_np.tolist())
        print(
            f"📊 GSR 特征: "
            f"Mean={features[0]:.2f}, Std={features[1]:.2f}, Range={features[4]:.2f}"
        )

        raw_score = None

        if self.use_ai and self.model is not None:
            try:
                x_norm = self._normalize_window(x_np)
                x = torch.from_numpy(x_norm).float().unsqueeze(0).unsqueeze(-1)

                with torch.no_grad():
                    raw_output = float(self.model(x).item())

                print(f"🤖 模型原始输出: {raw_output:.6f}")

                raw_score = self._calibrate_model_output(raw_output)
                print(f"🎯 映射后焦虑分数(未平滑): {raw_score:.2f}")

            except Exception as e:
                print(f"⚠️ AI 推理失败，改用规则兜底: {e}")
                raw_score = self._fallback_score(features)
                print(f"🛟 规则兜底分数(未平滑): {raw_score:.2f}")
        else:
            raw_score = self._fallback_score(features)
            print(f"🛟 规则兜底分数(未平滑): {raw_score:.2f}")

        raw_score = max(0.0, min(100.0, float(raw_score)))
        anxiety_score = round(self._smooth(raw_score), 1)
        level = self._classify_level(anxiety_score)

        print(f"📈 平滑后焦虑分数: {anxiety_score:.1f} | 等级: {level}")
        return anxiety_score, level