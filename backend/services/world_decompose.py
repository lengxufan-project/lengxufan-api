"""宏观词汇解构：把关键词拆成可直接用于建世界的结构化骨架。

边界：
- 纯推导，不写实体、不写 Markdown、不写事件链、不推进场景钟；
- LLM 不可用/超时/返回非法 JSON 时，一律回落到内置规则池，绝不抛 500；
- 返回值始终带 model（rule|llm）与降级原因，方便前端提示。
"""
from __future__ import annotations

import json
import queue
import re
import threading
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from services.text_import import default_llm_client

MAX_KEYWORD_CHARS = 40
MAX_DEPTH = 3
MAX_LIMIT = 12
LLM_TIMEOUT_SECONDS = 20.0

LLM_SYSTEM_PROMPT = (
    "你是世界观构建助手。针对用户给出的关键词，输出严格 JSON，"
    "不要输出解释、Markdown 或代码块。schema: "
    "{\"definition\":\"\","
    "\"categories\":[{\"name\":\"\",\"examples\":[\"\"]}],"
    "\"severity_levels\":[{\"level\":\"\",\"description\":\"\"}],"
    "\"organization_logic\":[{\"name\":\"\",\"summary\":\"\"}],"
    "\"suggested_entities\":[{\"name\":\"\","
    "\"type\":\"character|faction\",\"parent_hint\":\"characters/... 或 factions/...\","
    "\"summary\":\"\"}]}"
)

