"""事件维护功能包 —— 哈希链完整性校验 / 污染扫描 / 安全重置。

全部函数都是纯函数或显式路径注入，不依赖全局 paths 常量，
测试可以在临时目录里隔离运行。
"""
from .integrity import IntegrityIssue, IntegrityResult, verify_hash_chain
from .pollution_scan import PollutionHit, PollutionReport, scan_pollution
from .genesis_reset import ResetReport, reset_event_chain

__all__ = [
    "IntegrityIssue",
    "IntegrityResult",
    "verify_hash_chain",
    "PollutionHit",
    "PollutionReport",
    "scan_pollution",
    "ResetReport",
    "reset_event_chain",
]
