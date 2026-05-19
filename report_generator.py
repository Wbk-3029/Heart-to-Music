# report_generator.py

import os
import json
from datetime import datetime

import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import linregress
from fpdf import FPDF

plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'KaiTi', 'Arial']
plt.rcParams['axes.unicode_minus'] = False


class ReportGenerator:
    def __init__(self, user_id="user_001", profile_path=None):
        if profile_path:
            self.profile_path = profile_path
            self.user_id = os.path.basename(profile_path).replace("_profile.json", "")
        else:
            self.user_id = user_id
            self.profile_path = f"user_profiles/{user_id}_profile.json"

        self.report_dir = f"reports/{self.user_id}"
        os.makedirs(self.report_dir, exist_ok=True)
        os.makedirs("user_profiles", exist_ok=True)

    def load_data(self):
        if os.path.exists(self.profile_path):
            with open(self.profile_path, "r", encoding="utf-8") as f:
                return json.load(f)
        print(f"⚠️ 未找到档案文件: {self.profile_path}")
        return {"arousal_history": []}

    def generate_trend_plot(self, history):
        if not history:
            return None

        sessions = np.arange(1, len(history) + 1)
        deltas = np.array([d for _, d in history], dtype=np.float32)

        plt.figure(figsize=(9, 5.5))
        plt.plot(sessions, deltas, marker='o', linestyle='-', linewidth=2.5)
        plt.axhline(y=0, color='red', linestyle='--', alpha=0.6)
        plt.xlabel("会话编号")
        plt.ylabel("焦虑下降率 (%)")
        plt.title(f"用户 {self.user_id} 接受式音乐治疗效果趋势")
        plt.grid(True, alpha=0.3)

        img_path = os.path.join(self.report_dir, "trend.png")
        plt.savefig(img_path, dpi=300, bbox_inches='tight')
        plt.close()
        return img_path

    def generate_intelligent_analysis(self, history):
        if not history:
            return "暂无干预记录，无法生成分析。"

        deltas = np.array([d for _, d in history], dtype=np.float32)
        mean_delta = float(np.mean(deltas))
        std_delta = float(np.std(deltas))
        max_delta = float(np.max(deltas))

        slope, _, r_value, _, _ = linregress(range(len(deltas)), deltas)
        r_squared = float(r_value ** 2)

        if mean_delta > 20:
            effect = "显著"
            suggestion = "系统已达到较明显的改善效果，建议继续保持规律使用。"
        elif mean_delta > 15:
            effect = "良好"
            suggestion = "治疗效果较稳定，系统对个体反应已有一定适配。"
        elif mean_delta > 10:
            effect = "中等"
            suggestion = "已有一定效果，建议优化高焦虑阶段的音乐匹配强度。"
        else:
            effect = "一般"
            suggestion = "当前效果较弱，建议后续补充更多训练数据并优化焦虑估计模型。"

        analysis = f"""智能分析结果（用户 {self.user_id}）：

• 平均下降率：{mean_delta:.1f}%（标准差 {std_delta:.1f}%）
• 最佳单次下降：{max_delta:.1f}%
• 趋势斜率：{slope:.3f}（R² = {r_squared:.3f}）
• 临床意义：{effect}效果

优化建议：{suggestion}"""
        return analysis

    def generate_pdf(self):
        data = self.load_data()
        history = data.get("arousal_history", [])

        if len(history) == 0:
            print("❌ 无干预记录，无法生成报告")
            return None

        img_path = self.generate_trend_plot(history)
        analysis_text = self.generate_intelligent_analysis(history)

        pdf_filename = f"therapy_report_{datetime.now():%Y%m%d_%H%M}.pdf"
        pdf_path = os.path.join(self.report_dir, pdf_filename)

        pdf = FPDF()
        pdf.add_page()

        font_name = "Arial"
        try:
            pdf.add_font('msyh', '', 'C:/Windows/Fonts/msyh.ttc', uni=True)
            font_name = "msyh"
        except Exception:
            font_name = "Arial"

        pdf.set_font(font_name, '', 16)
        pdf.cell(0, 10, f"接受式音乐治疗临床会话报告 - 用户 {self.user_id}", ln=1, align='C')
        pdf.ln(8)

        pdf.set_font(font_name, '', 12)
        pdf.cell(0, 8, f"生成时间：{datetime.now():%Y-%m-%d %H:%M}", ln=1)
        pdf.cell(0, 8, f"总会话次数：{len(history)}", ln=1)
        pdf.ln(10)

        if img_path and os.path.exists(img_path):
            pdf.image(img_path, x=15, w=180)
            pdf.ln(12)

        pdf.set_font(font_name, '', 14)
        pdf.cell(0, 10, "智能分析结果：", ln=1)

        pdf.set_font(font_name, '', 12)
        pdf.multi_cell(0, 8, analysis_text)

        pdf.output(pdf_path)
        print(f"✅ 用户 {self.user_id} 报告生成完成！")
        print(f"   文件路径：{pdf_path}")
        return pdf_path