# 内置规则池：只覆盖高频宏观词，其余走通用推导骨架。
RULE_POOLS: Dict[str, Dict[str, Any]] = {
    "犯罪": {
        "definition": (
            "犯罪是违反特定共同体禁止性规范、并因此可被追究责任的行为；"
            "它同时是法律概念、社会关系与利益分配方式。"
        ),
        "categories": [
            {"name": "侵害人身", "examples": ["暴力伤害", "胁迫", "非法拘禁"]},
            {"name": "侵害财产", "examples": ["盗窃", "诈骗", "侵占", "毁损"]},
            {"name": "危害公共秩序", "examples": ["滋事", "聚众", "妨害公务"]},
            {"name": "制度型犯罪", "examples": ["行贿受贿", "渎职", "洗钱"]},
            {"name": "技术型犯罪", "examples": ["网络入侵", "数据窃取", "身份伪造"]},
        ],
        "severity_levels": [
            {"level": "轻微", "description": "以告诫、罚款或社区约束收尾，不触及核心秩序。"},
            {"level": "一般", "description": "短期限制自由，仍可通过赔偿或担保修复。"},
            {"level": "严重", "description": "长期剥夺自由，留下不可逆的身份污点。"},
            {"level": "重大", "description": "跨地区或有组织，牵动多方利益与执法资源。"},
            {"level": "极端", "description": "动摇共同体存续，通常引发制度级清算。"},
        ],
        "organization_logic": [
            {"name": "黑市与保护伞", "summary": "地下交易需要执法缝隙，保护伞靠沉默换取分成。"},
            {"name": "帮派与家族", "summary": "血缘与地缘维系内部秩序，用私刑替代公权。"},
            {"name": "合法外壳与地下账本", "summary": "正当产业掩护现金流，账本掌握真正的权力。"},
            {"name": "线人与污点交易", "summary": "信息换豁免，线人既是资产也是随时可弃的缺口。"},
        ],
        "suggested_entities": [
            {"name": "执法官", "type": "character", "parent_hint": "characters/犯罪治理",
             "summary": "以条文为盾，负责划定越线与否的边界。"},
            {"name": "法外生存者", "type": "character", "parent_hint": "characters/犯罪治理",
             "summary": "在规则照不到的地方谋生，每一步都可能被定义为犯罪。"},
            {"name": "线人", "type": "character", "parent_hint": "characters/犯罪网络",
             "summary": "靠出售信息换取安全，永远站在两边都不信任的位置。"},
            {"name": "地下钱庄", "type": "faction", "parent_hint": "factions/犯罪网络",
             "summary": "替见不得光的收入洗出合法外观，抽成即权力。"},
            {"name": "黑市", "type": "faction", "parent_hint": "factions/犯罪网络",
             "summary": "交易规则由供需与暴力共同书写，进出都无需登记。"},
            {"name": "保护伞中间人", "type": "character", "parent_hint": "characters/犯罪网络",
             "summary": "不直接执法，却决定执法何时闭眼。"},
        ],
    },
    "资源": {
        "definition": (
            "资源是可被占有、分配并转化为行动能力的要素；"
            "稀缺程度与分配权决定了它在世界中的真实重量。"
        ),
        "categories": [
            {"name": "自然资源", "examples": ["水源", "矿脉", "耕地", "林地"]},
            {"name": "生产资源", "examples": ["工坊", "能源", "运输", "技术"]},
            {"name": "社会资源", "examples": ["人力", "关系", "情报", "信誉"]},
            {"name": "象征资源", "examples": ["名号", "血统", "仪式", "话语权"]},
            {"name": "灰色资源", "examples": ["走私品", "违禁技术", "黑账", "私兵"]},
        ],
        "severity_levels": [
            {"level": "匮乏", "description": "基本生存受威胁，争夺会迅速滑向暴力。"},
            {"level": "紧缺", "description": "需要排队与配给，分配者获得隐性权力。"},
            {"level": "平衡", "description": "供需大体稳定，矛盾以价格和契约消化。"},
            {"level": "充裕", "description": "总量充足，竞争转向质量、渠道与独占权。"},
            {"level": "过剩", "description": "价值崩塌，持有者反而需要销毁或寻找新用途。"},
        ],
        "organization_logic": [
            {"name": "分配机构", "summary": "谁掌握登记与配额，谁就实际掌握资源。"},
            {"name": "垄断与走私", "summary": "合法渠道越窄，地下渠道的溢价越高。"},
            {"name": "互助网络", "summary": "被分配体系遗漏的人，用互惠换取最低限度的生存。"},
            {"name": "资源黑账", "summary": "账面数字与真实库存分离，差额就是可动用的筹码。"},
        ],
        "suggested_entities": [
            {"name": "资源管理局", "type": "faction", "parent_hint": "factions/资源体系",
             "summary": "负责登记、配额与征调，权力来自别人必须来找它。"},
            {"name": "采集者", "type": "character", "parent_hint": "characters/资源体系",
             "summary": "最先接触资源，也最先承担枯竭与事故的代价。"},
            {"name": "走私商", "type": "character", "parent_hint": "characters/资源体系",
             "summary": "把配额缺口变成生意，靠路线与沉默维持利润。"},
            {"name": "黑市", "type": "faction", "parent_hint": "factions/资源体系",
             "summary": "合法渠道之外的第二套价格体系。"},
            {"name": "配额掮客", "type": "character", "parent_hint": "characters/资源体系",
             "summary": "不生产资源，只生产接近分配者的通道。"},
            {"name": "资源黑账", "type": "faction", "parent_hint": "factions/资源体系",
             "summary": "记录真实库存的暗账，掌握它的人可以随时制造短缺。"},
        ],
    },
}


