"""orchestrator.handle_chat 端到端不变量测试。

不依赖 Flask，直接 VirtualBeingOrchestrator(stack) 跑：
- reply 恒为 str 且不含 [object Object]
- trace 含关键 stage（entities / user_event / reply / ai_event / memory_write）
- 事件只追加（事件序列号单调递增且无修改）
- 同一 thread 连续两轮后 recalled >= 1（active 记忆保底召回）
- 非法输入抛 OrchestrationError 且不产生事件/记忆污染
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from cognition import CognitionService, JsonCognitionRepository  # noqa: E402
from entities import EntityService, JsonEntityRepository  # noqa: E402
from events import EventService, JsonlEventRepository  # noqa: E402
from memory import JsonMemoryRepository, MemoryService  # noqa: E402
from orchestrator import OrchestrationError, VirtualBeingOrchestrator  # noqa: E402


REQUIRED_STAGES = {"entities", "user_event", "reply", "ai_event", "memory_write",
                   "secret_guard", "consistency_gate", "hostility"}


@pytest.fixture()
def stack(tmp_path):
    base = tmp_path / "e2e"
    base.mkdir()
    entities = EntityService(JsonEntityRepository(str(base / "entities.json")))
    events = EventService(JsonlEventRepository(
        str(base / "events.jsonl"), str(base / "scene.json"),
    ))
    memory = MemoryService(JsonMemoryRepository(str(base / "memories.json")))
    orch = VirtualBeingOrchestrator(
        entities=entities,
        cognition=CognitionService(JsonCognitionRepository(str(base / "cognition.json"))),
        events=events,
        memory=memory,
    )
    orch.seed_defaults()
    return SimpleNamespace(base=base, entities=entities, events=events,
                           memory=memory, orchestrator=orch)


# ---- 不变量 1：reply 恒为 str 且不含 [object Object] ----
def test_reply_is_str_and_no_junk(stack):
    result = stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="你好。",
    )
    reply = result["reply"]
    assert isinstance(reply, str)
    assert "[object Object]" not in reply
    assert reply.strip() != ""


def test_reply_str_even_when_engine_returns_non_str(stack):
    """即使 reply_engine 返回 dict 或 None，最终 reply 也必须是 str。"""
    def bad_engine(context):
        return {"oops": "dict is not allowed"}

    result = stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="你好。",
        reply_engine=bad_engine,
    )
    assert isinstance(result["reply"], str)
    assert "[object Object]" not in result["reply"]


# ---- 不变量 2：trace 含关键 stage ----
def test_trace_has_required_stages(stack):
    result = stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="我们去吃饭吧。",
    )
    stages = {item["stage"] for item in result["trace"]}
    assert REQUIRED_STAGES <= stages, (
        f"缺少 stage: {REQUIRED_STAGES - stages}"
    )


# ---- 不变量 3：事件只追加 ----
def test_events_only_appended(stack):
    """两轮对话后事件序列号严格递增，且旧事件内容不变。"""
    r1 = stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="第一句。",
    )
    r2 = stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="第二句。",
    )
    all_events = stack.events.list_events(limit=0)
    # 基础 2 轮 × (user + ai) = 4，外加 world_tick / 新功能系统事件（合法追加）
    # 核心不变量：至少有 4 条事件（user1, ai1, user2, ai2）
    assert len(all_events) >= 4
    assert len(all_events) <= 16  # 新功能（preferences/plans/co_presence）合法追加

    sequences = [ev["sequence"] for ev in all_events]
    assert sequences == sorted(sequences)  # 单调递增

    # 第一轮的两个事件在第二轮后内容未被改写
    first_user = stack.events.get(r1["events"]["user"]["event_id"])
    assert first_user.action == "第一句。"
    first_ai = stack.events.get(r1["events"]["ai"]["event_id"])
    assert first_ai.action == r1["reply"]


# ---- 不变量 4：同一 thread 连续两轮后 recalled >= 1 ----
# 保底召回机制（memory.service.recall 的 ensure_recent_active=1）保证：
# 即使 query token 与新写入记忆无 overlap，最近一轮的 active 记忆至少保底召回 1 条。
def test_same_thread_second_turn_recalled_at_least_one(stack):
    r1 = stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="我杀了你。",
        thread_id="main",
    )
    assert isinstance(r1["recalled_memories"], list)
    # 第二轮 message 即便与第一轮记忆 token 无 overlap，保底召回也应生效
    r2 = stack.orchestrator.handle_chat(
        user_id="demo", char_id="lengxufan", message="你刚才说杀我？",
        thread_id="main",
    )
    assert len(r2["recalled_memories"]) >= 1, (
        f"第二轮 recalled 为空，保底召回未生效：{r2['recalled_memories']}"
    )


# ---- 非法输入不污染存储 ----
def test_empty_message_raises_orchestration_error(stack):
    with pytest.raises(OrchestrationError) as exc:
        stack.orchestrator.handle_chat(
            user_id="demo", char_id="lengxufan", message="",
        )
    assert exc.value.status_code == 400
    # 确认没写任何事件
    assert len(stack.events.list_events(limit=0)) == 0


def test_unknown_char_raises_404_and_no_events(stack):
    with pytest.raises(OrchestrationError) as exc:
        stack.orchestrator.handle_chat(
            user_id="demo", char_id="nobody", message="你好。",
        )
    assert exc.value.status_code == 404
    assert len(stack.events.list_events(limit=0)) == 0
