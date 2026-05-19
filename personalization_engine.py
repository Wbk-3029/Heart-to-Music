import json
import os
from typing import Any, Dict, List, Tuple


class PersonalizationEngine:
    def __init__(
        self,
        user_id: str,
        preferences_dir: str = "user_preferences",
        profiles_dir: str = "user_profiles"
    ):
        self.user_id = user_id
        self.preferences_dir = preferences_dir
        self.profiles_dir = profiles_dir

        os.makedirs(self.preferences_dir, exist_ok=True)
        os.makedirs(self.profiles_dir, exist_ok=True)

        self.default_preferences_path = os.path.join(
            self.preferences_dir,
            "default_preferences.json"
        )
        self.user_preferences_path = os.path.join(
            self.preferences_dir,
            f"{self.user_id}_preferences.json"
        )
        self.user_profile_path = os.path.join(
            self.profiles_dir,
            f"{self.user_id}_profile.json"
        )

        self.preferences = self._load_preferences()
        self.profile = self._load_profile()

    # -------------------- 基础读写 --------------------

    def _read_json(self, path: str, default: Dict[str, Any]) -> Dict[str, Any]:
        if not os.path.exists(path):
            return default
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default

    def _write_json(self, path: str, data: Dict[str, Any]) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    # -------------------- 默认配置 --------------------

    def _default_preferences(self) -> Dict[str, Any]:
        return {
            "favorite_styles": ["piano", "rain", "ambient"],
            "disliked_styles": [],
            "preferred_tempo": "slow",
            "preferred_duration_sec": 60,
            "preferred_scene": "general",
            "therapy_goal": "reduce_anxiety",
            "sound_preferences": {
                "theta": 0.8,
                "alpha": 0.7,
                "piano": 0.9,
                "rain": 0.8,
                "ocean": 0.6,
                "forest": 0.5,
                "birdsong": 0.2,
                "guitar": 0.6,
                "ambient": 0.8,
                "lofi": 0.4,
                "binaural": 0.5,
                "light_piano": 0.8,
                "soft_nature": 0.7
            },
            "avoid_elements": [],
            "prompt_bias": {
                "warmth": 0.8,
                "nature": 0.8,
                "focus": 0.4,
                "sleepiness": 0.3
            },

            # 新增：歌词偏好层
            "lyric_preferences": {
                "lyric_mode": "soft_lyrics",               # instrumental / soft_lyrics / lyrical
                "lyric_language": "中文",
                "lyric_perspective": "第二人称",
                "theme_candidates": ["陪伴", "接纳", "呼吸", "安全感", "希望"],
                "imagery_pool": ["海风", "夜色", "雨后", "森林", "微光"],
                "effective_keywords": ["慢慢呼吸", "你是安全的", "放松下来", "不用着急"],
                "avoid_keywords": ["绝望", "崩溃", "惩罚", "撕裂", "坠落"],
                "repetition_preference": 0.6,
                "simplicity_preference": 0.8,
                "vocal_presence": 0.35
            }
        }

    def _default_profile(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "arousal_history": [],
            "sessions": []
        }

    # -------------------- 加载与合并 --------------------

    def _load_preferences(self) -> Dict[str, Any]:
        default_prefs = self._default_preferences()

        if not os.path.exists(self.default_preferences_path):
            self._write_json(self.default_preferences_path, default_prefs)

        base = self._read_json(self.default_preferences_path, default_prefs)
        user_prefs = self._read_json(self.user_preferences_path, {})

        merged = {**base, **user_prefs}

        merged["sound_preferences"] = {
            **base.get("sound_preferences", {}),
            **user_prefs.get("sound_preferences", {})
        }
        merged["prompt_bias"] = {
            **base.get("prompt_bias", {}),
            **user_prefs.get("prompt_bias", {})
        }
        merged["lyric_preferences"] = {
            **base.get("lyric_preferences", {}),
            **user_prefs.get("lyric_preferences", {})
        }

        return merged

    def _load_profile(self) -> Dict[str, Any]:
        if not os.path.exists(self.user_profile_path):
            profile = self._default_profile()
            self._write_json(self.user_profile_path, profile)
            return profile
        return self._read_json(self.user_profile_path, self._default_profile())

    def refresh(self) -> None:
        self.preferences = self._load_preferences()
        self.profile = self._load_profile()

    def get_preferences(self) -> Dict[str, Any]:
        return self.preferences

    def get_profile(self) -> Dict[str, Any]:
        return self.profile

    # -------------------- 通用工具 --------------------

    @staticmethod
    def _clamp(value: float, low: float, high: float) -> float:
        return max(low, min(high, value))

    @staticmethod
    def _avg(values: List[float]) -> float:
        return sum(values) / len(values) if values else 0.0

    @staticmethod
    def _normalize_effect(delta: float, user_feedback: int = 0) -> float:
        """
        将会话疗效映射到一个平滑分数：
        - delta: 焦虑下降值，越大越好
        - user_feedback: 0~5，可选主观反馈
        """
        base = float(delta)
        feedback_bonus = max(0, int(user_feedback)) * 1.5
        return base + feedback_bonus

    def _rank_items(
        self,
        items: List[str],
        base_bonus: Dict[str, float],
        history_bonus: Dict[str, float],
        banned: set
    ) -> List[Tuple[str, float]]:
        results = []
        for item in items:
            if item in banned:
                continue
            score = 0.0
            score += base_bonus.get(item, 0.0)
            score += history_bonus.get(item, 0.0)
            results.append((item, score))
        results.sort(key=lambda x: x[1], reverse=True)
        return results

    # -------------------- 历史统计：音乐层 --------------------

    def _history_style_scores(self) -> Dict[str, float]:
        sessions = self.profile.get("sessions", [])
        style_scores: Dict[str, List[float]] = {}

        for session in sessions:
            delta = self._normalize_effect(
                session.get("delta", 0.0),
                session.get("user_feedback", 0)
            )
            tags = session.get("music_style_tags", [])
            for tag in tags:
                style_scores.setdefault(tag, []).append(delta)

        return {tag: self._avg(values) for tag, values in style_scores.items() if values}

    # -------------------- 历史统计：歌词层 --------------------

    def _history_lyric_theme_scores(self) -> Dict[str, float]:
        sessions = self.profile.get("sessions", [])
        theme_scores: Dict[str, List[float]] = {}

        for session in sessions:
            lyric_plan = session.get("lyric_plan", {})
            theme = lyric_plan.get("lyric_theme", "")
            if not theme:
                continue

            delta = self._normalize_effect(
                session.get("delta", 0.0),
                session.get("user_feedback", 0)
            )
            theme_scores.setdefault(theme, []).append(delta)

        return {k: self._avg(v) for k, v in theme_scores.items() if v}

    def _history_lyric_keyword_scores(self) -> Dict[str, float]:
        sessions = self.profile.get("sessions", [])
        keyword_scores: Dict[str, List[float]] = {}

        for session in sessions:
            lyric_plan = session.get("lyric_plan", {})
            keywords = lyric_plan.get("effective_lyric_keywords", [])
            if not isinstance(keywords, list):
                continue

            delta = self._normalize_effect(
                session.get("delta", 0.0),
                session.get("user_feedback", 0)
            )
            for kw in keywords:
                keyword_scores.setdefault(kw, []).append(delta)

        return {k: self._avg(v) for k, v in keyword_scores.items() if v}

    def _history_lyric_mode_scores(self) -> Dict[str, float]:
        sessions = self.profile.get("sessions", [])
        mode_scores: Dict[str, List[float]] = {}

        for session in sessions:
            lyric_plan = session.get("lyric_plan", {})
            mode = lyric_plan.get("lyric_mode", "")
            if not mode:
                continue

            delta = self._normalize_effect(
                session.get("delta", 0.0),
                session.get("user_feedback", 0)
            )
            mode_scores.setdefault(mode, []).append(delta)

        return {k: self._avg(v) for k, v in mode_scores.items() if v}

    def _history_negative_keywords(self) -> Dict[str, float]:
        """
        从低效果会话中汇总需要回避的关键词。
        """
        sessions = self.profile.get("sessions", [])
        negative_scores: Dict[str, List[float]] = {}

        for session in sessions:
            delta = float(session.get("delta", 0.0))
            user_feedback = int(session.get("user_feedback", 0))
            if delta >= 8 and user_feedback >= 3:
                continue

            lyric_plan = session.get("lyric_plan", {})
            keywords = lyric_plan.get("effective_lyric_keywords", [])
            for kw in keywords:
                negative_scores.setdefault(kw, []).append(max(0.0, 8.0 - delta))

        return {k: self._avg(v) for k, v in negative_scores.items() if v}

    # -------------------- 基础策略 --------------------

    def _choose_base_style(self, anxiety_score: float) -> Dict[str, Any]:
        if anxiety_score >= 80:
            return {
                "style_key": "high_stress",
                "base_tags": ["theta", "piano", "rain", "ocean"],
                "target": "strong_relief"
            }
        elif anxiety_score >= 60:
            return {
                "style_key": "anxious",
                "base_tags": ["alpha", "guitar", "forest", "ambient"],
                "target": "guided_relief"
            }
        elif anxiety_score >= 40:
            return {
                "style_key": "mild_stress",
                "base_tags": ["ambient", "birdsong", "piano"],
                "target": "gentle_relief"
            }
        else:
            return {
                "style_key": "relaxed",
                "base_tags": ["lofi", "light_piano", "soft_nature"],
                "target": "maintain_relaxation"
            }

    def _choose_base_lyric_strategy(self, anxiety_score: float) -> Dict[str, Any]:
        if anxiety_score >= 80:
            return {
                "lyric_mode": "soft_lyrics",
                "theme_candidates": ["安全感", "陪伴", "呼吸", "放下警觉"],
                "emotional_arc": "从紧张到安稳，再到慢慢放松",
                "imagery_keywords": ["海风", "夜色", "雨后", "微光", "温暖房间"],
                "base_keywords": ["慢慢呼吸", "你是安全的", "不用着急", "我会陪着你"]
            }
        elif anxiety_score >= 60:
            return {
                "lyric_mode": "soft_lyrics",
                "theme_candidates": ["接纳", "陪伴", "呼吸", "回到身体"],
                "emotional_arc": "从不安到被接住，再到恢复平静",
                "imagery_keywords": ["森林", "风声", "晨光", "树影", "湖面"],
                "base_keywords": ["慢一点", "把心放下来", "回到呼吸里", "你并不孤单"]
            }
        elif anxiety_score >= 40:
            return {
                "lyric_mode": "soft_lyrics",
                "theme_candidates": ["轻松", "舒缓", "安静", "微光"],
                "emotional_arc": "从轻微紧绷到舒展平稳",
                "imagery_keywords": ["清晨", "微风", "云层", "远山", "光线"],
                "base_keywords": ["慢慢放松", "轻轻呼吸", "让身体安静下来"]
            }
        else:
            return {
                "lyric_mode": "instrumental",
                "theme_candidates": ["保持平静", "延续放松", "安心休息"],
                "emotional_arc": "维持平稳、避免额外刺激",
                "imagery_keywords": ["夜色", "月光", "柔光", "静海"],
                "base_keywords": ["保持安稳", "慢慢休息", "轻轻睡去"]
            }

    # -------------------- 生成个性化计划 --------------------

    def build_personalized_plan(self, anxiety_score: float, level: str) -> Dict[str, Any]:
        self.refresh()

        prefs = self.preferences
        style_history_scores = self._history_style_scores()
        theme_history_scores = self._history_lyric_theme_scores()
        keyword_history_scores = self._history_lyric_keyword_scores()
        mode_history_scores = self._history_lyric_mode_scores()
        negative_keyword_scores = self._history_negative_keywords()

        base = self._choose_base_style(anxiety_score)
        base_lyric = self._choose_base_lyric_strategy(anxiety_score)

        sound_preferences = prefs.get("sound_preferences", {})
        favorite_styles = set(prefs.get("favorite_styles", []))
        disliked_styles = set(prefs.get("disliked_styles", []))
        avoid_elements = set(prefs.get("avoid_elements", []))
        prompt_bias = prefs.get("prompt_bias", {})

        lyric_prefs = prefs.get("lyric_preferences", {})
        lyric_language = lyric_prefs.get("lyric_language", "中文")
        lyric_perspective = lyric_prefs.get("lyric_perspective", "第二人称")

        # -------- 音乐风格打分 --------
        scored_tags = []
        for tag in base["base_tags"]:
            score = 0.0
            score += sound_preferences.get(tag, 0.5) * 2.0
            if tag in favorite_styles:
                score += 1.0
            if tag in disliked_styles:
                score -= 2.0
            score += style_history_scores.get(tag, 0.0) * 0.08
            scored_tags.append((tag, score))

        scored_tags.sort(key=lambda x: x[1], reverse=True)
        final_tags = [tag for tag, score in scored_tags if score >= -0.5]
        if not final_tags:
            final_tags = base["base_tags"][:2]

        # -------- 歌词主题打分 --------
        base_theme_candidates = base_lyric["theme_candidates"]
        user_theme_candidates = lyric_prefs.get("theme_candidates", [])
        all_theme_candidates = list(dict.fromkeys(base_theme_candidates + user_theme_candidates))

        theme_base_bonus = {theme: 1.0 for theme in base_theme_candidates}
        theme_history_bonus = {theme: score * 0.06 for theme, score in theme_history_scores.items()}

        ranked_themes = self._rank_items(
            items=all_theme_candidates,
            base_bonus=theme_base_bonus,
            history_bonus=theme_history_bonus,
            banned=set()
        )
        lyric_theme = ranked_themes[0][0] if ranked_themes else base_theme_candidates[0]

        # -------- 歌词关键词打分 --------
        default_positive_keywords = lyric_prefs.get("effective_keywords", [])
        base_keywords = base_lyric["base_keywords"]
        candidate_keywords = list(dict.fromkeys(base_keywords + default_positive_keywords))

        keyword_base_bonus = {kw: 1.0 for kw in base_keywords}
        keyword_history_bonus = {kw: score * 0.05 for kw, score in keyword_history_scores.items()}

        avoid_lyric_keywords = set(lyric_prefs.get("avoid_keywords", []))
        for kw, neg_score in negative_keyword_scores.items():
            if neg_score >= 4.0:
                avoid_lyric_keywords.add(kw)

        ranked_keywords = self._rank_items(
            items=candidate_keywords,
            base_bonus=keyword_base_bonus,
            history_bonus=keyword_history_bonus,
            banned=avoid_lyric_keywords
        )
        effective_lyric_keywords = [kw for kw, _ in ranked_keywords[:6]]
        if not effective_lyric_keywords:
            effective_lyric_keywords = base_keywords[:4]

        # -------- 歌词模式选择 --------
        default_mode = lyric_prefs.get("lyric_mode", base_lyric["lyric_mode"])
        ranked_modes = sorted(
            mode_history_scores.items(),
            key=lambda x: x[1],
            reverse=True
        )
        best_history_mode = ranked_modes[0][0] if ranked_modes else default_mode

        if anxiety_score < 30:
            lyric_mode = "instrumental"
        else:
            lyric_mode = best_history_mode or default_mode

        # -------- 其它歌词参数 --------
        imagery_pool = lyric_prefs.get("imagery_pool", [])
        imagery_keywords = list(dict.fromkeys(base_lyric["imagery_keywords"] + imagery_pool))[:5]

        repetition_preference = self._clamp(
            float(lyric_prefs.get("repetition_preference", 0.6)),
            0.0, 1.0
        )
        simplicity_preference = self._clamp(
            float(lyric_prefs.get("simplicity_preference", 0.8)),
            0.0, 1.0
        )
        vocal_presence = self._clamp(
            float(lyric_prefs.get("vocal_presence", 0.35)),
            0.0, 1.0
        )

        if lyric_mode == "instrumental":
            vocal_presence = min(vocal_presence, 0.1)

        duration_sec = int(prefs.get("preferred_duration_sec", 60))
        preferred_tempo = prefs.get("preferred_tempo", "slow")
        preferred_scene = prefs.get("preferred_scene", "general")
        therapy_goal = prefs.get("therapy_goal", "reduce_anxiety")

        return {
            "user_id": self.user_id,
            "style_key": base["style_key"],
            "target": base["target"],
            "final_tags": final_tags,
            "avoid_elements": list(avoid_elements.union(disliked_styles)),
            "duration_sec": duration_sec,
            "preferred_tempo": preferred_tempo,
            "preferred_scene": preferred_scene,
            "therapy_goal": therapy_goal,
            "prompt_bias": prompt_bias,
            "history_style_scores": style_history_scores,

            # 歌词层输出
            "lyric_mode": lyric_mode,
            "lyric_language": lyric_language,
            "lyric_theme": lyric_theme,
            "lyric_perspective": lyric_perspective,
            "emotional_arc": base_lyric["emotional_arc"],
            "imagery_keywords": imagery_keywords,
            "effective_lyric_keywords": effective_lyric_keywords,
            "avoid_lyric_keywords": list(avoid_lyric_keywords),
            "repetition_preference": repetition_preference,
            "simplicity_preference": simplicity_preference,
            "vocal_presence": vocal_presence
        }

    # -------------------- 会话写回 --------------------

    def append_session_result(
        self,
        initial_anxiety: float,
        final_anxiety: float,
        music_style_tags: List[str],
        prompt_style_key: str,
        duration_sec: int,
        scene: str = "general",
        user_feedback: int = 0,
        lyric_plan: Dict[str, Any] = None,
        task_id: str = "",
        generated_file: str = "",
        note: str = ""
    ) -> None:
        delta = float(initial_anxiety - final_anxiety)

        self.profile.setdefault("sessions", [])
        self.profile.setdefault("arousal_history", [])

        session_record = {
            "session_id": str(len(self.profile["sessions"]) + 1).zfill(4),
            "initial_anxiety": float(initial_anxiety),
            "final_anxiety": float(final_anxiety),
            "delta": delta,
            "music_style_tags": music_style_tags,
            "prompt_style_key": prompt_style_key,
            "duration_sec": int(duration_sec),
            "scene": scene,
            "user_feedback": int(user_feedback),
            "lyric_plan": lyric_plan or {},
            "task_id": task_id,
            "generated_file": generated_file,
            "note": note
        }

        self.profile["sessions"].append(session_record)
        self.profile["arousal_history"].append([float(initial_anxiety), delta])

        self._write_json(self.user_profile_path, self.profile)

    def update_from_session_result(self, session_record: Dict[str, Any]) -> None:
        """
        兼容更通用的写回接口。
        """
        self.append_session_result(
            initial_anxiety=session_record.get("initial_anxiety", 0.0),
            final_anxiety=session_record.get("final_anxiety", 0.0),
            music_style_tags=session_record.get("music_style_tags", []),
            prompt_style_key=session_record.get("prompt_style_key", ""),
            duration_sec=session_record.get("duration_sec", 60),
            scene=session_record.get("scene", "general"),
            user_feedback=session_record.get("user_feedback", 0),
            lyric_plan=session_record.get("lyric_plan", {}),
            task_id=session_record.get("task_id", ""),
            generated_file=session_record.get("generated_file", ""),
            note=session_record.get("note", "")
        )