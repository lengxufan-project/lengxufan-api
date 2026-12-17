"""整库导出：把一个世界渲染成单个 Markdown / 自包含 HTML 单文件。

约束：
- 纯只读，不写事件链、不推进场景钟；
- 默认排除旧数据草稿层（public_attributes.old_data_draft = true）；
- 输出不含时间戳，重复导出字节级稳定。
"""
from __future__ import annotations

import html
from typing import Any, Dict, List, Mapping, Sequence


BUNDLE_TITLE = "世界档案总览"
EXPORT_NOTE = "只读快照；不含事件链、记忆与旧数据草稿层。"


def _attrs_text(attrs: Mapping[str, Any]) -> List[str]:
    lines: List[str] = []
    for key in sorted(attrs.keys()):
        value = attrs[key]
        if isinstance(value, (list, tuple)):
            value = "、".join(str(item) for item in value)
        elif isinstance(value, Mapping):
            value = "；".join(f"{k}={v}" for k, v in sorted(value.items()))
        lines.append(f"- {key}：{value}")
    return lines


def build_bundle(
    entities: Sequence[Mapping[str, Any]],
    relations: Sequence[Mapping[str, Any]],
) -> Dict[str, Any]:
    """按 entity_type 分组，并把关系挂到源实体上。"""
    draft_ids = {
        str(item.get("entity_id"))
        for item in entities
        if (item.get("public_attributes") or {}).get("old_data_draft")
    }
    visible = [item for item in entities if str(item.get("entity_id")) not in draft_ids]
    visible_ids = {str(item.get("entity_id")) for item in visible}

    factions = sorted(
        [item for item in visible if str(item.get("entity_type")) == "faction"],
        key=lambda item: str(item.get("name") or ""),
    )
    characters = sorted(
        [item for item in visible if str(item.get("entity_type")) == "character"],
        key=lambda item: str(item.get("name") or ""),
    )

    kept_relations = [
        dict(item) for item in relations
        if str(item.get("source_entity_id")) not in draft_ids
    ]
    kept_relations.sort(key=lambda item: str(item.get("relation_id") or ""))
    by_source: Dict[str, List[Dict[str, Any]]] = {}
    for item in kept_relations:
        by_source.setdefault(str(item.get("source_entity_id") or ""), []).append(item)

    def members_of(faction_name: str) -> List[str]:
        names = []
        for character in characters:
            attrs = character.get("public_attributes") or {}
            if str(attrs.get("faction") or "").strip() == faction_name:
                names.append(str(character.get("name") or ""))
        return names

    return {
        "title": BUNDLE_TITLE,
        "note": EXPORT_NOTE,
        "factions": [
            {
                "entity_id": str(item.get("entity_id") or ""),
                "name": str(item.get("name") or ""),
                "attributes": dict(item.get("public_attributes") or {}),
                "members": members_of(str(item.get("name") or "")),
                "relations": by_source.get(str(item.get("entity_id") or ""), []),
            }
            for item in factions
        ],
        "characters": [
            {
                "entity_id": str(item.get("entity_id") or ""),
                "name": str(item.get("name") or ""),
                "gender": str(item.get("gender") or "未知"),
                "attributes": dict(item.get("public_attributes") or {}),
                "faction": str((item.get("public_attributes") or {}).get("faction") or ""),
                "relations": by_source.get(str(item.get("entity_id") or ""), []),
            }
            for item in characters
        ],
        "relations": kept_relations,
        "stats": {
            "entities": len(visible),
            "factions": len(factions),
            "characters": len(characters),
            "relations": len(kept_relations),
            "drafts_excluded": len(draft_ids),
        },
        "draft_ids_excluded": sorted(draft_ids),
        "visible_entity_ids": sorted(visible_ids),
    }


def _relation_line(item: Mapping[str, Any], entities_by_id: Mapping[str, str]) -> str:
    target_id = item.get("target_entity_id")
    target = entities_by_id.get(str(target_id)) if target_id else None
    label = target or str(item.get("target_name") or "")
    if not target:
        label = f"{label}（未挂载）"
    reason = str(item.get("reason") or "").strip()
    suffix = f"：{reason}" if reason else ""
    return f"- {label}（{item.get('type') or 'related'}）{suffix}"


