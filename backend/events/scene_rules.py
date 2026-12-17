"""场景迁移规则表。

v2: 配置从 backend/config/scenes.json 加载，支持扩展关键词和场景元数据。
    文件缺失时自动回退到内置最小默认值，保持向后兼容。

只做轻量的关键词识别：命中明确的"去某处/在某处"意图才迁移，
没有明确意图时由 orchestrator 保持原地，避免每轮乱跳。
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from features.scenes.config_loader import (
    build_info_channels_map,
    build_location_intent_list,
    get_location_data,
    load_scenes_config,
)


def _lazy_load() -> None:
    """首次调用时从 scenes.json 刷新全局元组/字典；后续直接用缓存。"""
    global LOCATION_INTENTS, LOCATION_INFO_CHANNELS, _loaded
    if _loaded:
        return
    cfg = load_scenes_config()
    LOCATION_INTENTS = tuple(build_location_intent_list(cfg)) if build_location_intent_list(cfg) else _BUILTIN_INTENTS
    channels_map = build_info_channels_map(cfg)
    if channels_map:
        LOCATION_INFO_CHANNELS = channels_map
    _loaded = True


# ---- 内置兜底（scenes.json 缺失时使用） ----
_BUILTIN_INTENTS: Tuple[Tuple[str, Tuple[str, ...]], ...] = (
    ("食堂", ("去吃饭", "吃饭", "食堂", "餐厅", "打饭")),
    ("车里", ("去车里", "到车里", "上车", "车里", "开车")),
    ("医务室", ("医务室", "校医", "看病", "拿药", "病历")),
    ("操场", ("操场", "跑步", "训练场", "出操")),
    ("图书馆", ("图书馆", "借书", "自习室")),
)

_BUILTIN_CHANNELS: Dict[str, List[str]] = {
    "307室": ["307室室友在场，可以询问室友", "宿舍走廊有公告栏"],
    "食堂": ["食堂有窗口阿姨，可以打听今天的菜和作息"],
    "车里": ["车里只有同行者，能获取的信息限于车内对话"],
    "医务室": ["医务室有校医和病历，可以询问病情与病假时长"],
    "操场": ["操场有训练器材和值班教练"],
    "图书馆": ["图书馆有管理员和借阅记录"],
}

# 延迟加载：首次 detect_location_intent / info_channels_for 调用时才从 scenes.json 刷新。
LOCATION_INTENTS: Tuple[Tuple[str, Tuple[str, ...]], ...] = _BUILTIN_INTENTS
LOCATION_INFO_CHANNELS: Dict[str, List[str]] = dict(_BUILTIN_CHANNELS)
_loaded = False


def detect_location_intent(message: str) -> Optional[str]:
    """从用户消息中识别明确的地点迁移意图；无意图返回 None。"""
    _lazy_load()
    text = str(message or "")
    if not text:
        return None
    for location, keywords in LOCATION_INTENTS:
        if any(keyword in text for keyword in keywords):
            return location
    return None


def info_channels_for(location: str) -> List[str]:
    """返回该地点的信息渠道副本；未知地点返回空列表。"""
    _lazy_load()
    return list(LOCATION_INFO_CHANNELS.get(str(location or ""), ()))


def scene_visible_items(location: str) -> List[str]:
    """返回该场景可见物品列表；未知地点返回空列表。"""
    data = get_location_data(location)
    return [str(item) for item in (data.get("visible_items") or [])]


def scene_forbidden_items(location: str) -> List[str]:
    """返回该场景明确禁止出现的物品列表；未知地点返回空列表。"""
    data = get_location_data(location)
    return [str(item) for item in (data.get("forbidden_items") or [])]


def scene_environment(location: str) -> str:
    """返回该场景的环境描述；未知地点返回空字符串。"""
    data = get_location_data(location)
    return str(data.get("environment") or "")


def scene_danger_words(location: str) -> List[str]:
    """返回该场景的危险词列表；未知地点返回空列表。"""
    data = get_location_data(location)
    return [str(item) for item in (data.get("danger_words") or [])]


def scene_danger_level(location: str) -> int:
    """返回该场景的危险度（1-3）；未知地点返回 1。"""
    data = get_location_data(location)
    try:
        return int(data.get("danger_level", 1))
    except (TypeError, ValueError):
        return 1


def reload_scenes_config() -> None:
    """手动触发从 scenes.json 重新加载（测试或热更新用）。"""
    global _loaded, LOCATION_INTENTS, LOCATION_INFO_CHANNELS
    from features.scenes.config_loader import reset_cache as _reset_cache
    _reset_cache()
    _loaded = False
    _lazy_load()
