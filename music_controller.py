import os
import time
import requests
import pygame
import paramiko
import global_state
from personalization_engine import PersonalizationEngine


class MusicController:
    def __init__(
        self,
        user_id="user_001",
        base_url=None,
        ssh_host=None,
        ssh_port=None,
        ssh_user=None,
        ssh_password=None,
        local_download_dir=None
    ):
        self.user_id = user_id
        self.generating = False
        self.personalization_engine = PersonalizationEngine(user_id=self.user_id)

        self.base_url = (base_url or os.getenv(
            "ACE_BASE_URL",
            "https://194845b6e2f01aa9da.gradio.live"
        )).rstrip("/")

        self.ssh_host = ssh_host or os.getenv("ACE_SSH_HOST", "connect.nmb1.seetacloud.com")
        self.ssh_port = int(os.getenv("ACE_SSH_PORT", str(ssh_port if ssh_port is not None else 18318)))
        self.ssh_user = ssh_user or os.getenv("ACE_SSH_USER", "root")
        self.ssh_password = ssh_password or os.getenv("ACE_SSH_PASSWORD", "5rS/VX2r52Mp")

        self.remote_root = os.getenv(
            "ACE_REMOTE_OUTPUT_DIR",
            "/root/autodl-tmp/ACE-Step-1.5-main/acestep/ui/gradio_outputs"
        )

        self.local_download_dir = local_download_dir or os.getenv(
            "ACE_LOCAL_DOWNLOAD_DIR",
            r"E:\AI_Projects\ACE-Step\Downloaded_Music"
        )
        try:
            os.makedirs(self.local_download_dir, exist_ok=True)
        except Exception:
            self.local_download_dir = "downloaded_music"
            os.makedirs(self.local_download_dir, exist_ok=True)

        self._init_audio()

        # 用于学习闭环
        self.pending_session = None

        print("✅ MusicController 已初始化")
        print(f"   base_url={self.base_url}")
        print(f"   ssh={self.ssh_host}:{self.ssh_port}")
        print(f"   remote_root={self.remote_root}")
        print(f"   local_download_dir={self.local_download_dir}")

    # -------------------- 基础状态 --------------------

    def _init_audio(self):
        try:
            pygame.mixer.init(frequency=48000, size=-16, channels=2, buffer=512)
            print("✅ pygame 音频模块初始化成功")
        except Exception as e:
            print(f"⚠️ pygame 初始化失败: {e}")

    def _set_state(self, player_state=None, title=None, strategy=None, error=None):
        global_state.data.setdefault("player_state", "idle")
        global_state.data.setdefault("current_music_title", "等待音乐生成...")
        global_state.data.setdefault("current_music_strategy", "等待音乐生成...")
        global_state.data.setdefault("last_error", "")
        global_state.data.setdefault("current_music_prompt", "")

        if player_state is not None:
            global_state.data["player_state"] = player_state
        if title is not None:
            global_state.data["current_music_title"] = title
        if strategy is not None:
            global_state.data["current_music_strategy"] = strategy
        if error is not None:
            global_state.data["last_error"] = error

    # -------------------- 歌词层构造 --------------------

    def _build_lyrics_block(self, plan, anxiety_score, level, status_text):
        lyric_mode = plan.get("lyric_mode", "soft_lyrics")
        lyric_language = plan.get("lyric_language", "中文")
        lyric_theme = plan.get("lyric_theme", "陪伴、接纳、呼吸、安全感")
        lyric_perspective = plan.get("lyric_perspective", "第二人称")
        emotional_arc = plan.get("emotional_arc", "从紧张到安稳，再到放松")

        imagery_keywords = plan.get("imagery_keywords", [])
        effective_keywords = plan.get("effective_lyric_keywords", [])
        avoid_keywords = plan.get("avoid_lyric_keywords", [])

        repetition_preference = float(plan.get("repetition_preference", 0.5))
        simplicity_preference = float(plan.get("simplicity_preference", 0.7))
        vocal_presence = float(plan.get("vocal_presence", 0.3))

        imagery_desc = "、".join(imagery_keywords[:5]) if imagery_keywords else "微光、海风、夜色、森林"
        effective_desc = "、".join(effective_keywords[:6]) if effective_keywords else "慢慢呼吸、你是安全的、放松下来、不用着急"
        avoid_desc = "、".join(avoid_keywords[:6]) if avoid_keywords else "绝望、崩溃、撕裂、惩罚"

        if lyric_mode == "instrumental" or vocal_presence < 0.15:
            return """歌词/人声要求：
- 本次以纯音乐为主
- 不要主歌词，不要明显人声吟唱
- 允许极弱人声氛围垫，但不能喧宾夺主"""

        chorus_style = "副歌可适度重复，增强稳定感" if repetition_preference >= 0.6 else "减少重复，避免过强洗脑感"
        wording_style = "语言尽量口语化、短句化" if simplicity_preference >= 0.6 else "允许少量诗意表达，但保持易理解"
        vocal_style = "人声存在感较弱，以安抚性和陪伴感为主" if vocal_presence < 0.45 else "可有适度人声存在感，但不能过度外放"

        return f"""歌词生成要求：
- 允许轻柔歌词/低强度人声
- 歌词语言：{lyric_language}
- 叙事视角：{lyric_perspective}
- 核心主题：{lyric_theme}
- 情绪弧线：{emotional_arc}
- 意象关键词：{imagery_desc}
- 优先疗愈词汇：{effective_desc}
- 禁用词汇：{avoid_desc}
- 结构建议：主歌 + 副歌，{chorus_style}
- 文风要求：{wording_style}
- 人声要求：{vocal_style}
- 疗愈原则：强调陪伴、接纳、呼吸、安稳、安全感
- 避免说教、命令式口吻、强刺激表达和过度消极叙事"""

    def _prepare_prompt(self, anxiety_score):
        level = (
            "极高焦虑" if anxiety_score > 75 else
            "高焦虑" if anxiety_score > 55 else
            "中度焦虑" if anxiety_score > 35 else
            "轻度放松"
        )

        status_text = (
            "High Stress" if anxiety_score >= 80 else
            "Anxious" if anxiety_score >= 60 else
            "Mild Stress" if anxiety_score >= 40 else
            "Relaxed"
        )

        plan = self.personalization_engine.build_personalized_plan(
            anxiety_score=anxiety_score,
            level=status_text
        )

        final_tags = plan.get("final_tags", [])
        avoid_elements = plan.get("avoid_elements", [])
        duration_sec = plan.get("duration_sec", 60)
        preferred_tempo = plan.get("preferred_tempo", "slow")
        preferred_scene = plan.get("preferred_scene", "general")
        therapy_goal = plan.get("therapy_goal", "reduce_anxiety")
        prompt_bias = plan.get("prompt_bias", {})

        style_desc = " + ".join(final_tags) if final_tags else "gentle ambient"
        avoid_desc = "、".join(avoid_elements) if avoid_elements else "无特别禁忌"
        lyrics_block = self._build_lyrics_block(
            plan=plan,
            anxiety_score=anxiety_score,
            level=level,
            status_text=status_text
        )

        prompt = f"""生成一段{duration_sec}秒接受式音乐治疗曲目

当前焦虑指数：{anxiety_score:.1f}（{level}）
当前状态等级：{status_text}
治疗目标：{therapy_goal}
使用场景：{preferred_scene}
用户偏好节奏：{preferred_tempo}

优先音乐元素：{style_desc}
应避免元素：{avoid_desc}

个性化风格偏置：
- 温暖感：{prompt_bias.get('warmth', 0.5)}
- 自然感：{prompt_bias.get('nature', 0.5)}
- 专注感：{prompt_bias.get('focus', 0.5)}
- 睡眠引导感：{prompt_bias.get('sleepiness', 0.5)}

{lyrics_block}

总体要求：
1. 高治疗性、平滑过渡、无突兀音效
2. 风格尽量贴合用户长期偏好
3. 对该用户历史上更有效的元素和歌词表达可适当增强
4. 避免用户不喜欢的声音元素和歌词词汇
5. 保持音乐结构稳定、舒缓、具有安全感"""

        plan["resolved_level_zh"] = level
        plan["resolved_status_text"] = status_text
        plan["initial_anxiety"] = float(anxiety_score)

        return prompt.strip(), plan

    # -------------------- 提交与下载 --------------------

    def _submit_generation(self, prompt: str):
        url = f"{self.base_url}/release_task"
        payload = {"prompt": prompt}

        print("=" * 80)
        print("🚀 开始向 ACE-Step 提交提示词")
        print(f"URL: {url}")
        print(f"Payload keys: {list(payload.keys())}")
        print(f"Prompt preview: {prompt[:200]}")
        print("=" * 80)

        response = requests.post(url, json=payload, timeout=30)
        print(f"📡 HTTP 状态码: {response.status_code}")
        print(f"📡 返回文本: {response.text[:1000]}")
        response.raise_for_status()

        try:
            data = response.json()
        except Exception:
            data = {"raw_text": response.text}

        task_id = None
        if isinstance(data, dict):
            task_id = (data.get("data") or {}).get("task_id")

        return {
            "raw": data,
            "task_id": task_id,
        }

    def _download_latest_result_via_sftp(self, after_timestamp: float):
        transport = None
        sftp = None

        try:
            print("📥 准备通过 SFTP 查找远端音频文件...")
            transport = paramiko.Transport((self.ssh_host, self.ssh_port))
            transport.connect(username=self.ssh_user, password=self.ssh_password)
            sftp = paramiko.SFTPClient.from_transport(transport)

            audio_files = []

            def recursive_find(dir_path):
                for item in sftp.listdir_attr(dir_path):
                    full_path = f"{dir_path}/{item.filename}"
                    if item.st_mode & 0o040000:
                        recursive_find(full_path)
                    elif item.filename.endswith(".flac"):
                        audio_files.append((full_path, item.st_mtime))

            recursive_find(self.remote_root)

            print(f"🔎 找到候选音频数量: {len(audio_files)}")
            if not audio_files:
                print("❌ 服务器上没有找到音频文件")
                return None

            newer_files = [x for x in audio_files if x[1] >= after_timestamp - 2]
            candidates = newer_files if newer_files else audio_files

            latest = max(candidates, key=lambda x: x[1])
            remote_path = latest[0]
            local_filename = os.path.basename(remote_path)
            local_path = os.path.join(self.local_download_dir, local_filename)

            print(f"📥 开始下载: {remote_path}")
            sftp.get(remote_path, local_path)
            print(f"✅ 已下载到本地: {local_path}")
            return local_path

        finally:
            if sftp:
                sftp.close()
            if transport:
                transport.close()

    # -------------------- 播放与反馈 --------------------

    def _extract_lyric_plan(self, plan):
        return {
            "lyric_mode": plan.get("lyric_mode", "soft_lyrics"),
            "lyric_language": plan.get("lyric_language", "中文"),
            "lyric_theme": plan.get("lyric_theme", ""),
            "lyric_perspective": plan.get("lyric_perspective", "第二人称"),
            "emotional_arc": plan.get("emotional_arc", ""),
            "imagery_keywords": plan.get("imagery_keywords", []),
            "effective_lyric_keywords": plan.get("effective_lyric_keywords", []),
            "avoid_lyric_keywords": plan.get("avoid_lyric_keywords", []),
            "repetition_preference": plan.get("repetition_preference", 0.5),
            "simplicity_preference": plan.get("simplicity_preference", 0.7),
            "vocal_presence": plan.get("vocal_presence", 0.3)
        }

    def _finalize_previous_session(self, next_anxiety_score, user_feedback: int = 0):
        """
        当下一轮生成开始时，自动把上一轮的疗效写回个性化引擎。
        """
        if not self.pending_session:
            return

        if self.pending_session.get("recorded", False):
            return

        session = self.pending_session
        plan = session.get("plan", {})

        try:
            self.personalization_engine.append_session_result(
                initial_anxiety=float(session.get("initial_anxiety", next_anxiety_score)),
                final_anxiety=float(next_anxiety_score),
                music_style_tags=plan.get("final_tags", []),
                prompt_style_key=plan.get("style_key", ""),
                duration_sec=int(plan.get("duration_sec", 60)),
                scene=plan.get("preferred_scene", "general"),
                user_feedback=int(user_feedback),
                lyric_plan=self._extract_lyric_plan(plan),
                task_id=session.get("task_id", ""),
                generated_file=session.get("generated_file", ""),
                note="auto_closed_when_next_generation_started"
            )
            self.pending_session["recorded"] = True
            print("✅ 上一轮会话结果已自动写回个性化引擎")
        except Exception as e:
            print(f"⚠️ 写回上一轮会话失败: {e}")

    def record_session_feedback(self, final_anxiety: float, user_feedback: int = 0):
        """
        如果你后续想在 GUI / Web 里显式结束会话，可以主动调用这个方法。
        """
        self._finalize_previous_session(next_anxiety_score=final_anxiety, user_feedback=user_feedback)

    def play_audio(self, file_path):
        try:
            pygame.mixer.music.load(file_path)
            pygame.mixer.music.play()
            print(f"✅ 正在播放: {os.path.basename(file_path)}")
        except Exception as e:
            print(f"❌ 播放失败: {e}")
            raise

    def stop(self):
        try:
            pygame.mixer.music.stop()
            self._set_state(player_state="idle", strategy="播放已停止")
            print("⏹ 播放已停止")
        except Exception as e:
            print(f"⚠️ 停止播放失败: {e}")

    # -------------------- 主流程 --------------------

    def generate_and_play(self, anxiety_score, level):
        print(f"🎯 generate_and_play 被调用 | score={anxiety_score:.1f} | level={level}")

        result = {
            "submitted": False,
            "downloaded": False,
            "played": False,
            "task_id": None,
            "error": ""
        }

        if self.generating:
            print("⏳ 上一首仍在生成中，本次跳过")
            result["error"] = "上一首仍在生成中"
            return result

        # 新一轮开始前，用当前焦虑分数作为上一轮结果的结束值
        self._finalize_previous_session(next_anxiety_score=anxiety_score)

        self.generating = True
        prompt, plan = self._prepare_prompt(anxiety_score)

        global_state.data["current_music_prompt"] = f"基于用户偏好生成：{prompt[:120]}..."
        self._set_state(
            player_state="generating",
            strategy=f"正在为 {level} 生成疗愈音乐...",
            error=""
        )

        submit_time = time.time()

        try:
            submit_info = self._submit_generation(prompt)
            result["submitted"] = True
            result["task_id"] = submit_info.get("task_id")

            print("✅ 提示词已成功提交到远端 ACE-Step")
            if result["task_id"]:
                print(f"🆔 task_id = {result['task_id']}")

            time.sleep(4)

            self._set_state(
                player_state="downloading",
                strategy="远端生成完成，正在下载音频..."
            )

            local_path = self._download_latest_result_via_sftp(after_timestamp=submit_time)

            if not local_path:
                result["error"] = "远端未找到音频文件"
                self._set_state(
                    player_state="submitted",
                    error=result["error"],
                    strategy="提示词已提交，但还未获取到音频文件"
                )
                print("❌ 未找到可下载音频")
                return result

            result["downloaded"] = True

            self.play_audio(local_path)
            result["played"] = True

            filename = os.path.basename(local_path)
            self._set_state(
                player_state="playing",
                title=filename,
                strategy=f"正在播放：{level} 对应疗愈音乐",
                error=""
            )

            # 记录本轮上下文，等待下一轮时自动回写结果
            self.pending_session = {
                "initial_anxiety": float(anxiety_score),
                "plan": plan,
                "task_id": result["task_id"] or "",
                "generated_file": filename,
                "recorded": False,
                "started_at": time.time()
            }

            return result

        except Exception as e:
            result["error"] = str(e)

            if result["submitted"]:
                self._set_state(
                    player_state="submitted",
                    error=str(e),
                    strategy="提示词已提交，但下载/播放失败"
                )
            else:
                self._set_state(
                    player_state="error",
                    error=str(e),
                    strategy="音乐生成提交失败"
                )

            print(f"❌ generate_and_play 失败: {e}")
            return result

        finally:
            self.generating = False