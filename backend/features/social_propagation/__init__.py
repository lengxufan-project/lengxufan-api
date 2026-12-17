"""social_propagation 包（Phase 5A 传播层）。

职责：从 user / ai 文本中提取人名 → upsert shadow_entities → 为听者写 knowledge_edges → 控制系统事件。

是 Phase 5A 的单一传播入口；orchestrator.handle_chat 里调用 propagate_forward / propagate_backward。
"""
from features.social_propagation.propagation import (
    propagate_backward,
    propagate_forward,
)

__all__ = ["propagate_forward", "propagate_backward"]
