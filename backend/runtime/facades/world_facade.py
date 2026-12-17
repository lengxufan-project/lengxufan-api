"""世界档案门面 —— Markdown 双模 + 世界目录操作。"""
from __future__ import annotations

from typing import Any, Dict


def _require_world_archive(orch: Any) -> Any:
    if orch._world_archive is None:
        raise RuntimeError("世界档案服务未初始化")
    return orch._world_archive


def _wrap_world_archive_error(exc: Exception) -> None:
    from services.entity_markdown import WorldArchiveError
    from runtime.orchestrator import OrchestrationError
    if isinstance(exc, WorldArchiveError):
        raise OrchestrationError(str(exc), exc.status_code, payload=getattr(exc, "payload", None)) from exc
    raise


def create_entity_impl(orch: Any, *, name: str, entity_type: str,
                       public_attributes: Any, overwrite: bool) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).create(
            name=name, entity_type=entity_type,
            public_attributes=public_attributes, overwrite=overwrite,
        )
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def entity_markdown_impl(orch: Any, entity_id: str) -> str:
    try:
        return _require_world_archive(orch).markdown(entity_id)
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def update_entity_impl(orch: Any, entity_id: str, *, public_attributes: Any) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).update(entity_id, public_attributes=public_attributes)
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def world_config_impl(orch: Any) -> Dict[str, Any]:
    return _require_world_archive(orch).config()


def set_world_dir_impl(orch: Any, world_dir: str) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).set_world_dir(world_dir)
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def rescan_world_impl(orch: Any, *, full: bool) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).rescan(full=full)
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def world_tree_impl(orch: Any) -> Dict[str, Any]:
    return _require_world_archive(orch).tree()


def read_world_file_impl(orch: Any, path: str) -> Dict[str, Any]:
    from services.path_import import WorldFileError, read_world_file
    try:
        return read_world_file(path, world_dir=_require_world_archive(orch).world_dir)
    except WorldFileError as exc:
        from runtime.orchestrator import OrchestrationError
        raise OrchestrationError(str(exc), exc.status_code) from exc


def world_sync_impl(orch: Any) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).sync()
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def world_mkdir_impl(orch: Any, *, path: Any) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).mkdir(path)
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def world_move_impl(orch: Any, *, source: Any, target_dir: Any) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).move(source, target_dir)
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def world_delete_impl(orch: Any, *, path: Any, recursive: bool) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).delete(path, recursive=recursive)
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def world_entity_impl(orch: Any, entity_id: str) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).entity_detail(entity_id)
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def update_entity_body_impl(orch: Any, entity_id: str, *, content: Any,
                            expected_hash: Any, mode: Any, base_mtime: Any) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).update_body(
            entity_id, content=content, expected_hash=expected_hash,
            mode=mode, base_mtime=base_mtime,
        )
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def world_rename_impl(orch: Any, *, path: Any, new_name: Any) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).rename(path, new_name)
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def world_changes_impl(orch: Any, since: Any) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).changes(since)
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise


def world_open_folder_impl(orch: Any, *, path: Any) -> Dict[str, Any]:
    try:
        return _require_world_archive(orch).open_folder(path)
    except Exception as exc:
        _wrap_world_archive_error(exc)
        raise
