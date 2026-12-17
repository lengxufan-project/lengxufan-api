"""WorldArchive 相关异常。"""
from __future__ import annotations

from typing import Any, Mapping, Optional


class WorldArchiveError(Exception):
    def __init__(self, message: str, status_code: int = 400, payload: Optional[Mapping[str, Any]] = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = dict(payload or {})
