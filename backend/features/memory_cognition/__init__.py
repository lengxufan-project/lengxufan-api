"""情感调制遗忘 + 回复前一致性校验 —— Memory Cognition 功能包。

只暴露 arousal_policy 和 consistency_gate 两个可调用入口；
配置统一从 backend/config/memory_cognition.json 读取，代码无硬编码阈值。
"""
from .arousal_policy import compute_effective_importance
from .config_loader import load_config
from .consistency_gate import ConsistencyGate, GateResult
from .write_policy import compute_memory_signal

__all__ = [
    "compute_effective_importance",
    "load_config",
    "ConsistencyGate",
    "GateResult",
    "compute_memory_signal",
]
