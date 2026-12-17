# --- 插入新写的防御组件 ---
from infra.memory_store import memory_store
from infra.attribution_middleware import store_ai_reply_event
from lengxufan_core.prompt_assembler import assemble_prompt, SecretLeakError
# ---------------------------
"""对话流程引擎 v5.4 - 角色上下文版（含 SSE 流式处理 process_stream）"""
import re, random
from infra.logger import info
from infra.persistence import save_full_state
from .prompt_builder import build_system_prompt, build_messages
from .character_context import get_character_data
from .cognition.trust_sync import sync_trust_systems


def parse_ai_response(raw):
    action, text, summary = None, raw, None
    if "<summary>" in raw and "</summary>" in raw:
        s = raw.find("<summary>") + 9
        e = raw.find("</summary>")
        summary = raw[s:e].strip()
        text = raw[: s - 9] + raw[e + 10 :]
    if "【" in text and "】" in text:
        s = text.find("【") + 1
        e = text.find("】")
        action = text[s:e]
        text = text[e + 1 :].strip()
        if not text: text = "……"
    return action, text.strip(), summary


class _EarlyReply(str):
    """标记：无需调用模型即可确定的本地回复（自称名字/信任验证等分支）。

    它本身是 str，_prepare_prompt 把它放在返回元组的首位；
    process / process_stream 检测到后直接返回/产出，不再请求模型。
    """
    pass


