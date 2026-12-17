"""安全重置 V2 运行时：先全量备份，再重建空事件链 + 种子实体。

只操作事件链、场景状态、实体库、关系库和 world/；
memories.json / cognition.json / migration_ledger.json 清空但不重建。
"""
from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from events.models import SceneState


# 需要清空并重建的文件/目录（相对 data_dir）
_RESET_TARGETS = (
    "events.jsonl",          # 事件链（清空为 0 行）
    "scene.json",            # 场景状态（重建为默认 SceneState）
    "entities.json",         # 实体库（seed_demo_world 会重建）
    "relations.jsonl",       # 关系库（seed_demo_world 会重建）
    "world",                 # 世界树目录（seed_demo_world 会重建）
    "memories.json",         # 记忆库（清空）
    "cognition.json",        # 认知状态（清空）
    "migration_ledger.json", # 迁移账本（清空）
)

# 种子实体：清空上面文件后是否调用 seed_demo_world 重建
_SEED_MODULE_NAME = "seed_demo_world"


@dataclass
class ResetReport:
    """重置结果。"""
    v2_data_dir: str
    backup_dir: str           # 本次创建的备份目录
    backup_size_bytes: int    # 备份总大小
    events_file: str          # 重建后的 events.jsonl 绝对路径
    scene_file: str
    resets_performed: List[str] = field(default_factory=list)
    seeded: bool = False
    seed_report: Optional[Dict[str, Any]] = None
    dry_run: bool = False
    errors: List[str] = field(default_factory=list)


def reset_event_chain(
    v2_data_dir: str,
    backup_dir: str,
    *,
    seed: bool = True,
    dry_run: bool = False,
) -> ResetReport:
    """备份 → 清空重建 V2 运行时数据目录。

    Args:
        v2_data_dir: 虚拟生命体数据根目录（含 events.jsonl / scene.json / world/ 等）。
        backup_dir: 备份根目录，本函数会在其下创建
                    "{timestamp}_backup_{random}" 子目录存放完整快照。
        seed: 清空后是否调用 seed_demo_world 注入种子实体（角色/势力/关系）。
        dry_run: 只规划步骤，不真正写盘/删除。

    Returns:
        ResetReport 包含备份路径、重建文件、种子执行情况与错误列表。
    """
    v2_data_dir = os.path.abspath(v2_data_dir)
    backup_dir = os.path.abspath(backup_dir)

    if not os.path.isdir(v2_data_dir):
        return ResetReport(
            v2_data_dir=v2_data_dir,
            backup_dir="",
            backup_size_bytes=0,
            events_file=os.path.join(v2_data_dir, "events.jsonl"),
            scene_file=os.path.join(v2_data_dir, "scene.json"),
            dry_run=dry_run,
            errors=[f"v2_data_dir 不存在: {v2_data_dir}"],
        )

    # ---- Step 1: 备份 ----
    if dry_run:
        backup_path = os.path.join(backup_dir, _timestamp_tag() + "_dryrun")
        backup_size = _estimate_dir_size(v2_data_dir)
    else:
        os.makedirs(backup_dir, exist_ok=True)
        backup_path = os.path.join(backup_dir, _timestamp_tag())
        shutil.copytree(v2_data_dir, backup_path, symlinks=False)
        backup_size = _estimate_dir_size(backup_path)

    report = ResetReport(
        v2_data_dir=v2_data_dir,
        backup_dir=backup_path,
        backup_size_bytes=backup_size,
        events_file=os.path.join(v2_data_dir, "events.jsonl"),
        scene_file=os.path.join(v2_data_dir, "scene.json"),
        dry_run=dry_run,
    )

    # ---- Step 2: 清空重建 ----
    for target in _RESET_TARGETS:
        target_path = os.path.join(v2_data_dir, target)
        if not os.path.exists(target_path):
            continue
        if dry_run:
            report.resets_performed.append(target + " (dry-run: 计划删除)")
            continue
        try:
            if os.path.isdir(target_path):
                shutil.rmtree(target_path)
            else:
                os.remove(target_path)
            report.resets_performed.append(target)
        except Exception as exc:
            report.errors.append(f"删除 {target} 失败: {exc}")

    # ---- Step 3: 重建空 events.jsonl + 默认 scene.json ----
    if not dry_run and not report.errors:
        os.makedirs(v2_data_dir, exist_ok=True)
        # 空事件链：创建空文件（0 条记录，GENESIS_HASH 作为隐式链头）
        with open(report.events_file, "w", encoding="utf-8") as f:
            pass
        # 默认场景状态
        scene = SceneState()
        scene_path = os.path.join(v2_data_dir, "scene.json")
        with open(scene_path, "w", encoding="utf-8") as f:
            json.dump(scene.to_dict(), f, ensure_ascii=False, indent=2)

    # ---- Step 4: 种子实体（可选）----
    if seed and not dry_run and not report.errors:
        try:
            seed_fn = _load_seed_function()
            seed_report = seed_fn(data_dir=v2_data_dir, world_dir=None, dry_run=False)
            report.seeded = True
            report.seed_report = seed_report
        except Exception as exc:
            report.errors.append(f"种子实体注入失败: {exc}")

    return report


# ---- 辅助 ----

def _timestamp_tag() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:20]


def _estimate_dir_size(path: str) -> int:
    total = 0
    if not os.path.exists(path):
        return 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            full = os.path.join(root, name)
            try:
                total += os.path.getsize(full)
            except OSError:
                pass
    return total


def _load_seed_function():
    """动态导入 seed_demo_world.seed，避免顶层 import 触发不必要的依赖。"""
    import importlib
    import sys

    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)
    module = importlib.import_module(_SEED_MODULE_NAME)
    return getattr(module, "seed")