class WorldDecomposeError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class WorldDecomposeService:
    """关键词解构服务；llm_client 可注入，便于测试降级路径。"""

    def __init__(
        self,
        *,
        llm_client: Optional[Callable[[Sequence[Mapping[str, str]],], str]] = None,
    ):
        self._llm_client = llm_client or default_llm_client

    def decompose(
        self,
        *,
        keyword: Any,
        entity_type: Any = "all",
        use_llm: Any = True,
        depth: Any = 2,
        limit: Any = 6,
    ) -> Dict[str, Any]:
        word = self._validate_keyword(keyword)
        normalized_type = self._validate_entity_type(entity_type)
        depth_value = self._validate_int(depth, "depth", 1, MAX_DEPTH, 2)
        limit_value = self._validate_int(limit, "limit", 1, MAX_LIMIT, 6)
        use_llm_value = _as_bool(use_llm, True)

        base = self._rule_result(word)
        degraded = False
        degraded_reason: Optional[str] = None
        model = "rule"
        result = base

        if use_llm_value:
            llm_result, reason = self._try_llm(word, depth_value)
            if llm_result is not None:
                result = llm_result
                model = "llm"
            else:
                degraded = True
                degraded_reason = reason

        categories = list(result.get("categories") or [])
        severity_levels = list(result.get("severity_levels") or [])
        organization_logic = list(result.get("organization_logic") or [])[: depth_value + 1]
        suggested = list(result.get("suggested_entities") or [])
        if normalized_type != "all":
            suggested = [item for item in suggested if item.get("type") == normalized_type]
        suggested = suggested[:limit_value]

        return {
            "keyword": word,
            "entity_type": normalized_type,
            "depth": depth_value,
            "limit": limit_value,
            "dry_run": True,
            "persisted": False,
            "model": model,
            "degraded": degraded,
            "degraded_reason": degraded_reason,
            "definition": str(result.get("definition") or "").strip(),
            "categories": categories,
            "severity_levels": severity_levels,
            "organization_logic": organization_logic,
            "suggested_entities": suggested,
            "generated_at": utcnow_iso(),
        }

    # ---- 参数校验 ----

    @staticmethod
    def _validate_keyword(value: Any) -> str:
        word = str(value or "").strip()
        if not word:
            raise WorldDecomposeError("keyword 不能为空", 400)
        if len(word) > MAX_KEYWORD_CHARS:
            raise WorldDecomposeError(
                f"keyword 过长（最多 {MAX_KEYWORD_CHARS} 字）", 400
            )
        if "\n" in word or "\r" in word or "\x00" in word:
            raise WorldDecomposeError("keyword 不能包含换行或控制字符", 400)
        return word

    @staticmethod
    def _validate_entity_type(value: Any) -> str:
        normalized = str(value or "all").strip().lower() or "all"
        if normalized not in {"all", "character", "faction"}:
            raise WorldDecomposeError("entity_type 只支持 character、faction、all", 400)
        return normalized

    @staticmethod
    def _validate_int(value: Any, name: str, minimum: int, maximum: int, default: int) -> int:
        if value is None or value == "":
            return default
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise WorldDecomposeError(f"{name} 必须是整数", 400) from None
        if number < minimum or number > maximum:
            raise WorldDecomposeError(
                f"{name} 必须在 {minimum}-{maximum} 之间", 400
            )
        return number

    # ---- 本地规则池 ----

    def _rule_result(self, keyword: str) -> Dict[str, Any]:
        pool = self._match_pool(keyword)
        if pool is not None:
            return _clone(pool)
        return self._generic_result(keyword)

    @staticmethod
    def _match_pool(keyword: str) -> Optional[Dict[str, Any]]:
        matches = [key for key in RULE_POOLS if key in keyword]
        if not matches:
            return None
        return RULE_POOLS[max(matches, key=len)]

    @staticmethod
    def _generic_result(keyword: str) -> Dict[str, Any]:
        segment = _safe_segment(keyword)
        return {
            "definition": (
                f"「{keyword}」在当前世界设定中指向一套可被观察、分配与争夺的关系结构；"
                "它既是行为，也是组织方式与代价来源。"
            ),
            "categories": [
                {"name": "直接行为", "examples": [f"{keyword}的发起者", f"{keyword}的执行方式"]},
                {"name": "组织结构", "examples": [f"{keyword}的明面机构", f"{keyword}的暗面网络"]},
                {"name": "规则边界", "examples": [f"{keyword}的合法区间", f"{keyword}的越线代价"]},
                {"name": "代价与受益", "examples": [f"{keyword}的承担者", f"{keyword}的获益者"]},
            ],
            "severity_levels": [
                {"level": "轻微", "description": f"{keyword}只造成局部摩擦，可被日常规则吸收。"},
                {"level": "一般", "description": f"{keyword}开始影响资源分配，需要有人出面调停。"},
                {"level": "严重", "description": f"{keyword}破坏既有秩序，迫使组织选边站。"},
                {"level": "重大", "description": f"{keyword}牵动多方利益，可能改写地区格局。"},
                {"level": "极端", "description": f"{keyword}成为制度级问题，旧规则整体失效。"},
            ],
            "organization_logic": [
                {"name": "明面机构与暗面网络", "summary": f"{keyword}的正规渠道与地下渠道互相供养。"},
                {"name": "资源交换链", "summary": f"{keyword}的参与者用资源、信息与豁免彼此交换。"},
                {"name": "规则解释权", "summary": f"谁有权定义{keyword}，谁就掌握惩罚与豁免的开关。"},
                {"name": "代价转移", "summary": f"{keyword}的成本往往被推给最没有议价能力的人。"},
            ],
            "suggested_entities": [
                {"name": f"{keyword}执行者", "type": "character",
                 "parent_hint": f"characters/{segment}",
                 "summary": f"直接参与{keyword}的人，熟悉其中的操作细节与风险。"},
                {"name": f"{keyword}监管机构", "type": "faction",
                 "parent_hint": f"factions/{segment}",
                 "summary": f"负责界定{keyword}边界并分配许可的正式组织。"},
                {"name": f"{keyword}地下网络", "type": "faction",
                 "parent_hint": f"factions/{segment}",
                 "summary": f"在正式规则之外承接{keyword}需求的非正式网络。"},
                {"name": f"{keyword}受益者", "type": "character",
                 "parent_hint": f"characters/{segment}",
                 "summary": f"不直接出手，却从{keyword}的持续存在中获益。"},
            ],
        }

    # ---- LLM 推导（失败一次重试，整体 20s 超时） ----

    def _try_llm(self, keyword: str, depth: int) -> tuple[Optional[Dict[str, Any]], Optional[str]]:
        messages = [
            {"role": "system", "content": LLM_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"关键词：{keyword}\n"
                    f"展开深度：{depth}（1-3，越大越偏组织结构）\n"
                    "只输出 JSON。"
                ),
            },
        ]
        deadline = _monotonic() + LLM_TIMEOUT_SECONDS
        last_reason = "LLM 未配置或返回空"
        for attempt in range(2):
            remaining = deadline - _monotonic()
            if remaining <= 0:
                return None, f"LLM 超时（{int(LLM_TIMEOUT_SECONDS)}s），已降级为本地规则池"
            try:
                raw = self._call_with_timeout(messages, remaining)
            except TimeoutError:
                return None, f"LLM 超时（{int(LLM_TIMEOUT_SECONDS)}s），已降级为本地规则池"
            except Exception as exc:
                last_reason = f"LLM 调用异常：{exc}"
                continue

            text = str(raw or "").strip()
            if not text:
                last_reason = "LLM 未配置或返回空"
                continue

            payload = _extract_json(text)
            normalized = self._normalize_llm_payload(payload, keyword)
            if normalized is not None:
                return normalized, None
            last_reason = "LLM 返回非法 JSON（已重试一次）"

        return None, f"{last_reason}，已降级为本地规则池"

    def _call_with_timeout(self, messages: Sequence[Mapping[str, str]], timeout: float) -> str:
        result_queue: "queue.Queue[Any]" = queue.Queue()

        def worker() -> None:
            try:
                result_queue.put(("ok", self._llm_client(messages)))
            except BaseException as exc:  # noqa: BLE001 - 统一交回主线程判断
                result_queue.put(("error", exc))

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        thread.join(timeout)
        if thread.is_alive():
            raise TimeoutError("LLM 调用超时")
        status, value = result_queue.get_nowait()
        if status == "error":
            raise value
        return str(value or "")

    def _normalize_llm_payload(self, payload: Any, keyword: str) -> Optional[Dict[str, Any]]:
        if not isinstance(payload, Mapping):
            return None
        definition = str(payload.get("definition") or "").strip()
        categories = _normalize_categories(payload.get("categories"))
        if not definition or not categories:
            return None

        base = self._rule_result(keyword)
        severity = _normalize_severity(payload.get("severity_levels"))
        organization = _normalize_organization(payload.get("organization_logic"))
        suggested = _normalize_suggested(payload.get("suggested_entities"))

        return {
            "definition": definition,
            "categories": categories,
            "severity_levels": severity or list(base.get("severity_levels") or []),
            "organization_logic": organization or list(base.get("organization_logic") or []),
            "suggested_entities": suggested or list(base.get("suggested_entities") or []),
        }