def render_markdown(bundle: Mapping[str, Any]) -> str:
    lines: List[str] = [f"# {bundle['title']}", "", f"> {bundle['note']}", ""]
    stats = bundle["stats"]
    lines.append(
        f"统计：实体 {stats['entities']}（势力 {stats['factions']} / 角色 "
        f"{stats['characters']}），关系 {stats['relations']}，"
        f"排除草稿 {stats['drafts_excluded']}。"
    )
    lines.append("")

    entities_by_id = {}
    for item in list(bundle["factions"]) + list(bundle["characters"]):
        entities_by_id[item["entity_id"]] = item["name"]

    lines.append(f"## 势力（{stats['factions']}）")
    lines.append("")
    for faction in bundle["factions"]:
        lines.append(f"### {faction['name']}")
        lines.append(f"- entity_id：{faction['entity_id']}")
        if faction["attributes"]:
            lines.extend(_attrs_text(faction["attributes"]))
        if faction["members"]:
            lines.append(f"- 成员（{len(faction['members'])}）：" + "、".join(faction["members"]))
        for relation in faction["relations"]:
            lines.append(_relation_line(relation, entities_by_id))
        lines.append("")

    lines.append(f"## 角色（{stats['characters']}）")
    lines.append("")
    for character in bundle["characters"]:
        lines.append(f"### {character['name']}")
        lines.append(f"- entity_id：{character['entity_id']}")
        lines.append(f"- 性别：{character['gender']}")
        if character["faction"]:
            lines.append(f"- 阵营：{character['faction']}")
        if character["attributes"]:
            lines.extend(_attrs_text(character["attributes"]))
        for relation in character["relations"]:
            lines.append(_relation_line(relation, entities_by_id))
        lines.append("")

    lines.append(f"## 关系总览（{stats['relations']}）")
    lines.append("")
    lines.append("| 源 | 类型 | 目标 | 状态 |")
    lines.append("| --- | --- | --- | --- |")
    for relation in bundle["relations"]:
        source = entities_by_id.get(str(relation.get("source_entity_id") or ""), "")
        target = entities_by_id.get(str(relation.get("target_entity_id") or ""))
        label = target or str(relation.get("target_name") or "")
        status = "已挂载" if relation.get("target_entity_id") else "未挂载"
        lines.append(
            f"| {source} | {relation.get('type') or 'related'} | {label} | {status} |"
        )
    lines.append("")
    return "\n".join(lines)


_STYLE = """
body{margin:0;padding:32px;font-family:-apple-system,"Segoe UI","Noto Sans SC",sans-serif;
background:#f7f5f0;color:#26241f;line-height:1.7}
main{max-width:880px;margin:0 auto;background:#fffdf8;padding:36px 44px;
border:1px solid #e3ddd0;border-radius:14px;box-shadow:0 10px 30px rgba(38,36,31,.08)}
h1{font-size:28px;margin:0 0 6px;letter-spacing:.04em}
.note{color:#8a8272;font-size:13px;margin-bottom:22px}
.stats{display:flex;gap:12px;flex-wrap:wrap;margin:18px 0 26px}
.stat{background:#f1ece2;border-radius:9px;padding:10px 16px;font-size:13px}
.stat b{display:block;font-size:20px;color:#5c4a2f}
h2{font-size:20px;margin:30px 0 14px;padding-bottom:8px;border-bottom:2px solid #e8e1d4}
h3{font-size:16px;margin:18px 0 8px;color:#5c4a2f}
.card{border:1px solid #ece5d8;border-radius:10px;padding:14px 18px;margin:10px 0;background:#fffefb}
.card h3{margin-top:0}
ul{margin:6px 0 0 18px;padding:0}
li{margin:3px 0}
.tag{display:inline-block;background:#f3ede0;border-radius:6px;padding:1px 8px;
font-size:12px;margin-left:6px;color:#7a6a4f}
table{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}
th,td{border-bottom:1px solid #eee7da;padding:8px;text-align:left}
th{color:#8a8272;font-weight:600}
"""


