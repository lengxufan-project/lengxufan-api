"""character_life 服务（只读）。

只暴露 get_character_life(char_id)；不写入、不读 secrets。
"""
from __future__ import annotations

from typing import Any, Dict

from .config_loader import load_character_life


def get_character_life(char_id: str) -> Dict[str, Any]:
    """只读查询指定角色的生活卡。

    char_id 不存在 / 文件损坏 / default 缺失 → 返回内置默认字典副本。
    不读 secrets / 不写库 / 不抛错。
    """
    return load_character_life(char_id)
