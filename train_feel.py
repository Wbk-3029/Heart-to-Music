# train_feel.py
# 【多受试者合并训练版】自动加载 S2~S17 所有数据，一次性训练

import sys
import os
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from sklearn.preprocessing import StandardScaler
import pickle

sys.path.insert(0, os.path.abspath('.'))

from models.FeelTransformer import FeelTransformer


# ====================== 配置 ======================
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


# ====================== 数据文件夹 ======================
wesad_dir = r"E:\Xiangmu1\HeartToMusic\data\WESAD"

if not os.path.exists(wesad_dir):
    print(f"❌ 数据文件夹不存在: {wesad_dir}")
    sys.exit(1)

# ====================== 合并所有受试者数据 ======================
all_gsr = []
all_labels = []

print("正在加载所有受试者数据（S2 ~ S17）...")

for i in range(2, 18):  # S2 到 S17
    subject = f"S{i}"
    pkl_path = os.path.join(wesad_dir, subject, f"{subject}.pkl")

    if os.path.exists(pkl_path):
        print(f"  加载 {subject} ...")
        with open(pkl_path, 'rb') as f:
            data = pickle.load(f, encoding='latin1')

        gsr = data['signal']['chest']['EDA'][:, 0]
        labels = data['label']

        # 只保留 0-3 类
        valid_mask = labels <= 3
        gsr = gsr[valid_mask]
        labels = labels[valid_mask]

        all_gsr.append(gsr)
        all_labels.append(labels)
    else:
        print(f"  ⚠️ 未找到 {subject}，跳过")

# 合并所有数据
gsr = np.concatenate(all_gsr)
labels = np.concatenate(all_labels)

print(f"合并完成！共 {len(gsr)} 个样本（来自 {len(all_gsr)} 名受试者）")

# 标准化
scaler = StandardScaler()
gsr = scaler.fit_transform(gsr.reshape(-1, 1)).flatten()

# ====================== 窗口切分 ======================
window_size = 512
stride = 256
windows = []
window_labels = []

print("正在生成训练窗口...")
for i in range(0, len(gsr) - window_size, stride):
    window = gsr[i:i + window_size]
    label_mean = np.mean(labels[i:i + window_size])
    anxiety_score = label_mean * 33.3
    windows.append(window)
    window_labels.append(anxiety_score)

windows = np.array(windows)
window_labels = np.array(window_labels)
print(f"生成完成！共 {len(windows)} 个训练窗口")


# ====================== 数据集 & 训练 ======================
class GSRDataset(Dataset):
    def __init__(self, windows, labels):
        self.windows = torch.from_numpy(windows).float().unsqueeze(-1)
        self.labels = torch.from_numpy(labels).float().unsqueeze(-1)

    def __len__(self):
        return len(self.windows)

    def __getitem__(self, idx):
        return self.windows[idx], self.labels[idx]


dataset = GSRDataset(windows, window_labels)
loader = DataLoader(dataset, batch_size=32, shuffle=True)

configs = Configs()
model = FeelTransformer(configs).to("cpu")

# 只训练 anxiety_head
for param in model.parameters():
    param.requires_grad = False
for param in model.anxiety_head.parameters():
    param.requires_grad = True

optimizer = torch.optim.Adam(model.anxiety_head.parameters(), lr=0.001)
criterion = nn.MSELoss()

print("开始训练（多受试者合并数据）...")
num_epochs = 15

for epoch in range(num_epochs):
    model.train()
    loss_sum = 0.0
    for batch_x, batch_y in loader:
        optimizer.zero_grad()
        pred = model(batch_x)
        loss = criterion(pred, batch_y.squeeze(-1))
        loss.backward()
        optimizer.step()
        loss_sum += loss.item()

    avg_loss = loss_sum / len(loader)
    print(f"Epoch {epoch + 1:2d}/{num_epochs} | Loss: {avg_loss:.4f}")

# ====================== 保存 ======================
save_path = "feel_transformer_trained.pth"
torch.save(model.state_dict(), save_path)

with open("gsr_scaler.pkl", "wb") as f:
    pickle.dump(scaler, f)

print(f"\n🎉 训练完成！模型已保存至：{save_path}")
print("✅ scaler 已保存至：gsr_scaler.pkl")
print("现在可以重新运行 main.py，使用更准确的 AI 焦虑模型了！")