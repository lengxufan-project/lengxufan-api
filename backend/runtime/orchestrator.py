"""VirtualBeingOrchestrator 核心类 —— 编排层门面。

门面方法已委托给 runtime/facades/ 各模块；核心初始化、handle_chat 委托、内部辅助留在本类。
"""
from __future__ import annotations

import os
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from cognition import CognitionService
from entities import (
    EntityNotFound,
    IdentityCore,
)
from events import EventService
from events.models import utcnow_iso
from memory import MemoryService
from services.secret_guard import (
    extract_reported_real_names,
    redact_secrets,
)

from .facades.entity_facade import (
    MAX_ENTITY_LIST_LIMIT,
    _entity_facets,
    _entity_search_text,
    list_entities_impl,
    seed_defaults_impl,
)
from .facades.import_export_facade import (
    decompose_world_impl,
    import_from_path_impl,
    list_relations_impl,
    parse_text_import_impl,
    world_bundle_impl,
)
from .facades.matrix_rules_facade import (
    compose_matrix_impl,
    evaluate_rules_impl,
    generate_from_matrix_impl,
    list_rule_events_impl,
)
from .facades.world_facade import (
    create_entity_impl,
    entity_markdown_impl,
    read_world_file_impl,
    rescan_world_impl,
    set_world_dir_impl,
    update_entity_body_impl,
    update_entity_impl,
    world_changes_impl,
    world_config_impl,
    world_delete_impl,
    world_entity_impl,
    world_mkdir_impl,
    world_move_impl,
    world_open_folder_impl,
    world_rename_impl,
    world_sync_impl,
    world_tree_impl,
)
from .hostility import _clamp_hostility, hostility_delta, hostility_view
from .reply_fallback import (
    ReplyEngine,
    _normalize_identity_tags,
    default_reply_engine,
)


MAX_OUTLINE_EVENTS = 100
ENTITY_LIST_TYPES = frozenset({"character", "faction", "all"})


