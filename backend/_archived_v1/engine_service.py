def get_engine(char_id="lengxufan"):
    """从缓存获取或创建引擎实例"""
    if char_id not in _engine_cache:
        _engine_cache[char_id] = EngineService(char_id=char_id)
    return _engine_cache[char_id]
"""引擎服务：负责角色引擎的初始化与状态收集（v5.5 - 角色上下文版）"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from infra.logger import info
from api.router import router as model_router
from lengxufan_core import (
    Perception, Memory, IdentityState, BehaviorEngine,
    DialogueEngine, get_biorhythm
)
from lengxufan_core.working_memory import WorkingMemory
from lengxufan_core.social_network import SocialNetwork
from lengxufan_core.user_state import UserState
from lengxufan_core.cognition.thought_chain import ThoughtChain
from lengxufan_core.cognition.scene_engine import SceneEngine
from lengxufan_core.cognition.context_analyzer import ContextAnalyzer
from lengxufan_core.cognition.inner_monologue import InnerMonologue
from lengxufan_core.cognition.trust_suspicion import TrustSuspicionEngine
from lengxufan_core.character_state.body_state import BodyState
from lengxufan_core.character_state.mind_state import MindState
from lengxufan_core.character_state.relationship_dynamics import RelationshipDynamics
from characters import CharacterRegistry
from characters.roster import get_anchor_name
from world_state import world
from event_bus import bus
from lengxufan_core.character_context import set_current_character

_engine_cache = {}

class EngineService:
    def __init__(self, char_id="lengxufan"):
        info(f"世界状态: {world.get_world_summary()}")

        CharacterRegistry.load_all()
        self.char_config = CharacterRegistry.get(char_id)
        self.char_id = char_id
        
        # ---- 关键：设置当前角色上下文 ----
        set_current_character(self.char_config)
        info(f"已加载角色: {self.char_config.name}")

        self.perception = Perception()
        self.memory = Memory()
        self.identity = IdentityState()
        self.behavior = BehaviorEngine()
        self.wm = WorkingMemory()
        self.sn = SocialNetwork()
        self.us = UserState()
        self.tc = ThoughtChain()
        self.scene_engine = SceneEngine()
        self.context_analyzer = ContextAnalyzer()
        self.inner_monologue = InnerMonologue()
        self.trust_suspicion = TrustSuspicionEngine()
        self.body_state = BodyState()
        self.mind_state = MindState()
        self.relationship_dynamics = RelationshipDynamics()

        from infra.persistence import load_full_state
        saved = load_full_state(char_id)
        if saved:
            self.perception = Perception.from_dict(saved)
            self.memory = Memory.from_dict(saved, saved.get("simulated_day", 1))
            self.identity = IdentityState.from_dict(saved.get("identity_state", {}))
        else:
            self.perception.emotion = get_biorhythm()

        self.engine = DialogueEngine(
            self.perception, self.memory, self.identity, self.behavior,
            model_router, self.wm, self.sn, self.us, self.tc,
            scene_engine=self.scene_engine,
            context_analyzer=self.context_analyzer,
            inner_monologue=self.inner_monologue,
            trust_suspicion=self.trust_suspicion,
            body_state=self.body_state,
            mind_state=self.mind_state,
            relationship_dynamics=self.relationship_dynamics,
            event_bus=bus,
            char_id=char_id
        )

        _engine_cache[char_id] = self
        self._register_cross_character_events()

    def _register_cross_character_events(self):
        char_name = self.char_config.name
        if self.char_id == "lengxufan":
            def on_huangjingyun_action(data):
                action = data.get("action", "")
                if "剥糖纸" in action:
                    self.perception.emotion = min(85, self.perception.emotion + 2)
                elif "方言" in action or "斯瓦希里" in action:
                    self.perception.emotion = min(85, self.perception.emotion + 1)
                elif "噩梦" in action or "审讯" in action:
                    self.perception.emotion = max(0, self.perception.emotion - 3)
            bus.subscribe("huangjingyun.action", on_huangjingyun_action)
        elif self.char_id == "huangjingyun":
            def on_lengxufan_action(data):
                action = data.get("action", "")
                if "护腕" in action or "擦刀" in action:
                    self.perception.emotion = min(85, self.perception.emotion + 2)
                elif "望仔" in action or (get_anchor_name(self.char_id) and get_anchor_name(self.char_id) in action):
                    self.perception.emotion = min(85, self.perception.emotion + 3)
                elif "不许叫" in action:
                    self.perception.emotion = max(0, self.perception.emotion - 2)
            bus.subscribe("lengxufan.action", on_lengxufan_action)

    def get_reply(self, user_input):
        # 每次对话前确保角色上下文正确
        set_current_character(self.char_config)
        return self.engine.process(user_input)

    def get_reply_stream(self, user_input):
        """流式回复：返回 process_stream 生成器，逐块产出模型文本。

        生成器结束时的返回值（StopIteration.value）为最终完整回复。
        """
        set_current_character(self.char_config)
        return self.engine.process_stream(user_input)

    def get_state_snapshot(self):
        emo = self.perception.emotion
        if emo < 30: el = "低落"
        elif emo < 50: el = "平静"
        elif emo < 70: el = "稍好"
        else: el = "高涨"
        return {
            "emotion": emo, "emotion_label": el,
            "body": self.body_state.get_status_summary(),
            "mind": self.mind_state.get_status_summary(),
            "relationship": self.relationship_dynamics.get_stage_summary(),
            "wang_claim": self.trust_suspicion.wang_claim,
            "wang_trust": self.trust_suspicion.trust_value if self.trust_suspicion.wang_claim else 0,
            "verified_evidence": list(self.trust_suspicion.verified_evidence) if self.trust_suspicion.wang_claim else [],
            "last_thought": self.tc.last_thought if self.tc else "",
            "pending_question": self.trust_suspicion.pending_question if self.trust_suspicion.wang_claim else None,
            "user_state": self.us.get_state_summary(),
            "world": {
                "day": world.get_simulated_time(),
                "time_of_day": world.get_time_of_day(),
                "weather": world.get_weather(),
                "weather_desc": world.get_weather_description()
            },
            "recent_events": [e.get("type", "") for e in bus.get_recent_events(5)],
            "dorm_activities": world.get_dorm_activities(),
            "last_milestone": self.engine.last_milestone if hasattr(self.engine, "last_milestone") else None
        }

    def group_reply(self, user_input, group_context=""):
        """群聊模式回复：接收用户消息和之前的群聊上下文，返回本角色回复"""
        set_current_character(self.char_config)
        return self.engine.process(user_input, group_context=group_context)

    @classmethod
    def get_engine(cls, char_id):
        if char_id not in _engine_cache:
            _engine_cache[char_id] = cls(char_id=char_id)
        return _engine_cache[char_id]

def get_cached_engine(char_id):
    """获取已缓存的引擎实例，不存在则返回 None（不会创建新实例）"""
    return _engine_cache.get(char_id)


def _derive_relationship_stage(char_id, trust_level):
    """根据信任值推导关系阶段

    优先使用角色配置中的自定义 relationship_stages，
    否则使用默认五阶段规则。
    """
    if trust_level is None:
        return "--"

    # 尝试从角色配置获取自定义阶段定义
    try:
        CharacterRegistry.load_all()
        config = CharacterRegistry.get(char_id)
        custom_stages = getattr(config, 'relationship_stages', None) or []
        if custom_stages:
            for stage in custom_stages:
                trust_range = stage.get("trust_range")
                if trust_range and len(trust_range) == 2:
                    low, high = trust_range
                    # 对于连续区间，使用左闭右开匹配，最后一个区间用闭区间
                    if stage is custom_stages[-1]:
                        if low <= trust_level <= high:
                            return stage.get("stage", "--")
                    else:
                        if low <= trust_level < high:
                            return stage.get("stage", "--")
    except (ValueError, Exception):
        pass

    # 默认五阶段规则
    if trust_level <= 20:
        return "陌生人"
    elif trust_level <= 40:
        return "熟悉"
    elif trust_level <= 60:
        return "朋友"
    elif trust_level <= 80:
        return "重要之人"
    else:
        return "核心"


def get_engine_status(char_id):
    """获取角色状态摘要，优先从缓存引擎读取，其次从 save 文件读取，都不存在则返回 None"""
    engine = _engine_cache.get(char_id)
    if engine:
        emo = engine.perception.emotion
        if emo < 30:
            el = "低落"
        elif emo < 50:
            el = "平静"
        elif emo < 70:
            el = "稍好"
        else:
            el = "高涨"
        trust_level = engine.identity.trust_level if engine.identity else None
        rel_stage = _derive_relationship_stage(char_id, trust_level)
        return {"emotion": emo, "emotion_label": el, "relationship_stage": rel_stage}

    # 从 save 文件读取
    from infra.persistence import load_full_state
    saved = load_full_state(char_id)
    if saved:
        emo = saved.get("emotion", 50)
        if emo < 30:
            el = "低落"
        elif emo < 50:
            el = "平静"
        elif emo < 70:
            el = "稍好"
        else:
            el = "高涨"
        trust_level = saved.get("identity_state", {}).get("trust_level")
        rel_stage = _derive_relationship_stage(char_id, trust_level)
        return {"emotion": emo, "emotion_label": el, "relationship_stage": rel_stage}

    return None


def get_engine_full_state(char_id):
    """获取角色完整当前状态，优先从引擎，其次从 save 文件"""
    engine = _engine_cache.get(char_id)
    if engine:
        emo = engine.perception.emotion
        if emo < 30:
            el = "低落"
        elif emo < 50:
            el = "平静"
        elif emo < 70:
            el = "稍好"
        else:
            el = "高涨"
        trust_level = engine.identity.trust_level if engine.identity else None
        rel_stage = _derive_relationship_stage(char_id, trust_level)
        return {"emotion": emo, "emotion_label": el, "relationship_stage": rel_stage}

    from infra.persistence import load_full_state
    saved = load_full_state(char_id)
    if saved:
        emo = saved.get("emotion", 50)
        if emo < 30:
            el = "低落"
        elif emo < 50:
            el = "平静"
        elif emo < 70:
            el = "稍好"
        else:
            el = "高涨"
        trust_level = saved.get("identity_state", {}).get("trust_level")
        rel_stage = _derive_relationship_stage(char_id, trust_level)
        return {"emotion": emo, "emotion_label": el, "relationship_stage": rel_stage}

    return {}


def get_engine_memories(char_id):
    """获取角色记忆碎片列表，优先从引擎，其次返回空数组"""
    engine = _engine_cache.get(char_id)
    if engine and engine.memory:
        memories = []
        for ep in engine.memory.episodic:
            memories.append({
                "id": f"ep_{int(ep.get('timestamp', 0) * 1000)}" if ep.get("timestamp") else f"ep_{len(memories)}",
                "type": "episodic",
                "summary": ep.get("summary", ""),
                "created_at": ep.get("timestamp", 0)
            })
        return memories
    return []


# 全局群聊管理器
from lengxufan_core.group_chat import GroupChatManager
group_chat_manager = GroupChatManager()

def get_group_chat_manager():
    return group_chat_manager