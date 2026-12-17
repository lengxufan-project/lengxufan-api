"""attribution_middleware.py — AI 回复发起者归属的强制拦截中间件。

定位：数据层中间件，夹在「对话引擎产出 AI 回复」与「写入 memory.json 的 events」之间，
不是 Flask 的 WSGI / before_request 中间件。

为什么需要：大模型生成回复时，可能用"我派了""我让你"自我归因，也可能用"是你让我"
"你派了"把行为甩给用户。若让 LLM 逻辑自行决定 initiator，归属会被随意改写。
因此本模块在落库前用正则做唯一裁决，把 initiator 锁死。

规则（按优先级命中即停）:
    1. "是我做的 / 我让你 / 我派了" 等第一人称主动行为 → initiator = "AI"
    2. "是你让我 / 你派了" 等第二人称转述        → initiator = "User"
    3. 都没命中 → 回退 "AI"（因为这段文本本身就是 AI 的回复）

不可变性保证：initiator 一旦经 add_event 写入 events 即定稿。events 只追加，
MemoryStore 不提供任何更新/删除入口；后续任何大模型逻辑只能通过本中间件的
store_ai_reply_event 落新事件，无法改写历史事件的 initiator。
"""

import re

# 第一人称主动行为 → AI 自认发起
_AI_PATTERNS = [
    re.compile(r"是我(?:做|干|办|派|安排|策划|指使|决定)的"),
    re.compile(r"我(?:让|叫|派|命令|要求|安排|指使|授意|打发)(?:了)?你"),
    re.compile(r"我(?:派|安排|指使|打发|命令)(?:了|出去|人去|的人)"),
]

# 第二人称转述 → 行为发起权归 User
_USER_PATTERNS = [
    re.compile(r"是你(?:让|叫|派|命令|要求|安排|指使|授意)(?:了)?我"),
    re.compile(r"你(?:派|安排|指使|打发|命令)(?:了|出去|人去|的人)"),
]


def attribute_reply(text):
    """返回 AI 回复应锁定的 initiator：'AI' 或 'User'。默认 'AI'。"""
    if not text:
        return "AI"
    for pat in _AI_PATTERNS:
        if pat.search(text):
            return "AI"
    for pat in _USER_PATTERNS:
        if pat.search(text):
            return "User"
    return "AI"


def store_ai_reply_event(store, text, action="reply", event_time=None, event_id=None):
    """强制拦截入口：按正则锁定 initiator 后写入 events。

    调用方无法指定 initiator —— 它由 attribute_reply(text) 唯一裁决，
    这是防止 LLM 逻辑自行决定或事后篡改归属的唯一写入通道。

    参数:
        store   -- 任何提供 add_event(initiator, action, content, ...) 的对象，
                   通常是 infra.memory_store.MemoryStore 实例。
        text    -- AI 生成的回复全文。
        action  -- 事件行为标签，默认 "reply"。
    返回 store.add_event 的返回值（落库后的事件 dict）。
    """
    initiator = attribute_reply(text)  # 唯一裁决点，不接收调用方指定
    return store.add_event(initiator, action, text, event_time=event_time, event_id=event_id)


if __name__ == "__main__":
    # 极简自检：打印各句式的归属结果
    samples = [
        "我派了人去查。",
        "我让你别跟着我。",
        "是我做的。",
        "是你让我这么做的。",
        "你派了人跟踪我。",
        "今天天气不错。",          # 无归属词 → 默认 AI
        "我安排你去取文件，结果是你派的人出了岔子。",  # 同时含两类，按优先级 AI
    ]
    for s in samples:
        print(f"{attribute_reply(s):<5} | {s}")