# ---- 规范化辅助 ----


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _clone(value: Mapping[str, Any]) -> Dict[str, Any]:
    return json.loads(json.dumps(value, ensure_ascii=False))


def _extract_json(raw: str) -> Optional[Any]:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except ValueError:
        return None


def _normalize_categories(value: Any) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    if not isinstance(value, list):
        return items
    for entry in value:
        if isinstance(entry, Mapping):
            name = str(entry.get("name") or "").strip()
            if not name:
                continue
            examples = [
                str(item).strip()
                for item in (entry.get("examples") or [])
                if str(item).strip()
            ][:6]
        else:
            name = str(entry or "").strip()
            examples = []
        if name:
            items.append({"name": name, "examples": examples})
    return items[:8]


def _normalize_severity(value: Any) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    if not isinstance(value, list):
        return items
    for entry in value:
        if isinstance(entry, Mapping):
            level = str(entry.get("level") or "").strip()
            description = str(entry.get("description") or "").strip()
        else:
            level = str(entry or "").strip()
            description = ""
        if level:
            items.append({"level": level, "description": description})
    return items[:8]


def _normalize_organization(value: Any) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    if not isinstance(value, list):
        return items
    for entry in value:
        if isinstance(entry, Mapping):
            name = str(entry.get("name") or "").strip()
            summary = str(entry.get("summary") or "").strip()
        else:
            name = str(entry or "").strip()
            summary = ""
        if name:
            items.append({"name": name, "summary": summary})
    return items[:8]


