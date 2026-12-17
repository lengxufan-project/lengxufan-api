"""认知模块异常。"""


class CognitionError(Exception):
    """认知模块基类异常。"""


class CognitionIsolationViolation(CognitionError):
    """观测数据中包含实体秘密/身份核心字段时抛出。

    认知模块必须只接收“公开可观察事实”，不能直接读取实体内部数据。
    """

    def __init__(self, keys):
        self.keys = sorted(keys)
        super().__init__(f"认知隔离被破坏，收到禁止字段: {', '.join(self.keys)}")


class CognitionAnchorError(CognitionError):
    """证据缺少来源锚点时抛出。"""
