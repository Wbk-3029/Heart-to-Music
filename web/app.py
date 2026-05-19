# web/app.py

from flask import Flask, render_template, Response, send_file, jsonify, request
import json
import time
import traceback
from pathlib import Path
import math
import numpy as np
import global_state
from report_generator import ReportGenerator

BASE_DIR = Path(__file__).parent.resolve()
PROJECT_ROOT = BASE_DIR.parent
REPORT_DIR = PROJECT_ROOT / 'reports'
REPORT_DIR.mkdir(parents=True, exist_ok=True)

app = Flask(
    __name__,
    template_folder=str(BASE_DIR / 'templates'),
    static_folder=str(BASE_DIR / 'static')
)


def convert_to_serializable(obj):
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, (np.integer, np.floating)):
        return obj.item()
    elif isinstance(obj, np.bool_):
        return bool(obj)
    elif isinstance(obj, float) and math.isnan(obj):
        return None
    elif isinstance(obj, float) and math.isinf(obj):
        return None
    return obj


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/stream')
def stream():
    def event_stream():
        while True:
            try:
                raw_data = {
                    "gsr": round(global_state.data.get("latest_gsr", 420.0), 2),
                    "anxiety": round(global_state.data.get("latest_anxiety_index", 29.0), 1),
                    "status": global_state.data.get("current_status_text", "Relaxed"),
                    "music": global_state.data.get("current_music_strategy", "等待音乐生成..."),
                    "playing": global_state.data.get("current_music_title", "等待音乐生成..."),
                    "player_state": global_state.data.get("player_state", "idle"),
                    "last_error": global_state.data.get("last_error", ""),
                }

                data = {k: convert_to_serializable(v) for k, v in raw_data.items()}
                yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

            except Exception as e:
                print(f"❌ [STREAM ERROR] {e}")
                print(traceback.format_exc())
                err = {"error": str(e)}
                yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n"

            time.sleep(0.5)

    return Response(
        event_stream(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Access-Control-Allow-Origin": "*",
        }
    )


@app.route('/debug')
def debug():
    return jsonify({k: convert_to_serializable(v) for k, v in global_state.data.items()})


@app.route('/generate_report', methods=['POST'])
def generate_report():
    try:
        payload = request.get_json(silent=True) or {}
        user_id = payload.get("user_id", "user_001")

        generator = ReportGenerator(user_id=user_id)
        pdf_path = generator.generate_pdf()

        if not pdf_path:
            return jsonify({"ok": False, "error": "没有可用于生成报告的数据"}), 400

        rel_path = Path(pdf_path).resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
        return jsonify({
            "ok": True,
            "message": "报告生成成功",
            "path": rel_path,
            "url": f"/open_report/{rel_path}"
        })
    except Exception as e:
        print("❌ generate_report error:", e)
        print(traceback.format_exc())
        return jsonify({"ok": False, "error": str(e)}), 500


@app.route('/reports')
def list_reports():
    files = []
    for p in REPORT_DIR.rglob("*.pdf"):
        rel_path = p.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
        files.append({
            "name": p.name,
            "relative_path": rel_path,
            "url": f"/open_report/{rel_path}"
        })

    files.sort(key=lambda x: x["name"], reverse=True)
    return jsonify({"reports": files})


@app.route('/open_report/<path:relative_path>')
def open_report(relative_path):
    target = (PROJECT_ROOT / relative_path).resolve()

    # 防止越界访问
    if PROJECT_ROOT.resolve() not in target.parents and target != PROJECT_ROOT.resolve():
        return "非法路径", 400

    if not target.exists() or not target.is_file():
        return "报告不存在", 404

    return send_file(target, as_attachment=False)


if __name__ == '__main__':
    app.run(
        debug=True,
        use_reloader=False,
        threaded=True,
        port=5000
    )