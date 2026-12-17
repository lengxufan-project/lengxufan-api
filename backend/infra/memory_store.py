"""极简 JSON 记忆库 memory.json —— 单体式读写，无外部依赖。

顶层结构（三个数组 + 一个可选的 schema_version 标量）::

    {
      "schema_version": 1,
      "events":    [...],   # 事件流：客观事实，只追加、不可变
      "cognition": [...],   # 认知：NPC 对用户的主观判断
      "secrets":   [...]    # 隐藏设定：仅后端可见，绝不进入 NPC 提示词
    }

核心设计约束（对应需求第 3 条）:
    events 记录"发生了什么"，cognition 记录"NPC 怎么认为"，两者彻底解耦。
    - 写事件 add_event() 只追加 events，**绝不会触碰 cognition**。
    - 认知变更必须显式走 record_cognition() / update_confidence()，并携带新的
      confidence（0.0~1.0），代表 NPC 经过推理后的相信程度。
    - 因此"客观事实"只能作为证据(evidence_event_ids)挂到认知下，不能直接
      覆盖认知内容；是否更新、更新到什么置信度，由认知推理方决定。

单文件、进程内 threading.RLock 串行化、临时文件 + os.replace 原子落盘，
无数据库、无微服务，符合单体架构。
"""
import json
import os
import re
import sys
import threading
from datetime import datetime

# 将项目根目录加入 sys.path，从 paths.py 导入路径（与 infra/persistence.py 同套路）
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from paths import MEMORY_FILE

DEFAULT_SCHEMA = {"schema_version": 1, "events": [], "cognition": [], "secrets": []}
VALID_INITIATORS = ("AI", "User")


def _now_iso() -> str:
    """记录时间：本地时区的 ISO-8601 字符串。"""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _clamp_confidence(value) -> float:
    """把置信度收进 [0.0, 1.0]，越界或非法类型直接抛错。"""
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"confidence 必须是 0.0~1.0 之间的数字，收到: {value!r}")
    if not (0.0 <= value <= 1.0):
        raise ValueError(f"confidence 越界: {value}，需在 [0.0, 1.0] 内")
    return round(value, 4)


def default_story_time():
    """尽力从 WorldState 取故事时间（开学第 N 天 + 时段）；取不到返回 None。"""
    try:
        from world_state import world
        return f"开学第{world.get_simulated_time()}天 {world.get_time_of_day()}"
    except Exception:
        return None


