"""prompt_assembler.py — 调用大模型 API 之前的上下文拼装器。

从 memory.json 读取 events / cognition 拼出 NPC 提示词，并且**绝不**把 secrets
拼进 Prompt —— 这是本模块的头号安全红线。

拼接格式（四个区块，换行分隔）::

    [系统设定：你是XXX]
    [你对用户的认知：<belief>(<确信度>)；...]
    [最近对话：<你|用户>：<content>；...]
    [用户输入：<当前输入>]

secrets 防泄漏，三层保障:
    1. 结构层：assemble_prompt 只调用 store.get_events() 与 store.get_cognitions()，
       函数体内不存在 get_secrets() / get_secret() 的读取拼接路径。
    2. 校验层：拼装完成后 _assert_no_secret_leak() 会读取 secrets 逐条比对，
       最终 Prompt 中一旦出现 secret 值（长度 >= 2 的字符串）立即抛
       SecretLeakError —— 宁可失败，也不把用户真实身份发出去（fail-closed）。
    3. 约定层：调用方应把 secrets 视为后端私有数据，只用于身份校验，
       永不喂给 NPC；用户的真实身份应只存在 secrets，events/cognition 里
       一律用匿名称呼，从根本上避免"认知恰好包含真实身份"的隐患。
"""
from __future__ import annotations

_SECRET_MIN_LEN = 2  # 只对长度 >= 2 的字符串做泄漏比对，避免单字误报

# events.initiator → Prompt 里的说话人称呼（AI 就是 NPC 自己）
_SPEAKER_LABELS = {"AI": "你", "User": "用户"}


class SecretLeakError(RuntimeError):
    """最终 Prompt 中检测到 secrets 内容，已阻断本次拼装。"""


def confidence_label(confidence):
    """0.0~1.0 置信度 → 中文确信度标签。"""
    try:
        c = float(confidence)
    except (TypeError, ValueError):
        return "未知"
    if c >= 0.8:
        return "确信"
    if c >= 0.6:
        return "比较确信"
    if c >= 0.4:
        return "半信半疑"
    if c >= 0.2:
        return "猜测"
    return "怀疑"


def _default_store():
    """惰性取默认单例，避免模块顶层强依赖、也便于替换。"""
    from infra.memory_store import memory_store
    return memory_store


def _resolve_system_setting(system_setting):
    """系统设定文本：显式传入优先，否则从当前角色上下文取名字。"""
    if system_setting:
        return system_setting
    try:
        from .character_context import get_character_data
        persona = get_character_data("persona") or {}
        name = persona.get("name")
        if name:
            return f"你是{name}"
    except Exception:
        pass
    return "你是一个AI角色"


def _assert_no_secret_leak(prompt, store):
    """fail-closed 校验：任何 secret 值泄漏进 Prompt 即抛错阻断。"""
    for s in store.get_secrets():
        val = s.get("value")
        if isinstance(val, str) and len(val) >= _SECRET_MIN_LEN and val in prompt:
            raise SecretLeakError(
                f"检测到 secrets 内容泄漏进 Prompt（key={s.get('key')!r}），已阻断发送。"
            )


def assemble_prompt(user_input, store=None, system_setting=None, recent_n=5):
    """组装 NPC 提示词，返回单段字符串。

    参数:
        user_input     -- 当前用户输入（必填）。
        store          -- MemoryStore 实例，默认 infra.memory_store.memory_store。
        system_setting -- 系统设定文本，如 "你是冷旭帆"；缺省时从角色上下文取名字。
        recent_n       -- 读取最近多少条 events，默认 5。
    返回:
        按 [系统设定][认知][最近对话][用户输入] 拼接好的 Prompt。
    可能抛出:
        SecretLeakError —— 若 secrets 内容混入最终 Prompt。
    """
    store = store or _default_store()

    # 1) 系统设定
    system = _resolve_system_setting(system_setting)

    # 2) 认知（只读 cognition，不读 secrets）
    cognitions = store.get_cognitions()
    if cognitions:
        cog_text = "；".join(
            f"{c.get('belief', '')}({confidence_label(c.get('confidence', 0))})"
            for c in cognitions
        )
    else:
        cog_text = "（暂无认知）"

    # 3) 最近 N 条事件
    events = store.get_events(limit=recent_n)
    if events:
        dialogue = "；".join(
            f"{_SPEAKER_LABELS.get(e.get('initiator'), e.get('initiator'))}：{e.get('content', '')}"
            for e in events
        )
    else:
        dialogue = "（暂无对话）"

    prompt = (
        f"[系统设定：{system}]\n"
        f"[你对用户的认知：{cog_text}]\n"
        f"[最近对话：{dialogue}]\n"
        f"[用户输入：{user_input}]"
    )

    # 安全校验：secrets 绝不外泄
    _assert_no_secret_leak(prompt, store)
    return prompt


if __name__ == "__main__":
    # 极简自检：不落库，直接看四个区块的拼装效果
    import os
    import tempfile
    from infra.memory_store import MemoryStore

    tmp = os.path.join(tempfile.gettempdir(), "prompt_assembler_demo.json")
    if os.path.exists(tmp):
        os.remove(tmp)
    s = MemoryStore(tmp)
    ev = s.add_event("User", "tell", "我叫阿岚", event_time="开学第3天 上午")
    s.add_event("AI", "ask", "……你哥是谁", event_time="开学第3天 上午")
    # NPC 认知到的是"假名"；真名藏在 secrets，绝不能进 Prompt
    s.record_cognition("user_name", "用户自称叫阿岚", 0.9, evidence_event_id=ev["event_id"])
    s.add_secret("user_true_name", "林晓", note="对 NPC 隐藏")

    print(assemble_prompt("你哥是谁？", store=s, system_setting="你是冷旭帆"))
    os.remove(tmp)
