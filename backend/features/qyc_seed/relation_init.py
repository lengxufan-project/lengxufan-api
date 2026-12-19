"""按 qyc_initial_relations.json 初始化 relationship_stages（不写 events.jsonl，幂等）。

- 软肋配对（soft_pairs）先建：close_friend / intimacy=60 / trust=50；
- 8 人两两通用 pair：friend / intimacy=40 / trust=30（跳过已存在的软肋对）；
- 第9人（用户）入场：8 人对 user 的初始 pair：friend / intimacy=40 / trust=30；
- 全部走 create_default_pair（已存在则跳过），保证重复 seed 幂等且不覆盖运行时数据。
"""
from __future__ import annotations

import logging
from itertools import combinations
from typing import Any, Dict, List, Optional

from features.qyc_seed.config_loader import load_qyc_initial_relations
from features.relationship_stages.store import RelationshipStageStore

_logger = logging.getLogger(__name__)


def _build(store: RelationshipStageStore, a: str, b: str, stage: str, intimacy: int, trust: int) -> bool:
    if not a or not b:
        return False
    if store.get_pair(a, b) is not None:
        return False
    store.create_default_pair(
        a, b,
        initial_stage=stage,
        initial_intimacy=int(intimacy),
        initial_trust=int(trust),
    )
    return True


def apply_qyc_initial_relations(data_dir: Optional[str] = None) -> int:
    """应用 QYC 初始关系配置到指定 data_dir 的 relationship_stages。返回新建 pair 数。"""
    cfg = load_qyc_initial_relations()
    members: List[str] = [str(m) for m in (cfg.get("team_members") or []) if str(m).strip()]
    if len(members) < 2:
        return 0

    store = RelationshipStageStore(data_dir=data_dir)
    created = 0

    # 1) 软肋配对先建，避免被通用 friend 循环抢先占位
    for sp in (cfg.get("soft_pairs") or []):
        if not isinstance(sp, dict):
            continue
        if _build(
            store,
            str(sp.get("a") or ""),
            str(sp.get("b") or ""),
            str(sp.get("stage") or "close_friend"),
            int(sp.get("intimacy") or 60),
            int(sp.get("trust") or 50),
        ):
            created += 1

    # 2) 8 人两两通用 pair（C(8,2)=28），跳过已存在的软肋对
    default = cfg.get("team_default") or {}
    for a, b in combinations(members, 2):
        if _build(
            store, a, b,
            str(default.get("stage") or "friend"),
            int(default.get("intimacy") or 40),
            int(default.get("trust") or 30),
        ):
            created += 1

    # 3) 第9人（用户）入场：8 人对 user 的初始 pair
    onboarding = cfg.get("onboarding_user") or {}
    user_id = str(onboarding.get("user_entity_id") or "").strip()
    if user_id:
        for m in members:
            if _build(
                store, m, user_id,
                str(onboarding.get("stage") or "friend"),
                int(onboarding.get("intimacy") or 40),
                int(onboarding.get("trust") or 30),
            ):
                created += 1

    if created:
        _logger.info("[qyc_seed] 初始化关系完成：新建 %d 对（data_dir=%s）", created, data_dir or "<default>")
    return created
