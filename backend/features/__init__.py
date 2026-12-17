"""features 顶层包 —— 只做子功能包的重导出。

hostility loader 已独立到 features.hostility 包；这里保留重导出以兼容
旧代码 `from features import get_constants` 的引用。
"""
from .hostility.loader import get_constants, load_hostility, reset_cache

__all__ = ["get_constants", "load_hostility", "reset_cache"]
