"""事件模块异常。"""


class EventError(Exception):
    """事件模块基类异常。"""


class OwnershipLockViolation(EventError):
    """尝试修改 AI 发起的事件时抛出。"""

    def __init__(self, event_id, actor="unknown"):
        self.event_id = event_id
        self.actor = actor
        super().__init__(
            f"归属锁定：事件 {event_id} 由 AI 发起，{actor} 不得篡改"
        )


class AppendOnlyViolation(EventError):
    """事件存储只允许追加，不允许原地修改。"""


class EventIntegrityError(EventError):
    """事件哈希链校验失败。"""


class EventNotFound(EventError):
    def __init__(self, event_id):
        self.event_id = event_id
        super().__init__(f"事件不存在: {event_id}")
