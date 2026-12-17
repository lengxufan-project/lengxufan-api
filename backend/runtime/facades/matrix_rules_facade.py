"""理念矩阵 + 规则推演门面。"""
from __future__ import annotations

from typing import Any, Dict


def compose_matrix_impl(orch: Any, *, dimensions: Any) -> Dict[str, Any]:
    from matrix import MatrixError
    from runtime.orchestrator import OrchestrationError

    if orch._matrix is None:
        raise OrchestrationError("矩阵服务未初始化", 503)
    try:
        return orch._matrix.compose(dimensions=dimensions)
    except MatrixError as exc:
        raise OrchestrationError(str(exc), exc.status_code) from exc


def generate_from_matrix_impl(orch: Any, *, slices: Any, entity_type: str,
                               seed: Any, use_llm: bool, dry_run: bool,
                               tension_key: Any) -> Dict[str, Any]:
    from matrix import MatrixError
    from runtime.orchestrator import OrchestrationError

    if orch._matrix is None:
        raise OrchestrationError("矩阵服务未初始化", 503)
    try:
        return orch._matrix.generate(
            slices=slices, entity_type=entity_type,
            seed=seed, use_llm=use_llm, dry_run=dry_run,
            tension_key=tension_key,
        )
    except MatrixError as exc:
        raise OrchestrationError(str(exc), exc.status_code) from exc


def evaluate_rules_impl(orch: Any, *, char_id: Any) -> Dict[str, Any]:
    from engine import RulesEngineError
    from runtime.orchestrator import OrchestrationError

    if orch._rules_engine is None:
        raise OrchestrationError("规则引擎未初始化", 503)
    try:
        return orch._rules_engine.evaluate(char_id=char_id)
    except RulesEngineError as exc:
        raise OrchestrationError(str(exc), exc.status_code) from exc


def list_rule_events_impl(orch: Any, *, rule_id: Any, limit: int,
                           offset: int) -> Dict[str, Any]:
    from engine import RulesEngineError
    from runtime.orchestrator import OrchestrationError

    if orch._rules_engine is None:
        raise OrchestrationError("规则引擎未初始化", 503)
    try:
        return orch._rules_engine.list_events(
            rule_id=rule_id, limit=limit, offset=offset,
        )
    except RulesEngineError as exc:
        raise OrchestrationError(str(exc), exc.status_code) from exc
