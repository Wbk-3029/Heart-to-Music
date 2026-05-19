# global_state.py
data = {
    "latest_gsr": 420.0,
    "latest_anxiety_index": 29.0,
    "current_status_text": "Relaxed",

    "current_music_title": "等待音乐生成...",
    "current_music_strategy": "等待音乐生成...",

    "player_state": "idle",          # idle / generating / submitted / downloading / playing / error
    "last_error": "",
    "last_generated_score": None,
    "last_generated_level": None,
    "last_generated_at": 0.0,

    "anxiety_history": [],
"current_personalization_tags": [],
}