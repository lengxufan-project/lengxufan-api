"""实体与身份模块异常。"""


class EntityError(Exception):
    """实体模块的基类异常。"""


class EntityNotFound(EntityError):
    def __init__(self, entity_id):
        self.entity_id = entity_id
        super().__init__(f"实体不存在: {entity_id}")


class EntityAlreadyExists(EntityError):
    def __init__(self, entity_id):
        self.entity_id = entity_id
        super().__init__(f"实体已存在: {entity_id}")


class ProtectedFieldViolation(EntityError):
    """尝试修改身份核心、秘密或其它只读字段时抛出。"""

    def __init__(self, entity_id, fields):
        self.entity_id = entity_id
        self.fields = sorted(fields)
        super().__init__(
            "实体 {0} 的受保护字段不可被子系统修改: {1}".format(
                entity_id, ", ".join(self.fields)
            )
        )


class EntityStoreCorruption(EntityError):
    """实体持久化文件损坏时抛出。"""