class OrchestrationError(Exception):
    def __init__(self, message: str, status_code: int = 400, payload: Optional[Mapping[str, Any]] = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = dict(payload or {})


class VirtualBeingOrchestrator:
    """唯一编排层。实例由 runtime.factory.build_orchestrator 构造。"""

    def __init__(
        self,
        *,
        entities: Any,
        cognition: CognitionService,
        events: EventService,
        memory: MemoryService,
        reply_engine: Optional[ReplyEngine] = None,
        rules_engine: Optional[Any] = None,
        world_archive: Optional[Any] = None,
        relations: Optional[Any] = None,
        text_import: Optional[Any] = None,
        matrix: Optional[Any] = None,
        decompose: Optional[Any] = None,
        data_dir: Optional[str] = None,
    ):
        self._entities = entities
        self._data_dir = os.path.abspath(data_dir) if data_dir else ""
        self._cognition = cognition
        self._events = events
        self._memory = memory
        self._reply_engine = reply_engine or default_reply_engine
        self._rules_engine = rules_engine
        self._world_archive = world_archive
        self._relations = relations
        self._text_import = text_import
        self._matrix = matrix
        self._decompose = decompose
        from features.memory_cognition.consistency_gate import ConsistencyGate
        self._consistency_gate: Optional[ConsistencyGate] = None

    # ============================================================
    # 对外 API（handle_chat 委托给 chat_pipeline）
    # ============================================================

    def seed_defaults(self) -> int:
        return seed_defaults_impl(self)

    def handle_chat(self, **kwargs: Any) -> Dict[str, Any]:
        from .chat_pipeline import run_chat_pipeline
        return run_chat_pipeline(self, **kwargs)

    def handle_char_chat(
        self,
        *,
        speaker_char_id: str,
        target_char_id: str,
        message: str,
        session_id: Optional[str] = None,
        thread_id: Optional[str] = None,
        location: Optional[str] = None,
        reply_engine: Optional[Any] = None,
        channel: str = "public",
    ) -> Dict[str, Any]:
        """10C-2：角色 A 对角色 B 说话（char-char 对话入口）。

        与 handle_chat 共享底层 run_chat_pipeline，但语义是 char→char，不是 user→char：
        - 不注入 user 相关逻辑（user_lore / preferences / plans / pending_concern 全部 no-op）；
        - 关系 pair 用 char-char pair；行为意图按 char-char 关系阶段/职业边界判定；
        - 事件 initiator_kind 复用 ai（不新增枚举），payload 标注 speaker_role=char /
          dialog_type=char_char；不动 events.jsonl 字段/哈希链格式。
        - channel（Phase 12C）：public（默认，co_presence 公开传播）或 private（私聊，跳过 co_presence）。
        缺 speaker_char_id / target_char_id / message 任一则 400。
        """
        from .chat_pipeline import run_chat_pipeline

        if not str(speaker_char_id or "").strip():
            raise OrchestrationError("speaker_char_id 不能为空", 400)
        if not str(target_char_id or "").strip():
            raise OrchestrationError("target_char_id 不能为空", 400)
        if not str(message or "").strip():
            raise OrchestrationError("message 不能为空", 400)
        return run_chat_pipeline(
            self,
            dialog_type="char_char",
            speaker_char_id=str(speaker_char_id).strip(),
            char_id=str(target_char_id).strip(),
            message=str(message).strip(),
            session_id=session_id,
            thread_id=thread_id,
            location=location,
            reply_engine=reply_engine,
            channel=str(channel or "public").strip().lower() or "public",
        )

    def verify_integrity(self) -> bool:
        return self._events.verify_integrity()

    # ---- 身份初始化（幂等） ----

    def init_identity(
        self,
        *,
        user_id: str,
        char_id: str = "lengxufan",
        name: str,
        identity: str = "",
        persona: str = "",
        tags: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        display_name = str(name or "").strip()
        if not display_name:
            raise OrchestrationError("name 不能为空", 400)
        if len(display_name) > 40:
            raise OrchestrationError("name 过长（最多 40 字）", 400)

        normalized_char_id = str(char_id or "lengxufan").strip() or "lengxufan"
        if normalized_char_id.startswith("character:"):
            normalized_char_id = normalized_char_id.split(":", 1)[1]

        char_entity_id = self._resolve_char_entity_id(normalized_char_id)
        if not self._entities.has_entity(char_entity_id):
            raise self._unknown_character_error(normalized_char_id)
        character_view = self._entities.public_view(char_entity_id)

        normalized_user_id = str(user_id or "").strip()
        if not normalized_user_id:
            raise OrchestrationError("user_id 不能为空", 400)
        if normalized_user_id.startswith("user:"):
            normalized_user_id = normalized_user_id.split(":", 1)[1]
        had_user = self._entities.has_entity(f"user:{normalized_user_id}")
        user_entity_id = self._ensure_user_entity(normalized_user_id)

        identity_text = str(identity or "").strip()[:80]
        persona_text = str(persona or "").strip()[:80]
        tag_values = _normalize_identity_tags(tags)

        public_attrs: Dict[str, Any] = {}
        if identity_text:
            public_attrs["declared_identity"] = identity_text
        if persona_text:
            public_attrs["public_persona"] = persona_text
        if tag_values:
            public_attrs["identity_tags"] = tag_values

        metadata_view = self._entities.metadata_view(user_entity_id)
        if str(metadata_view.get("source") or "") in {"auto_placeholder", "identity_init"}:
            user_view = self._entities.apply_user_identity(
                user_entity_id,
                name=display_name,
                public_attributes=public_attrs,
                metadata={
                    "source": "identity_init",
                    "identity_initialized_at": utcnow_iso(),
                },
            )
        else:
            user_view = (
                self._entities.update_profile(user_entity_id, public_attributes=public_attrs)
                if public_attrs
                else self._entities.public_view(user_entity_id)
            )

        return {
            "version": "v2",
            "char_id": normalized_char_id,
            "user_id": normalized_user_id,
            "user_entity_id": user_entity_id,
            "character": character_view,
            "user": user_view,
            "created": not had_user,
        }

    # ---- 状态只读 ----

    def state_view(
        self,
        *,
        char_id: str = "lengxufan",
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        thread_id: Optional[str] = None,
        event_limit: int = 5,
    ) -> Dict[str, Any]:
        char_entity_id = self._resolve_char_entity_id(char_id)
        try:
            character_view = hostility_view(self._entities.public_view(char_entity_id))
        except EntityNotFound as exc:
            raise self._unknown_character_error(char_id) from exc

        user_entity_id: Optional[str] = None
        user_view: Optional[Dict[str, Any]] = None
        if user_id:
            user_entity_id = self._resolve_user_entity_id(user_id)
            if not self._entities.has_entity(user_entity_id):
                raise OrchestrationError(f"用户实体不存在: {user_id}", 404)
            user_view = self._entities.public_view(user_entity_id)

        cognition_snapshot = self._cognition.snapshot(user_entity_id)
        recent_events = self._events.list_events(thread_id=thread_id, limit=event_limit)
        recent_events.reverse()
        scene_state = self._events.scene_snapshot()
        return {
            "version": "v2",
            "char_id": char_id,
            "user_id": user_id,
            "session_id": session_id,
            "character": character_view,
            "user": user_view,
            "cognition_snapshot": cognition_snapshot,
            "recent_events": recent_events,
            "scene_state": scene_state,
        }

    # ---- 剧情大纲导出 ----

    def novel_outline(
        self,
        *,
        char_id: str = "lengxufan",
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        thread_id: str = "main",
        limit: int = 20,
    ) -> Dict[str, Any]:
        from services.outline_exporter import render_novel_outline

        if limit < 1 or limit > MAX_OUTLINE_EVENTS:
            raise OrchestrationError(f"limit 必须在 1-{MAX_OUTLINE_EVENTS} 之间", 400)
        fetch_limit = min(MAX_OUTLINE_EVENTS, limit * 4)
        snapshot = self.state_view(
            char_id=char_id,
            user_id=user_id,
            session_id=session_id,
            thread_id=thread_id,
            event_limit=fetch_limit,
        )
        markdown = render_novel_outline(snapshot, thread_id=thread_id, display_limit=limit)
        scene = snapshot["scene_state"]
        dialogue_events = [
            e for e in snapshot.get("recent_events", [])
            if isinstance(e, Mapping) and str(e.get("initiator_kind") or "").lower() in ("user", "ai")
        ]
        if len(dialogue_events) > limit:
            dialogue_events = dialogue_events[-limit:]
        meta = {
            "version": "v2",
            "char_id": char_id,
            "user_id": user_id,
            "session_id": session_id,
            "thread_id": thread_id,
            "limit": limit,
            "tick": int(scene.get("tick") or 0),
            "narrative_time": str(scene.get("narrative_time") or ""),
            "event_count": len(dialogue_events),
            "generated_at": utcnow_iso(),
            "char_count": len(markdown),
        }
        return {"markdown": markdown, "meta": meta}

    # ---- 整库导出 ----

    def world_bundle(self, *, fmt: str = "markdown") -> Dict[str, Any]:
        return world_bundle_impl(self, fmt=fmt)

    # ---- v2 实体列表 ----

    def list_entities(
        self,
        *,
        entity_type: str = "all",
        q: str = "",
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        return list_entities_impl(
            self, entity_type=entity_type, q=q,
            limit=limit, offset=offset, entity_list_types=ENTITY_LIST_TYPES,
        )

    # ---- 规则推演 ----

    def evaluate_rules(self, *, char_id: Optional[str] = None) -> Dict[str, Any]:
        return evaluate_rules_impl(self, char_id=char_id)

    def list_rule_events(
        self,
        *,
        rule_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        return list_rule_events_impl(self, rule_id=rule_id, limit=limit, offset=offset)

    # ---- Markdown 双模（委托给 facades） ----

    def create_entity(
        self,
        *,
        name: str,
        entity_type: str,
        public_attributes: Optional[Mapping[str, Any]] = None,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        return create_entity_impl(
            self, name=name, entity_type=entity_type,
            public_attributes=public_attributes, overwrite=overwrite,
        )

    def entity_markdown(self, entity_id: str) -> str:
        return entity_markdown_impl(self, entity_id)

    def update_entity(
        self,
        entity_id: str,
        *,
        public_attributes: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        return update_entity_impl(self, entity_id, public_attributes=public_attributes)

    # ---- 世界目录 ----

    def world_config(self) -> Dict[str, Any]:
        return world_config_impl(self)

    def set_world_dir(self, world_dir: str) -> Dict[str, Any]:
        return set_world_dir_impl(self, world_dir)

    def rescan_world(self, *, full: bool = False) -> Dict[str, Any]:
        return rescan_world_impl(self, full=full)

    def world_tree(self) -> Dict[str, Any]:
        return world_tree_impl(self)

    def read_world_file(self, path: str) -> Dict[str, Any]:
        return read_world_file_impl(self, path)

    def world_sync(self) -> Dict[str, Any]:
        return world_sync_impl(self)

    def world_mkdir(self, *, path: Any) -> Dict[str, Any]:
        return world_mkdir_impl(self, path=path)

    def world_move(self, *, source: Any, target_dir: Any) -> Dict[str, Any]:
        return world_move_impl(self, source=source, target_dir=target_dir)

    def world_delete(self, *, path: Any, recursive: bool = False) -> Dict[str, Any]:
        return world_delete_impl(self, path=path, recursive=recursive)

    def world_entity(self, entity_id: str) -> Dict[str, Any]:
        return world_entity_impl(self, entity_id)

    def update_entity_body(
        self,
        entity_id: str,
        *,
        content: Any,
        expected_hash: Any = None,
        mode: Any = "replace",
        base_mtime: Any = None,
    ) -> Dict[str, Any]:
        return update_entity_body_impl(
            self, entity_id, content=content, expected_hash=expected_hash,
            mode=mode, base_mtime=base_mtime,
        )

    def world_rename(self, *, path: Any, new_name: Any) -> Dict[str, Any]:
        return world_rename_impl(self, path=path, new_name=new_name)

    def world_changes(self, since: Any) -> Dict[str, Any]:
        return world_changes_impl(self, since=since)

    def world_open_folder(self, *, path: Any = None) -> Dict[str, Any]:
        return world_open_folder_impl(self, path=path)

    # ---- 词汇解构 ----

    def decompose_world(
        self,
        *,
        keyword: Any,
        entity_type: Any = "all",
        use_llm: Any = True,
        depth: Any = 2,
        limit: Any = 6,
    ) -> Dict[str, Any]:
        return decompose_world_impl(
            self, keyword=keyword, entity_type=entity_type,
            use_llm=use_llm, depth=depth, limit=limit,
        )

    # ---- 关系 & 导入 ----

    def list_relations(
        self,
        *,
        source: Optional[str] = None,
        relation_type: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Dict[str, Any]:
        return list_relations_impl(
            self, source=source, relation_type=relation_type,
            limit=limit, offset=offset,
        )

    def parse_text_import(
        self,
        *,
        files: Any,
        use_llm: bool = True,
        batch_note: str = "",
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        return parse_text_import_impl(
            self, files=files, use_llm=use_llm,
            batch_note=batch_note, dry_run=dry_run,
        )

    def import_from_path(self, paths: Any) -> Dict[str, Any]:
        return import_from_path_impl(self, paths)

    # ---- 理念矩阵 ----

    def compose_matrix(self, *, dimensions: Any) -> Dict[str, Any]:
        return compose_matrix_impl(self, dimensions=dimensions)

    def generate_from_matrix(
        self,
        *,
        slices: Any,
        entity_type: str,
        seed: Optional[int] = None,
        use_llm: bool = True,
        dry_run: bool = False,
        tension_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        return generate_from_matrix_impl(
            self, slices=slices, entity_type=entity_type,
            seed=seed, use_llm=use_llm, dry_run=dry_run,
            tension_key=tension_key,
        )

    # ============================================================
    # 内部辅助
    # ============================================================

    def _resolve_char_entity_id(self, char_id: str) -> str:
        raw = str(char_id or "").strip()
        if not raw:
            raise OrchestrationError("char_id 不能为空", 400)
        return raw if raw.startswith("character:") else f"character:{raw}"

    def _apply_hostility(
        self,
        *,
        entity_id: str,
        view: Mapping[str, Any],
        message: str,
        scene: Mapping[str, Any],
    ) -> Dict[str, Any]:
        delta, signals = hostility_delta(message, scene)
        before = _clamp_hostility((view.get("public_attributes") or {}).get("hostility"))
        from .hostility import HOSTILITY_MAX, HOSTILITY_MIN
        after = max(
            HOSTILITY_MIN,
            min(HOSTILITY_MAX, before + delta),
        )
        try:
            updated = self._entities.update_profile(
                entity_id, public_attributes={"hostility": after}
            )
        except Exception:
            updated = dict(view)
            updated.setdefault("public_attributes", {})["hostility"] = after
        return {
            "view": hostility_view(updated),
            "before": before,
            "after": after,
            "delta": delta,
            "signals": signals,
        }

    def _character_aliases(self) -> List[str]:
        aliases = []
        for view in self._entities.public_views():
            if str(view.get("entity_type") or "") != "character":
                continue
            entity_id = str(view.get("entity_id") or "")
            aliases.append(entity_id.split(":", 1)[1] if ":" in entity_id else entity_id)
        return sorted({alias for alias in aliases if alias})

    def _unknown_character_error(self, char_id: str) -> OrchestrationError:
        normalized = str(char_id or "").strip()
        if normalized.startswith("character:"):
            normalized = normalized.split(":", 1)[1]
        return OrchestrationError(
            f"未知角色实体: {normalized}",
            404,
            payload={
                "code": "unknown_char_id",
                "char_id": normalized,
                "available_char_ids": self._character_aliases(),
                "hint": "请先调用 POST /api/v2/identity 获取可用的 char_id",
            },
        )

    @staticmethod
    def _resolve_user_entity_id(user_id: str) -> str:
        raw = str(user_id or "").strip()
        if not raw:
            raise OrchestrationError("user_id 不能为空", 400)
        return raw if raw.startswith("user:") else f"user:{raw}"

    def _ensure_user_entity(self, user_id: str) -> str:
        raw = str(user_id or "anonymous").strip() or "anonymous"
        entity_id = raw if raw.startswith("user:") else f"user:{raw}"
        if self._entities.has_entity(entity_id):
            return entity_id
        try:
            self._entities.create_entity(
                entity_id=entity_id,
                entity_type="user",
                name="访客",
                gender="未知",
                identity_core=IdentityCore(
                    real_name="未登记",
                    real_identity="未登记（系统占位身份，已封印，子系统不可改写）",
                    verified=False,
                    source="system_placeholder",
                ),
                secrets={},
                public_attributes={"note": "尚未建立权威身份档案"},
                metadata={"source": "auto_placeholder"},
            )
        except Exception:
            if not self._entities.has_entity(entity_id):
                raise
        return entity_id

    @staticmethod
    def _observable_facts(public_view: Mapping[str, Any]) -> Dict[str, Any]:
        return {
            "entity_id": public_view["entity_id"],
            "entity_type": public_view["entity_type"],
            "name": public_view["name"],
            "gender": public_view["gender"],
            "public_attributes": dict(public_view.get("public_attributes") or {}),
        }

    def _redaction_secrets(self, *entity_ids: str) -> Dict[str, str]:
        merged: Dict[str, str] = {}
        for entity_id in entity_ids:
            for field_name, value in self._entities.secret_values(entity_id).items():
                text = str(value or "")
                # Phase 11A：secrets 可见度分层（核心 secret_guard 逻辑不动，只在此过滤入参）。
                # team_known: —— 团队公开事实，不进脱敏拦截；
                # personal: / hidden: —— 去掉前缀后仍拦截；
                # 无前缀的历史值保持原行为（拦截）。
                if text.startswith("team_known:"):
                    continue
                if text.startswith(("personal:", "hidden:")):
                    text = text.split(":", 1)[1]
                if text:
                    merged[f"{entity_id}:{field_name}"] = text
        return merged

    @staticmethod
    def _has_identity_claim(snapshot: Mapping[str, Any]) -> bool:
        return any(
            item.get("predicate") == "identity_claim"
            for item in snapshot.get("active_beliefs", [])
        )


# backward-compat re-export at module level
MAX_OUTLINE_EVENTS = 100
ENTITY_LIST_TYPES = frozenset({"character", "faction", "all"})