def _normalize_suggested(value: Any) -> List[Dict[str, str]]:
    items: List[Dict[str, str]] = []
    if not isinstance(value, list):
        return items
    for entry in value:
        if not isinstance(entry, Mapping):
            continue
        name = str(entry.get("name") or "").strip()
        if not name:
            continue
        entity_type = str(entry.get("type") or "").strip().lower()
        if entity_type not in {"character", "faction"}:
            entity_type = "faction" if any(
                keyword in name for keyword in ("会", "阁", "宗", "盟", "司", "局", "帮", "教")
            ) else "character"
        parent_hint = str(entry.get("parent_hint") or "").strip()
        if not parent_hint:
            parent_hint = (
                "characters/衍生" if entity_type == "character" else "factions/衍生"
            )
        parent_hint = parent_hint.replace("\\", "/").strip("/")
        if not parent_hint.startswith(("characters/", "factions/", "scenes/")):
            parent_hint = (
                "characters/衍生" if entity_type == "character" else "factions/衍生"
            )
        summary = str(entry.get("summary") or "").strip()
        items.append({
            "name": name,
            "type": entity_type,
            "parent_hint": parent_hint,
            "summary": summary,
        })
    return items[:MAX_LIMIT]


def _safe_segment(keyword: str) -> str:
    cleaned = re.sub(r"[\\/:*?\"<>|\s]+", "_", keyword).strip("_")
    return cleaned or "衍生"


def _monotonic() -> float:
    import time

    return time.monotonic()
