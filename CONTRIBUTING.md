# 智聆音愈协作规范

> 最后更新：2026-05-19

---

## 1. 分支管理

### 分支结构
```
main          ← 稳定版本，只接受 PR 合并
  ↑
dev           ← 开发主分支，两人共同维护
  ↑
feature/xxx   ← 功能分支（个人开发用）
```

### 分支命名规范
```
feature/gsr-sensor     # GSR传感器模块
feature/web-ui         # Web界面开发
feature/model-opt      # 模型优化
feature/music-gen      # 音乐生成
bugfix/xxx             # Bug修复
```

### 工作流程
```
1. 从 dev 创建功能分支
2. 在自己的分支开发、提交（保持原子提交）
3. 开发完成后，提 Pull Request 到 dev
4. 另一人 Code Review 后合并
5. 合并完成后删除功能分支
```

---

## 2. 提交规范

### 提交信息格式
```
<type>: <subject>

<body>
```

**Type 类型：**
| Type | 说明 |
|------|------|
| feat | 新功能 |
| fix | Bug修复 |
| docs | 文档更新 |
| style | 代码格式（不影响运行） |
| refactor | 重构（不修复不新增） |
| perf | 性能优化 |
| test | 测试相关 |
| chore | 构建/工具更新 |

**示例：**
```
feat: 添加GSR传感器数据采集模块

- 实现sensor_reader.py
- 添加基础滤波算法
- 编写README使用说明
```

---

## 3. 代码规范

### Python 代码风格
- 使用 **Black** 自动格式化（已配置 `pyproject.toml`）
- 使用 **isort** 整理导入顺序

**运行命令：**
```bash
# 格式化代码
black .

# 整理导入
isort .

# 一次性执行
isort . && black .
```

### 导入顺序（isort 自动处理）
```python
# 1. 标准库
import os
import sys
from datetime import datetime

# 2. 第三方库
import torch
import flask
from flask import Flask

# 3. 本地导入
from models import FeelTransformer
from sensor_reader import GSRSensor
```

### 命名规范
```python
# 变量/函数：小写下划线
user_name = "张三"
def calculate_anxiety():

# 类名：大写驼峰
class MusicGenerator:
class UserProfile:

# 常量：全大写下划线
MAX_SAMPLE_RATE = 44100
API_TIMEOUT = 30

# 私有变量/方法：单下划线前缀
def _internal_function():
self._cache = {}
```

---

## 4. 模块分工

### 你负责（前端/界面）
```
web/
  ├── app.py              # Flask应用主文件
  ├── templates/          # HTML模板
  └── static/             # CSS/JS静态资源

report_generator.py       # 报告生成（界面部分）
```

### 学长负责（后端/模型）
```
sensor_reader.py          # GSR传感器读取
Autoformer/               # 时序预测模型
models/                   # FeelTransformer等
music_controller.py       # 音乐控制
feature_extractor.py      # 特征提取
```

### 共同维护
```
main.py                   # 主入口
requirements.txt          # 依赖管理
pyproject.toml           # 开发工具配置
```

---

## 5. 接口约定

### 模块间调用规范
```python
# 通过约定好的函数接口调用，不直接访问内部实现

# sensor_reader.py 提供
def read_gsr_data(duration: int) -> list:
    """读取GSR数据，返回电压值列表"""

def calculate_anxiety_score(data: list) -> float:
    """计算焦虑分数，返回0-100的数值"""

# 调用示例
from sensor_reader import read_gsr_data, calculate_anxiety_score

gsr_data = read_gsr_data(duration=30)
anxiety = calculate_anxiety_score(gsr_data)
```

### 数据文件路径
```python
# 统一使用相对路径，相对于项目根目录
DATA_DIR = "data/"
USER_PROFILES = "user_profiles/"
OUTPUT_DIR = "output/"
```

---

## 6. 测试要求

### 本地测试
```bash
# 运行前先测试主要模块
python -c "from sensor_reader import read_gsr_data; print('OK')"
python -c "from models import FeelTransformer; print('OK')"
python -c "from web.app import app; print('OK')"
```

### 提PR前必做
- [ ] 代码通过 `black .` 格式化
- [ ] 代码通过 `isort .` 整理
- [ ] 主要模块 import 测试通过
- [ ] 无新增的 lint 警告

---

## 7. 通信约定

| 场景 | 工具 |
|------|------|
| 日常沟通 | 飞书群 |
| 代码问题 | GitHub Issues / 飞书 |
| 接口变更 | 飞书文档更新 + @对方 |
| 重要决策 | 线下/视频讨论 |

---

## 8. 常见问题

**Q: 分支冲突怎么办？**
```
1. 先拉取最新 dev
2. 合并到自己的分支
3. 手动解决冲突
4. 测试通过后再提PR
```

**Q: 大文件无法提交？**
```
检查 .gitignore 是否包含该文件类型
大模型文件建议放到云盘，代码只提交路径配置
```

**Q: 学长改了我的代码怎么办？**
```
正常现象，说明在Code Review
有异议直接在PR评论区沟通
```

---

*有问题直接在飞书群里问，不要憋着*
