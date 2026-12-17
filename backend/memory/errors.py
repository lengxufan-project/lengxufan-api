"""记忆流水模块异常。"""


class MemoryError(Exception):
    """记忆模块基类异常。"""


class MissingSourceAnchor(MemoryError):
    """记忆缺少来源锚点时抛出。"""


class MemoryIntegrityError(MemoryError):
    """记忆持久化文件损坏时抛出。"""