def _attr_html(attrs: Mapping[str, Any]) -> str:
    if not attrs:
        return ""
    items = "".join(f"<li>{html.escape(line[2:])}</li>" for line in _attrs_text(attrs))
    return f"<ul>{items}</ul>"


def _relation_html(relation: Mapping[str, Any], entities_by_id: Mapping[str, str]) -> str:
    target = entities_by_id.get(str(relation.get("target_entity_id") or ""))
    label = target or str(relation.get("target_name") or "")
    status = "" if target else '<span class="tag">未挂载</span>'
    reason = str(relation.get("reason") or "").strip()
    reason_html = f"：{html.escape(reason)}" if reason else ""
    return (
        f"<li>{html.escape(label)}（{html.escape(str(relation.get('type') or 'related'))}）"
        f"{reason_html}{status}</li>"
    )


def render_html(bundle: Mapping[str, Any]) -> str:
    entities_by_id = {}
    for item in list(bundle["factions"]) + list(bundle["characters"]):
        entities_by_id[item["entity_id"]] = item["name"]

    stats = bundle["stats"]
    parts: List[str] = [
        "<!DOCTYPE html>",
        '<html lang="zh-CN"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        f"<title>{html.escape(str(bundle['title']))}</title>",
        f"<style>{_STYLE}</style></head><body><main>",
        f"<h1>{html.escape(str(bundle['title']))}</h1>",
        f'<div class="note">{html.escape(str(bundle["note"]))}</div>',
        '<div class="stats">',
        f'<div class="stat">实体<b>{stats["entities"]}</b></div>',
        f'<div class="stat">势力<b>{stats["factions"]}</b></div>',
        f'<div class="stat">角色<b>{stats["characters"]}</b></div>',
        f'<div class="stat">关系<b>{stats["relations"]}</b></div>',
        f'<div class="stat">排除草稿<b>{stats["drafts_excluded"]}</b></div>',
        "</div>",
        f"<h2>势力（{stats['factions']}）</h2>",
    ]
    for faction in bundle["factions"]:
        rel_html = "".join(
            _relation_html(relation, entities_by_id) for relation in faction["relations"]
        )
        members = "、".join(faction["members"]) or "—"
        parts.append(
            f'<div class="card"><h3>{html.escape(faction["name"])}</h3>'
            f'<div class="tag">{html.escape(faction["entity_id"])}</div>'
            f"{_attr_html(faction['attributes'])}"
            f"<div>成员（{len(faction['members'])}）：{html.escape(members)}</div>"
            + (f"<ul>{rel_html}</ul>" if rel_html else "")
            + "</div>"
        )

    parts.append(f"<h2>角色（{stats['characters']}）</h2>")
    for character in bundle["characters"]:
        rel_html = "".join(
            _relation_html(relation, entities_by_id) for relation in character["relations"]
        )
        parts.append(
            f'<div class="card"><h3>{html.escape(character["name"])}</h3>'
            f'<div class="tag">{html.escape(character["entity_id"])}</div>'
            f"<div>性别：{html.escape(character['gender'])}"
            f"{'｜阵营：' + html.escape(character['faction']) if character['faction'] else ''}</div>"
            f"{_attr_html(character['attributes'])}"
            + (f"<ul>{rel_html}</ul>" if rel_html else "")
            + "</div>"
        )

    parts.append(f"<h2>关系总览（{stats['relations']}）</h2>")
    parts.append("<table><thead><tr><th>源</th><th>类型</th><th>目标</th><th>状态</th></tr></thead><tbody>")
    for relation in bundle["relations"]:
        source = entities_by_id.get(str(relation.get("source_entity_id") or ""), "")
        target = entities_by_id.get(str(relation.get("target_entity_id") or ""))
        label = target or str(relation.get("target_name") or "")
        status = "已挂载" if relation.get("target_entity_id") else "未挂载"
        parts.append(
            "<tr>"
            f"<td>{html.escape(source)}</td>"
            f"<td>{html.escape(str(relation.get('type') or 'related'))}</td>"
            f"<td>{html.escape(label)}</td>"
            f"<td>{html.escape(status)}</td>"
            "</tr>"
        )
    parts.append("</tbody></table></main></body></html>")
    return "".join(parts)