class DialogueEngine:
    def __init__(
        self,
        perception, memory, identity, behavior, model_router,
        working_memory=None, social_network=None, user_state=None,
        thought_chain=None, scene_engine=None, context_analyzer=None,
        inner_monologue=None, trust_suspicion=None,
        body_state=None, mind_state=None, relationship_dynamics=None,
        event_bus=None, char_id=None,
    ):
        self.perception = perception
        self.memory = memory
        self.identity = identity
        self.behavior = behavior
        self.model_router = model_router
        self.working_memory = working_memory
        self.social_network = social_network
        self.user_state = user_state
        self.thought_chain = thought_chain
        self.scene_engine = scene_engine
        self.context_analyzer = context_analyzer
        self.inner_monologue = inner_monologue
        self.trust_suspicion = trust_suspicion
        self.body_state = body_state
        self.mind_state = mind_state
        self.relationship_dynamics = relationship_dynamics
        self.event_bus = event_bus
        self.char_id = char_id or "unknown"
        self.last_milestone = None

    # ------------------------------------------------------------------
    # 前置逻辑：感知 / 记忆 / 身份 / 上下文 / 信任 / 思考链 / Prompt 构建
    # ------------------------------------------------------------------
    def _prepare_prompt(self, user_input, group_context=None):
        """完成调用模型前的全部前置处理。

        返回 (msgs, scene_context, context_result, thought_result)：
        - 正常路径：msgs 为可直接发给 model_router 的消息列表；
        - 本地短路分支（自称名字/信任验证问题）：msgs 为 _EarlyReply 字符串。
        """
        self.perception.advance_time()
        self.behavior.check_intents(30, self.perception.emotion)

        if self.body_state: self.body_state.update(30)
        if self.mind_state: self.mind_state.update(30)

        if self.memory.has_fact("user_said_hate"):
            self.perception.emotion = max(0, self.perception.emotion - 1)
        if self.memory.has_fact("user_gave_flower"):
            self.perception.emotion = min(85, self.perception.emotion + 0.5)

        text = user_input.strip()

        if self.user_state:
            self.user_state.update_per_turn()
            user_analysis = self.user_state.analyze_input(text)
            self.user_state.apply_analysis(user_analysis)
            user_mood = user_analysis.get("mood_change")
            if user_mood == "开心": self.perception.emotion = min(85, self.perception.emotion + 3)
            elif user_mood == "悲伤": self.perception.emotion = max(0, self.perception.emotion - 3)
            elif user_mood == "愤怒": self.perception.emotion = max(0, self.perception.emotion - 2)

        scene_context = ""
        if self.scene_engine:
            self.scene_engine.perceive()
            scene_context = self.scene_engine.get_prompt_context()

        context_result = {}
        if self.context_analyzer:
            recent_ctx = ""
            if self.working_memory: recent_ctx = self.working_memory.get_recent_context()
            context_result = self.context_analyzer.analyze(text, recent_ctx)

        # 处理“我叫XXX”分支
        if "我叫" in text:
            name_part = (text.split("我叫")[-1].strip().split("，")[0].split("。")[0].split(" ")[0].split("、")[0].split(",")[0].strip())
            if name_part:
                if self.trust_suspicion:
                    claim_result = self.trust_suspicion.handle_self_claim(name_part)
                    if claim_result.get("claimed"):
                        self.memory.add_fact("user_claimed_wang")
                        self.perception.emotion = max(0, self.perception.emotion - 15)
                        if self.user_state: self.user_state.set_identity(claimed="陆华望")
                        action = self.behavior.generate_action(self.perception.emotion, self.perception.status, self.identity.__dict__)
                        self.memory.add_episode("用户自称陆华望")
                        sync_trust_systems(self)
                        self._save()
                        return _EarlyReply(f"{action} ……你说你是望仔。你证明给我看。"), scene_context, context_result, None

                special = self.identity.handle_self_introduction(name_part, text)
                if not special:
                    self.memory.add_fact(f"user_name_is_{name_part}")
                    if self.user_state: self.user_state.set_identity(name=name_part)
                    reply_text = f"……{name_part}。" if self.perception.emotion < 70 else f"{name_part}。"
                    action = self.behavior.generate_action(self.perception.emotion, self.perception.status, self.identity.__dict__)
                    self.memory.add_episode(f"玩家自称{name_part}")
                    if self.relationship_dynamics:
                        self.relationship_dynamics.process_event("告知名字", trust_delta=10, description=f"用户说「我叫{name_part}」")
                    self._save()
                    return _EarlyReply(f"{action} {reply_text}"), scene_context, context_result, None

        # 信任验证处理
        trust_result = {}
        if self.trust_suspicion and self.trust_suspicion.wang_claim:
            trust_result = self.trust_suspicion.process_turn(text)
            if trust_result.get("question"):
                action = self.behavior.generate_action(self.perception.emotion, self.perception.status, self.identity.__dict__)
                return _EarlyReply(f"{action} {trust_result['question']}"), scene_context, context_result, None
            if trust_result.get("evidence_matched") and trust_result["evidence_matched"].get("passed"):
                if self.relationship_dynamics:
                    self.relationship_dynamics.process_event("正确验证身份", trust_delta=trust_result["evidence_matched"]["trust_delta"], description=f"答对了验证问题: {trust_result['evidence_matched']['evidence_id']}")
            sync_trust_systems(self)
            if self.user_state: self.user_state.update_lxf_trust(self.trust_suspicion.trust_value)

        # 关键词证据
        for kw in ["哥哥", "塑料刀", "护腕", "讨厌", "恨", "望仔"]:
            if kw in text:
                delta = self.identity.apply_evidence(kw)
                self.perception.emotion = max(0, min(100, self.perception.emotion + delta["emotion_delta"]))
                if self.relationship_dynamics and kw in ["护腕", "塑料刀"]:
                    self.relationship_dynamics.process_event("身体接触", trust_delta=5, description=f"提到了{kw}")

        self._apply_memory_rules(text)

        # 日常对话持续增长关系（只调用一次）
        if self.relationship_dynamics:
            self.relationship_dynamics.process_event('长时间陪伴', trust_delta=1, description='又来了一轮对话')
            if any(w in text for w in ["妈妈", "母亲", "四月"]):
                self.relationship_dynamics.process_event("触发伤口", trust_delta=-10, description="问了妈妈的事")

        if self.perception._pain_lingering > 0:
            self.perception.emotion += random.uniform(-2, 2)
            self.perception.emotion = max(0, min(100, self.perception.emotion))
            self.perception._pain_lingering -= 1

        if "我喜欢" in text or "我爱" in text:
            m = re.search(r"我(?:喜欢|爱)(.+?)(?:[。！？]|$)", text)
            if m:
                liked = m.group(1).strip()
                if liked and len(liked) <= 10: self.memory.add_fact(f"user_likes_{liked}")

        self.perception.emotion = max(0, min(100, self.perception.emotion))
        trust = self.identity.wang_belief if self.identity.wang_claim else self.identity.trust_level
        milestones = self.memory.check_milestones(trust)
        if milestones:
            self.last_milestone = milestones[-1]
            for ms in milestones:
                info(f"里程碑: {ms}")
        for mem in self.memory.check_scheduled(): info(f"记忆解锁: {mem}")

        sync_trust_systems(self)

        thought_result = None
        if self.thought_chain:
            thought_result = self.thought_chain.think(self.perception, self.identity, self.memory, self.user_state, text, self.working_memory)

        sp = build_system_prompt(self.perception, self.identity, self.memory, text, self.working_memory, self.social_network)
        if group_context:
            sp = sp + "\n\n【群聊上下文】\n" + group_context
        if scene_context: sp = sp + "\n\n【当前场景】\n" + scene_context
        if self.relationship_dynamics:
            rel_prompt = self.relationship_dynamics.get_prompt_injection()
            if rel_prompt: sp = sp + f"\n\n【关系阶段】{rel_prompt}"
        if self.user_state:
            user_prompt = self.user_state.get_prompt_injection()
            if user_prompt: sp = sp + f"\n\n【对方状态】{user_prompt}"
        if thought_result: sp = sp + f"\n\n【思考过程】{thought_result['thought_summary']}"

                # 1. 【记录用户事实】：用户说的话，以 User 身份写入账本
        memory_store.add_event(initiator="User", action="say", content=text)

        # 2. 【强制防泄漏组装】：用新的 prompt_assembler 替换原有的 build_messages
        # 把你的各种状态拼接（sp）作为 system_setting 传进去，它会自动去 memory_store 里拉认知和最近对话，并死死挡住 secrets
        try:
            safe_prompt = assemble_prompt(text, system_setting=sp)
            # 我们将大段文本塞入 system 角色，或者你封装成具体格式
            msgs = [{"role": "user", "content": safe_prompt}]
        except SecretLeakError as e:
            # 一旦触碰 secrets（比如用户或AI自己说出了真名），直接物理短路，走本地防御回复
            info(f"[安全拦截] 发现秘密泄漏: {e}")
            return _EarlyReply("……（他皱了皱眉，没有顺着你的话往下接）"), scene_context, context_result, None
        
        return msgs, scene_context, context_result, thought_result
    

    # ------------------------------------------------------------------
    # 收尾逻辑：解析模型输出 / 动作 / 内心独白 / 记忆 / 事件 / 存档
    # ------------------------------------------------------------------
    def _finalize_reply(self, user_input, ai_raw, context_result, thought_result):
        text = user_input.strip()
        ai_action, ai_text, ai_summary = parse_ai_response(ai_raw)

        action = self.behavior.generate_action(self.perception.emotion, self.perception.status, self.identity.__dict__, ai_action)

        inner_text = ""
        if self.inner_monologue:
            scene_info = {}
            if self.scene_engine: scene_info = {"time_of_day": self.scene_engine.time_of_day, "location": self.scene_engine.current_location}
            inner_text = self.inner_monologue.generate(emotion=self.perception.emotion, status=self.perception.status, scene=scene_info, context=context_result, thought_summary=thought_result["thought_summary"] if thought_result else "")

        full_reply = f"{action} {ai_text}".strip()
        if inner_text: full_reply = full_reply + f"\n💭 {inner_text}"

        # 1. 【强制归属锁定】：大模型输出的台词（剔除动作）必须过归属锁，写入客观账本
        # 比如他说“是我派的外卖员”，底层会被强制打上 initiator="AI"，无路可逃
        store_ai_reply_event(memory_store, ai_text, action="reply")

        # 2. 原有的旧记忆逻辑保留（作为语义检索补充）
        if ai_summary: self.memory.add_episode(ai_summary)
        self.perception.pending_events.clear()
        self._publish_action(ai_text)
        self._save()

        if self.working_memory:
            entities = []
            if "陆华望" in text or "望仔" in text: entities.append("陆华望")
            if "妈妈" in text or "母亲" in text: entities.append("母亲")
            if "阿冷" in text: entities.append("阿冷")
            self.working_memory.add_turn("用户", text, entities)
            self.working_memory.adjust_window(len(ai_text))

        if self.social_network:
            for name in ["向云舟", "黄景云", "秦狐戏", "叶清辞", "冉昭然", "陆华希"]:
                if name in text: self.social_network.update_from_dialogue(name, text); break

        return full_reply

    # ------------------------------------------------------------------
    # 同步入口（保持原有行为不变）
    # ------------------------------------------------------------------
    def process(self, user_input, group_context=None):
        msgs, scene_context, context_result, thought_result = self._prepare_prompt(user_input, group_context)
        if isinstance(msgs, _EarlyReply):
            return str(msgs)
        ai_raw = self.model_router.call(msgs)
        return self._finalize_reply(user_input, ai_raw, context_result, thought_result)

    # ------------------------------------------------------------------
    # 流式入口：逐块 yield 模型文本，生成器返回值为最终完整回复
    # ------------------------------------------------------------------
    def process_stream(self, user_input, group_context=None):
        """SSE 流式对话。

        - 先复用 _prepare_prompt 完成全部前置认知逻辑；
        - 本地短路分支：yield 一次完整回复后结束；
        - 正常路径：逐块 yield model_router.call_stream 的文本增量，
          结束后复用 _finalize_reply 完成保存记忆/更新状态/发布事件，
          并以生成器返回值（StopIteration.value）交付最终完整回复。
        """
        msgs, scene_context, context_result, thought_result = self._prepare_prompt(user_input, group_context)
        if isinstance(msgs, _EarlyReply):
            reply = str(msgs)
            yield reply
            return reply

        chunks = []
        for delta in self.model_router.call_stream(msgs):
            chunks.append(delta)
            yield delta

        ai_raw = "".join(chunks)
        full_reply = self._finalize_reply(user_input, ai_raw, context_result, thought_result)
        return full_reply

    def _publish_action(self, reply_text):
        if not self.event_bus: return
        if self.char_id == "lengxufan":
            action_keywords = {"护腕": "摸了一下护腕", "擦刀": "擦了擦塑料刀", "不许叫": "说了不许叫", "望仔": "叫了望仔", "陆华望": "提到了陆华望", "妈妈": "想起了妈妈"}
            for kw, desc in action_keywords.items():
                if kw in reply_text: self.event_bus.publish("lengxufan.action", {"action": desc, "character": "lengxufan"}); break
        elif self.char_id == "huangjingyun":
            action_keywords = {"糖": "剥了一颗糖", "方言": "说了一句方言", "斯瓦希里": "说了一句斯瓦希里语", "叶清辞": "提到了叶清辞", "录音笔": "摸了一下录音笔", "噩梦": "想起了审讯训练"}
            for kw, desc in action_keywords.items():
                if kw in reply_text: self.event_bus.publish("huangjingyun.action", {"action": desc, "character": "huangjingyun"}); break


    def _apply_memory_rules(self, text):
        memory_rules = get_character_data("memory_rules") or []
        for kws, tag, delta in memory_rules:
            if any(kw in text for kw in kws):
                self.memory.add_fact(tag)
                self.perception.emotion += delta
                if tag == "user_asked_about_wang" and any(w in text for w in ["受伤", "疼", "病"]):
                    self.perception.emotion -= 50
                self.perception.emotion = max(0, min(100, self.perception.emotion))

    def _save(self):
        state = {**self.perception.to_dict(), **self.memory.to_dict(), "identity_state": self.identity.to_dict(), "simulated_day": self.perception.simulated_day}
        save_full_state(state, char_id=self.char_id)
