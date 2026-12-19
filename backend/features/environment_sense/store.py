"""environment_sense 运行时存储 —— 当前环境快照（单对象 JSON）。

存储位置：{data_dir}/environment_sense.json（UTF-8，ensure_ascii=False）。
只存"当前"环境，更新时整体覆盖（不是追加日志）；与 events.jsonl 完全独立。
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
from typing import Any, Dict, Optional

import paths


class EnvironmentStore:
    def __init__(self, data_dir: Optional[str] = None):
        if data_dir:
            self._dir = os.path.abspath(data_dir)
        else:
            self._dir = paths.V2_DATA_DIR
        os.makedirs(self._dir, exist_ok=True)
        self._path = os.path.join(self._dir, "environment_sense.json")
        self._lock = threading.RLock()

    @property
    def path(self) -> str:
        return self._path

    def read(self) -> Dict[str, Any]:
        if not os.path.isfile(self._path):
            return {}
        with self._lock:
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
            except (OSError, json.JSONDecodeError):
                return {}
        return data if isinstance(data, dict) else {}

    def write(self, env: Dict[str, Any]) -> None:
        """整体覆盖当前环境快照（UTF-8 / ensure_ascii=False；先写临时文件再替换，避免半写损坏）。"""
        if not isinstance(env, dict):
            return
        with self._lock:
            payload = dict(env)
            fd, tmp_path = tempfile.mkstemp(dir=self._dir, prefix=".env_", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(json.dumps(payload, ensure_ascii=False, indent=2))
                os.replace(tmp_path, self._path)
            except OSError:
                try:
                    if os.path.exists(tmp_path):
                        os.remove(tmp_path)
                except OSError:
                    pass
