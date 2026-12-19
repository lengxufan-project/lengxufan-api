"""char_interaction —— char-char 对话的关系演化与 drives 满足（Phase 10D）。

只做「读取→计算→分发」：
- 不新建 pair 文件，复用 relationship_stages.json 与 drives.json；
- 不读 secrets / identity_core；
- 不写权威 entities.json / relations.jsonl；
- 不新增 events.jsonl 事件类型（阶段变化复用 relationship_stage_changed，
  驱动阈值跨越复用 drive_state_changed，均已在白名单内）。
"""
from __future__ import annotations

from features.char_interaction.scorer import score_interaction
from features.char_interaction.service import apply_interaction

__all__ = ["score_interaction", "apply_interaction"]
