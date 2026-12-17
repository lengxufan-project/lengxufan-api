"""演示世界数据注入（幂等）。

用途：一次生成 20 个角色 + 5 个势力写进实体库与 world 目录，让前端各页面不空。
- 已存在的实体 / 关系会跳过，重复运行全部 skip；
- 只写实体库、world/characters、world/factions、relations.jsonl，不写事件链、不推进场景钟。

用法：
    python seed_demo_world.py
    python seed_demo_world.py --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from typing import Any, Dict, List, Mapping, Optional, Sequence

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATA_DIR = os.path.join(BACKEND_DIR, "data", "runtime", "virtual_being_v2")

FACTIONS: Sequence[Dict[str, Any]] = (
    {"name": "潜龙学院", "信条": "以规矩换安稳", "驻地": "潜龙城北麓", "势力范围": "城北学区与后山"},
    {"name": "青云宗", "信条": "剑锋所指，道理自明", "驻地": "青云峰", "势力范围": "西岭诸峰"},
    {"name": "黑水商会", "信条": "账清则人不乱", "驻地": "黑水港七号仓", "势力范围": "港口与商路"},
    {"name": "夜巡司", "信条": "灯下无暗事", "驻地": "内城巡灯署", "势力范围": "内城宵禁线"},
    {"name": "赤砂教团", "信条": "砂下埋真相", "驻地": "赤砂谷", "势力范围": "南漠古道"},
)

CHARACTERS: Sequence[Dict[str, Any]] = (
    {"name": "冷旭帆", "gender": "男", "faction": "潜龙学院", "职位": "外门学员", "居所": "999室", "特质": "守序而固执"},
    {"name": "黄景云", "gender": "男", "faction": "潜龙学院", "职位": "外门学员", "居所": "307室", "特质": "圆滑健谈"},
    {"name": "叶青辞", "gender": "女", "faction": "潜龙学院", "职位": "图书馆管理员", "居所": "藏书楼东厢", "特质": "过目不忘"},
    {"name": "周衍", "gender": "男", "faction": "潜龙学院", "职位": "执剑教习", "居所": "演武场值房", "特质": "严苛护短"},
    {"name": "苏挽舟", "gender": "女", "faction": "潜龙学院", "职位": "医疗部医师", "居所": "药庐后院", "特质": "冷静寡言"},
    {"name": "沈见山", "gender": "男", "faction": "夜巡司", "职位": "守夜人", "居所": "巡灯署三层", "特质": "沉默可靠"},
    {"name": "裴照野", "gender": "男", "faction": "夜巡司", "职位": "巡夜队长", "居所": "内城东哨", "特质": "雷厉风行"},
    {"name": "宋无咎", "gender": "男", "faction": "夜巡司", "职位": "狱吏", "居所": "地牢值房", "特质": "记仇"},
    {"name": "顾长风", "gender": "男", "faction": "青云宗", "职位": "外门执事", "居所": "青云峰半山", "特质": "重规矩"},
    {"name": "白露霜", "gender": "女", "faction": "青云宗", "职位": "剑修", "居所": "听雪崖", "特质": "冷冽直率"},
    {"name": "陆知微", "gender": "男", "faction": "青云宗", "职位": "藏经阁掌书", "居所": "藏经阁", "特质": "博闻强记"},
    {"name": "罗青鸾", "gender": "女", "faction": "青云宗", "职位": "器修", "居所": "铸剑谷", "特质": "惜字如金"},
    {"name": "江砚秋", "gender": "女", "faction": "黑水商会", "职位": "账房", "居所": "七号仓账房", "特质": "精于算计"},
    {"name": "程观澜", "gender": "男", "faction": "黑水商会", "职位": "商队领队", "居所": "港口驿馆", "特质": "胆大心细"},
    {"name": "温回雪", "gender": "女", "faction": "黑水商会", "职位": "情报贩子", "居所": "码头酒肆", "特质": "笑里藏刀"},
    {"name": "阮清和", "gender": "女", "faction": "黑水商会", "职位": "学徒", "居所": "七号仓后院", "特质": "好学"},
    {"name": "韩烬", "gender": "男", "faction": "赤砂教团", "职位": "祭司", "居所": "赤砂祭坛", "特质": "狂热"},
    {"name": "秦九霄", "gender": "男", "faction": "赤砂教团", "职位": "砂卫", "居所": "谷口营寨", "特质": "悍勇"},
    {"name": "谢云停", "gender": "女", "faction": "赤砂教团", "职位": "占卜师", "居所": "砂井旁", "特质": "故弄玄虚"},
    {"name": "柳承影", "gender": "女", "faction": "", "职位": "散修", "居所": "城南破庙", "特质": "独来独往"},
)

# (源, 目标, 目标类型, 关系类型, 说明)；目标不在实体库时 target_entity_id 留空。
RELATIONS: Sequence[Dict[str, Any]] = (
    {"source": "冷旭帆", "target": "潜龙学院", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "登记在册的外门学员"},
    {"source": "黄景云", "target": "潜龙学院", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "外门学员"},
    {"source": "叶青辞", "target": "潜龙学院", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "藏书楼管理员"},
    {"source": "周衍", "target": "潜龙学院", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "执剑教习"},
    {"source": "苏挽舟", "target": "潜龙学院", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "医疗部医师"},
    {"source": "沈见山", "target": "夜巡司", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "巡灯署守夜人"},
    {"source": "裴照野", "target": "夜巡司", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "巡夜队长"},
    {"source": "宋无咎", "target": "夜巡司", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "地牢狱吏"},
    {"source": "顾长风", "target": "青云宗", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "外门执事"},
    {"source": "白露霜", "target": "青云宗", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "听雪崖剑修"},
    {"source": "陆知微", "target": "青云宗", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "藏经阁掌书"},
    {"source": "罗青鸾", "target": "青云宗", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "铸剑谷器修"},
    {"source": "江砚秋", "target": "黑水商会", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "七号仓账房"},
    {"source": "程观澜", "target": "黑水商会", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "商队领队"},
    {"source": "温回雪", "target": "黑水商会", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "码头情报贩子"},
    {"source": "阮清和", "target": "黑水商会", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "仓房学徒"},
    {"source": "韩烬", "target": "赤砂教团", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "赤砂祭坛祭司"},
    {"source": "秦九霄", "target": "赤砂教团", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "谷口砂卫"},
    {"source": "谢云停", "target": "赤砂教团", "source_type": "character", "target_type": "faction", "type": "隶属", "reason": "教团占卜师"},
    {"source": "冷旭帆", "target": "黄景云", "source_type": "character", "target_type": "character", "type": "同窗", "reason": "同住北区宿舍"},
    {"source": "冷旭帆", "target": "周衍", "source_type": "character", "target_type": "character", "type": "师徒", "reason": "随其学剑"},
    {"source": "冷旭帆", "target": "青云宗", "source_type": "character", "target_type": "faction", "type": "敌对", "reason": "争夺后山物资"},
    {"source": "沈见山", "target": "裴照野", "source_type": "character", "target_type": "character", "type": "上下级", "reason": "巡夜调度"},
    {"source": "宋无咎", "target": "沈见山", "source_type": "character", "target_type": "character", "type": "同僚", "reason": "夜巡司共事"},
    {"source": "顾长风", "target": "白露霜", "source_type": "character", "target_type": "character", "type": "同门", "reason": "青云宗内外门往来"},
    {"source": "江砚秋", "target": "程观澜", "source_type": "character", "target_type": "character", "type": "合作", "reason": "商队账目与押运"},
    {"source": "温回雪", "target": "江砚秋", "source_type": "character", "target_type": "character", "type": "竞争", "reason": "争夺港口消息渠道"},
    {"source": "韩烬", "target": "秦九霄", "source_type": "character", "target_type": "character", "type": "主从", "reason": "教团祭司与砂卫"},
    {"source": "柳承影", "target": "白露霜", "source_type": "character", "target_type": "character", "type": "旧识", "reason": "城南破庙一面之缘"},
    {"source": "冷旭帆", "target": "未登记势力", "source_type": "character", "target_type": None, "type": "敌对", "reason": "身份尚未登记"},
    {"source": "韩烬", "target": "北境商队", "source_type": "character", "target_type": None, "type": "交易", "reason": "教团外部采买"},
)


def _relation_id(source: str, target: str, rel_type: str) -> str:
    digest = hashlib.sha1(f"{source}|{target}|{rel_type}".encode("utf-8")).hexdigest()
    return f"seed_rel_{digest[:16]}"


def _build_services(data_dir: str, world_dir: str):
    from entities import EntityService, JsonEntityRepository
    from relations import JsonlRelationRepository, RelationService
    from services.entity_markdown import EntityMarkdownService

    entities = EntityService(JsonEntityRepository(os.path.join(data_dir, "entities.json")))
    archive = EntityMarkdownService(entities=entities, world_dir=world_dir)
    relations = RelationService(
        JsonlRelationRepository(os.path.join(data_dir, "relations.jsonl")), entities
    )
    return entities, archive, relations


def seed(
    *,
    data_dir: Optional[str] = None,
    world_dir: Optional[str] = None,
    dry_run: bool = False,
) -> Dict[str, Any]:
    base = os.path.abspath(
        data_dir or os.environ.get("VB_V2_DATA_DIR") or DEFAULT_DATA_DIR
    )
    world = os.path.abspath(
        os.path.normpath(world_dir or os.environ.get("VB_WORLD_DIR") or os.path.join(base, "world"))
    )
    entities, archive, relations = _build_services(base, world)

    report: Dict[str, Any] = {
        "dry_run": dry_run,
        "data_dir": base,
        "world_dir": world,
        "created_factions": 0,
        "created_characters": 0,
        "skipped_entities": 0,
        "created_relations": 0,
        "skipped_relations": 0,
        "errors": [],
        "created_ids": [],
    }

    for faction in FACTIONS:
        entity_id = f"faction:{faction['name']}"
        if entities.has_entity(entity_id):
            report["skipped_entities"] += 1
            continue
        if dry_run:
            report["created_factions"] += 1
            report["created_ids"].append(entity_id)
            continue
        attrs = {key: value for key, value in faction.items() if key != "name"}
        try:
            archive.create(name=faction["name"], entity_type="faction", public_attributes=attrs)
            report["created_factions"] += 1
            report["created_ids"].append(entity_id)
        except Exception as exc:
            report["errors"].append({"name": faction["name"], "reason": str(exc)})

    for character in CHARACTERS:
        entity_id = f"character:{character['name']}"
        if entities.has_entity(entity_id):
            report["skipped_entities"] += 1
            continue
        if dry_run:
            report["created_characters"] += 1
            report["created_ids"].append(entity_id)
            continue
        attrs = {key: value for key, value in character.items() if key not in {"name", "gender"}}
        try:
            archive.create(
                name=character["name"],
                entity_type="character",
                public_attributes=attrs,
            )
            report["created_characters"] += 1
            report["created_ids"].append(entity_id)
        except Exception as exc:
            report["errors"].append({"name": character["name"], "reason": str(exc)})

    from relations import RelationRecord

    for item in RELATIONS:
        source_id = f"{item['source_type']}:{item['source']}"
        target_type = item.get("target_type")
        target_id = f"{target_type}:{item['target']}" if target_type else None
        relation_id = _relation_id(item["source"], item["target"], item["type"])
        if relations.has_relation(relation_id):
            report["skipped_relations"] += 1
            continue
        record = RelationRecord(
            relation_id=relation_id,
            source_entity_id=source_id,
            target_entity_id=target_id,
            target_name=item["target"],
            type=item["type"],
            reason=item["reason"],
            source_type=item["source_type"],
            target_type=target_type,
            source_anchor={"file": "seed_demo_world.py", "quote": item["reason"]},
            confidence=0.6,
        )
        if dry_run:
            report["created_relations"] += 1
            continue
        relations.add_if_absent(record)
        report["created_relations"] += 1

    return report


def _print_summary(report: Mapping[str, Any]) -> None:
    mode = "DRY-RUN（不写盘）" if report["dry_run"] else "真实写入"
    print(
        "[seed_demo_world] {mode}｜新建势力 {f}｜新建角色 {c}｜跳过实体 {se}｜"
        "新建关系 {r}｜跳过关系 {sr}｜错误 {e}".format(
            mode=mode,
            f=report["created_factions"],
            c=report["created_characters"],
            se=report["skipped_entities"],
            r=report["created_relations"],
            sr=report["skipped_relations"],
            e=len(report["errors"]),
        )
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="演示世界数据注入（幂等）")
    parser.add_argument("--dry-run", action="store_true", help="只统计不写入")
    parser.add_argument("--data-dir", default=None)
    parser.add_argument("--world-dir", default=None)
    args = parser.parse_args(argv)
    report = seed(data_dir=args.data_dir, world_dir=args.world_dir, dry_run=args.dry_run)
    _print_summary(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