class MemoryStore:
    """对单个 memory.json 的读 / 追加封装。默认路径取自 paths.MEMORY_FILE。

    若要按角色隔离，构造时传入 file_path 即可，例如::

        MemoryStore(os.path.join(SAVE_DIR, f"memory_{char_id}.json"))
    """

    def __init__(self, file_path: str = None):
        self.file_path = file_path or MEMORY_FILE
        self._lock = threading.RLock()
        self._data = None
        self.reload()

    # ------------------------------------------------------------------ 底层
    def reload(self):
        with self._lock:
            self._data = self._read_file()

    def _read_file(self) -> dict:
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)
        if not os.path.exists(self.file_path):
            data = json.loads(json.dumps(DEFAULT_SCHEMA))
            self._write_file(data)
            return data
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError):
            data = {}
        merged = dict(DEFAULT_SCHEMA)
        merged.update(data)
        # 归一化：补齐三个数组，容忍手工编辑导致的字段缺失
        merged.setdefault("events", [])
        merged.setdefault("cognition", [])
        merged.setdefault("secrets", [])
        return merged

    def _write_file(self, data: dict):
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)
        tmp = self.file_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.file_path)

    def _next_id(self, id_key: str, prefix: str, records: list) -> str:
        """基于现存 id 的最大数字后缀 +1，生成可读的递增 id。"""
        max_n = 0
        pat = re.compile(re.escape(prefix) + r"(\d+)")
        for r in records:
            m = pat.fullmatch(str(r.get(id_key, "")))
            if m:
                max_n = max(max_n, int(m.group(1)))
        return f"{prefix}{max_n + 1:06d}"

    # ------------------------------------------------------------- events
    def add_event(self, initiator: str, action: str, content: str,
                  event_time: str = None, event_id: str = None) -> dict:
        """追加一条客观事件。事件只追加，不改写已有记录，也绝不影响 cognition。"""
        if initiator not in VALID_INITIATORS:
            raise ValueError(f"initiator 必须是 {VALID_INITIATORS} 之一，收到: {initiator!r}")
        if event_time is None:
            event_time = default_story_time() or ""
        event = {
            "event_id": event_id or self._next_id("event_id", "evt_", self._data["events"]),
            "event_time": event_time,          # 故事时间
            "record_time": _now_iso(),         # 记录时间（现实时间）
            "initiator": initiator,            # AI / User
            "action": action,                  # 行为，如 tell / ask / leave
            "content": content,                # 对话内容
        }
        with self._lock:
            self._data["events"].append(event)
            self._write_file(self._data)
        return dict(event)

    def get_events(self, initiator: str = None, action: str = None, limit: int = None) -> list:
        with self._lock:
            items = [dict(e) for e in self._data["events"]
                     if (initiator is None or e.get("initiator") == initiator)
                     and (action is None or e.get("action") == action)]
        return items[-limit:] if limit else items

    # ---------------------------------------------------------- cognition
    def record_cognition(self, topic: str, belief: str, confidence,
                         evidence_event_id: str = None, cognition_id: str = None) -> dict:
        """记录 / 更新 NPC 对用户的某条主观认知。

        同 topic 或同 cognition_id 会合并更新：更新的是"判断内容"与"置信度"，
        旧证据事件保留并追加新证据，而不是被事实抹掉。
        """
        confidence = _clamp_confidence(confidence)
        now = _now_iso()
        with self._lock:
            existing = self._find_cognition(topic, cognition_id)
            if existing:
                existing["belief"] = belief
                existing["confidence"] = confidence
                existing["updated_time"] = now
                if evidence_event_id and evidence_event_id not in existing["evidence_event_ids"]:
                    existing["evidence_event_ids"].append(evidence_event_id)
                record = existing
            else:
                record = {
                    "cognition_id": cognition_id or self._next_id("cognition_id", "cog_", self._data["cognition"]),
                    "topic": topic,
                    "belief": belief,
                    "confidence": confidence,
                    "evidence_event_ids": [evidence_event_id] if evidence_event_id else [],
                    "updated_time": now,
                }
                self._data["cognition"].append(record)
            self._write_file(self._data)
        return dict(record)

    def update_confidence(self, topic: str = None, cognition_id: str = None,
                          confidence=None, delta=None, evidence_event_id: str = None) -> dict:
        """只调整置信度、不改 belief 文本。confidence 直接设定，delta 在现基础上增减（二选一）。"""
        with self._lock:
            rec = self._find_cognition(topic, cognition_id)
            if rec is None:
                raise KeyError(f"找不到认知: topic={topic!r} cognition_id={cognition_id!r}")
            if (confidence is not None) == (delta is not None):
                raise ValueError("confidence 与 delta 必须且只能提供一个")
            if confidence is not None:
                rec["confidence"] = _clamp_confidence(confidence)
            else:
                rec["confidence"] = _clamp_confidence(rec["confidence"] + float(delta))
            rec["updated_time"] = _now_iso()
            if evidence_event_id and evidence_event_id not in rec["evidence_event_ids"]:
                rec["evidence_event_ids"].append(evidence_event_id)
            self._write_file(self._data)
        return dict(rec)

    def _find_cognition(self, topic: str, cognition_id: str):
        for c in self._data["cognition"]:
            if cognition_id and c.get("cognition_id") == cognition_id:
                return c
            if topic and c.get("topic") == topic:
                return c
        return None

    def get_cognitions(self, topic: str = None) -> list:
        with self._lock:
            if topic is None:
                return [dict(c) for c in self._data["cognition"]]
            return [dict(c) for c in self._data["cognition"] if c.get("topic") == topic]

    # ----------------------------------------------------------- secrets
    def add_secret(self, key: str, value, note: str = None) -> dict:
        """写入 / 覆盖一条隐藏设定（仅后端可见，勿喂给 NPC）。同 key 覆盖。"""
        now = _now_iso()
        with self._lock:
            rec = next((s for s in self._data["secrets"] if s.get("key") == key), None)
            if rec:
                rec["value"] = value
                if note is not None:
                    rec["note"] = note
                rec["updated_time"] = now
            else:
                rec = {
                    "secret_id": self._next_id("secret_id", "sec_", self._data["secrets"]),
                    "key": key,
                    "value": value,
                    "note": note,
                    "created_time": now,
                }
                self._data["secrets"].append(rec)
            self._write_file(self._data)
        return dict(rec)

    def get_secrets(self) -> list:
        with self._lock:
            return [dict(s) for s in self._data["secrets"]]

    def get_secret(self, key: str):
        with self._lock:
            for s in self._data["secrets"]:
                if s.get("key") == key:
                    return s.get("value")
        return None

    # -------------------------------------------------------------- 汇总
    def to_dict(self) -> dict:
        with self._lock:
            return json.loads(json.dumps(self._data))


# 进程级默认单例，方便直接 from infra.memory_store import memory_store
memory_store = MemoryStore()


if __name__ == "__main__":
    # 极简自检：追加事件 -> 记录认知 -> 调整置信度 -> 打印
    store = MemoryStore()
    ev = store.add_event("User", "tell", "我叫林晓", event_time="开学第3天 上午")
    store.record_cognition("user_name", "用户自称叫林晓", 0.6, evidence_event_id=ev["event_id"])
    store.update_confidence(topic="user_name", delta=0.2)
    store.add_secret("user_true_name", "林晓", note="对 NPC 隐藏")
    print(json.dumps(store.to_dict(), ensure_ascii=False, indent=2))
