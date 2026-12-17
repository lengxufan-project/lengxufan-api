"""导入/导出门面 —— world_bundle / relations / text_import / path_import / decompose。"""
from __future__ import annotations

import os
from typing import Any, Dict


def world_bundle_impl(orch: Any, *, fmt: str) -> Dict[str, Any]:
    from services.world_export import build_bundle, render_html, render_markdown
    from runtime.orchestrator import OrchestrationError

    normalized = str(fmt or "markdown").strip().lower()
    if normalized in {"md", "markdown"}:
        normalized = "markdown"
    elif normalized != "html":
        raise OrchestrationError("format 只支持 markdown 或 html", 400)
    if orch._relations is None:
        raise OrchestrationError("关系服务未初始化", 503)

    entities = orch._entities.public_views()
    relations = orch._relations.all_serialized()
    bundle = build_bundle(entities, relations)
    payload: Dict[str, Any] = {
        "version": "v1",
        "format": normalized,
        "stats": bundle["stats"],
        "markdown": render_markdown(bundle),
    }
    if normalized == "html":
        payload["html"] = render_html(bundle)
        payload["content"] = payload["html"]
    else:
        payload["content"] = payload["markdown"]
    return payload


def decompose_world_impl(orch: Any, *, keyword: Any, entity_type: Any,
                         use_llm: Any, depth: Any, limit: Any) -> Dict[str, Any]:
    from services.world_decompose import WorldDecomposeError
    from runtime.orchestrator import OrchestrationError

    if orch._decompose is None:
        raise OrchestrationError("词汇解构服务未初始化", 503)
    try:
        return orch._decompose.decompose(
            keyword=keyword, entity_type=entity_type,
            use_llm=use_llm, depth=depth, limit=limit,
        )
    except WorldDecomposeError as exc:
        raise OrchestrationError(str(exc), exc.status_code) from exc


def list_relations_impl(orch: Any, *, source: Any, relation_type: Any,
                        limit: int, offset: int) -> Dict[str, Any]:
    from runtime.orchestrator import OrchestrationError

    if orch._relations is None:
        raise OrchestrationError("关系服务未初始化", 503)
    try:
        return orch._relations.list_relations(
            source=source, relation_type=relation_type,
            limit=limit, offset=offset,
        )
    except ValueError as exc:
        raise OrchestrationError(str(exc), 400) from exc


def parse_text_import_impl(orch: Any, *, files: Any, use_llm: bool,
                           batch_note: str, dry_run: bool) -> Dict[str, Any]:
    from services.text_import import TextImportError
    from runtime.orchestrator import OrchestrationError

    if orch._text_import is None:
        raise OrchestrationError("文本导入服务未初始化", 503)
    try:
        return orch._text_import.parse_text(
            files=files, use_llm=use_llm,
            batch_note=batch_note, dry_run=dry_run,
        )
    except TextImportError as exc:
        raise OrchestrationError(str(exc), exc.status_code) from exc


def import_from_path_impl(orch: Any, paths: Any) -> Dict[str, Any]:
    from services.path_import import PathImportError, import_from_paths
    from runtime.orchestrator import OrchestrationError

    if orch._world_archive is None or not orch._data_dir:
        raise OrchestrationError("世界档案服务未初始化", 503)
    try:
        return import_from_paths(
            paths,
            data_dir=orch._data_dir,
            world_dir=orch._world_archive.world_dir,
            ledger_path=os.path.join(orch._data_dir, "migration_ledger.json"),
            entity_service=orch._entities,
        )
    except PathImportError as exc:
        raise OrchestrationError(str(exc), exc.status_code) from exc
