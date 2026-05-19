# main.py

import os
import time
import threading
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()

from web.app import app
from sensor_reader import SensorReader
from music_controller import MusicController
from anxiety_calculator import AnxietyCalculator
import global_state


# === Demo 配置 ===
# 当 GSR 传感器未连接（模拟模式）时，自动使用较短间隔以便快速演示
# 当连接真实传感器时，建议调回 300/10
MIN_GENERATE_INTERVAL = 60    # 秒：两次音乐生成之间的最短间隔
MIN_SCORE_DELTA = 8           # 分数变化阈值
MAX_HISTORY = 200


def _classify_level(anxiety_score: float) -> str:
    if anxiety_score >= 80:
        return "High Stress"
    elif anxiety_score >= 60:
        return "Anxious"
    elif anxiety_score >= 40:
        return "Mild Stress"
    elif anxiety_score >= 20:
        return "Relaxed"
    return "Very Relaxed"


def background_logic(sensor: SensorReader, music: MusicController):
    calc = AnxietyCalculator()
    is_simulation = (sensor.ser is None)

    if is_simulation:
        print(" 检测到模拟模式：使用快速演示焦虑曲线（绕过 AI 模型慢速响应）")
    else:
        print(" GSR 焦虑音乐疗愈系统（Web 版）已启动！")

    first_generation_done = False

    def trigger_music_generation(score: float, level: str):
        """
        单独线程执行音乐生成/下载/播放，避免阻塞主采样循环
        """
        try:
            result = music.generate_and_play(score, level)
            print(f" generate_and_play 返回结果: {result}")
        except Exception as e:
            global_state.data["last_error"] = str(e)
            global_state.data["player_state"] = "error"
            print(f" 音乐线程错误: {e}")

    while True:
        try:
            # 1) 持续采样，不被音乐生成阻塞
            gsr = sensor.read_gsr()
            window = sensor.get_gsr_window()

            # 模拟模式：直接使用预期的焦虑曲线（绕过 512 点窗口的慢速响应）
            if is_simulation:
                anxiety_score = float(sensor._get_simulated_anxiety())
                level = _classify_level(anxiety_score)
            else:
                anxiety_score, level = calc.calculate_anxiety_index(window)

            # 2) 实时更新全局状态
            global_state.data["latest_gsr"] = float(gsr)
            global_state.data["latest_anxiety_index"] = float(anxiety_score)
            global_state.data["current_status_text"] = str(level)

            global_state.data["anxiety_history"].append(float(anxiety_score))
            if len(global_state.data["anxiety_history"]) > MAX_HISTORY:
                global_state.data["anxiety_history"] = global_state.data["anxiety_history"][-MAX_HISTORY:]

            # 3) 生成调度判断
            now = time.time()
            last_generated_at = float(global_state.data.get("last_generated_at") or 0.0)
            last_generated_level = global_state.data.get("last_generated_level")
            last_generated_score = global_state.data.get("last_generated_score")

            interval_ok = (now - last_generated_at) >= MIN_GENERATE_INTERVAL
            level_changed = (last_generated_level != level)
            score_delta_ok = (
                last_generated_score is None or
                abs(float(anxiety_score) - float(last_generated_score)) >= MIN_SCORE_DELTA
            )

            if is_simulation and sensor.session_step % 20 == 0:
                # 模拟模式下每 10 秒打印一次状态（避免刷屏）
                print(
                    f" 调度判断 | score={anxiety_score:.1f} | level={level} | "
                    f"interval_ok={interval_ok} | level_changed={level_changed} | "
                    f"score_delta_ok={score_delta_ok} | music.generating={music.generating}"
                )
            elif not is_simulation:
                print(
                    f" 调度判断 | score={anxiety_score:.1f} | level={level} | "
                    f"interval_ok={interval_ok} | level_changed={level_changed} | "
                    f"score_delta_ok={score_delta_ok} | first_generation_done={first_generation_done} | "
                    f"music.generating={music.generating}"
                )

            should_generate = False

            # 首次启动强制触发一次
            if not first_generation_done:
                should_generate = True
                print(" 首次启动，强制触发一次音乐生成")
            else:
                should_generate = interval_ok and (level_changed or score_delta_ok)

            # 4) 关键：只启动线程，不阻塞当前采样循环
            if should_generate and not music.generating:
                first_generation_done = True
                global_state.data["last_generated_at"] = now
                global_state.data["last_generated_level"] = level
                global_state.data["last_generated_score"] = float(anxiety_score)

                threading.Thread(
                    target=trigger_music_generation,
                    args=(float(anxiety_score), str(level)),
                    daemon=True
                ).start()

        except Exception as e:
            global_state.data["last_error"] = str(e)
            global_state.data["player_state"] = "error"
            print(f"后台错误: {e}")

        # 采样刷新频率
        time.sleep(0.5)


def main():
    print("=" * 60)
    print("欢迎使用 HeartToMusic • AI 音乐疗愈智能体")
    print("=" * 60)

    user_id = input("\n请输入您的用户编号（例如 user_001）：").strip() or "user_001"
    print(f"当前用户：{user_id}\n")

    # 从环境变量读取GSR端口
    gsr_port = os.getenv("GSR_PORT", "COM4")
    gsr_baudrate = int(os.getenv("GSR_BAUDRATE", "115200"))
    
    sensor = SensorReader(port=gsr_port, baudrate=gsr_baudrate)
    music = MusicController(user_id=user_id)

    logic_thread = threading.Thread(
        target=background_logic,
        args=(sensor, music),
        daemon=True
    )
    logic_thread.start()

    print(" Web 界面已启动 → http://127.0.0.1:5000")
    app.run(debug=True, use_reloader=False, threaded=True, port=5000)


if __name__ == "__main__":
    main()