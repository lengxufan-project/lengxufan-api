"""事件主线控制规则。

只用规则 + 关键词判定，不额外调用模型，避免增加延迟与成本。

主线生命周期：
- 用户开启新任务 → 生成新 thread_id，状态 active，轮数清零；
- 用户明确表示完成 → 状态 completed，主线回到 main；
- 同一主线持续超过 MAX_MAINLINE_TURNS 轮 → 自动完成，防止永久锁死；
- 新任务出现时直接顶替旧主线（旧主线视为已完成）。
"""
from __future__ import annotations

from typing import Optional

MAX_MAINLINE_TURNS = 8

# 明确开启新任务的说法；命中后才会生成新主线，避免每轮乱开线程。
TASK_START_KEYWORDS = (
    "我们去",
    "我们走吧",
    "我要去",
    "我想去",
    "带我去",
    "帮我",
    "去吃饭",
    "去车里",
    "去办事",
    "去医院",
    "去医务室",
    "去找",
)

# 明确结束当前任务的说法。
TASK_COMPLETE_KEYWORDS = (
    "到了",
    "办完了",
    "办好了",
    "结束了",
    "吃完了",
    "完成",
    "搞定",
    "算了",
    "不去了",
    "回去吧",
    "回宿舍",
)

_TASK_GOAL_max_LENGTH = 16


def detect_task_start(message: str) -> Optional[str]:
    """识别“开启新任务”，返回任务目标描述；无明确任务返回 None。"""
    text = str(message or "").strip()
    if not text:
        return None
    for keyword in TASK_START_KEYWORDS:
        index = text.find(keyword)
        if index < 0:
            continue
        goal = text[index:index + _TASK_GOAL_max_LENGTH]
        for separator in "。！？!?，,；;":
            cut = goal.find(separator)
            if cut > 0:
                goal = goal[:cut]
        goal = goal.strip()
        if goal:
            return goal
    return None


def is_mainline_complete(message: str) -> bool:
    """用户是否明确表示当前任务已完成。"""
    text = str(message or "")
    return any(keyword in text for keyword in TASK_COMPLETE_KEYWORDS)


def should_expire(turns: int) -> bool:
    """轮数达到上限时强制完成，避免主线永久锁死。"""
    return int(turns) >= MAX_MAINLINE_TURNS
