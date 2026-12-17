"""events_maintenance 功能包测试：哈希链校验 / 污染扫描 / 安全重置。"""
from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from events import (  # noqa: E402
    EventRecord,
    GENESIS_HASH,
    JsonlEventRepository,
    SceneState,
)
from features.events_maintenance import (  # noqa: E402
    IntegrityResult,
    PollutionReport,
    ResetReport,
    scan_pollution,
    verify_hash_chain,
    reset_event_chain,
)


# ---------- fixtures ----------


@pytest.fixture()
def tmp_event_file(tmp_path):
    """一个放在 tmp_path 下的 events.jsonl 路径（尚未创建）。"""
    return str(tmp_path / "events.jsonl")


@pytest.fixture()
def seeded_repo(tmp_event_file, tmp_path):
    """用 JsonlEventRepository 追加 3 条合法事件，返回 (event_file, repo)。"""
    repo = JsonlEventRepository(
        tmp_event_file,
        str(tmp_path / "scene.json"),
    )
    base = SceneState()
    with open(str(tmp_path / "scene.json"), "w", encoding="utf-8") as f:
        json.dump(base.to_dict(), f, ensure_ascii=False, indent=2)

    def _build(seq, initiator, action):
        import uuid
        scene = repo.load_scene()
        record = EventRecord(
            event_id=f"evt_{uuid.uuid4().hex[:16]}",
            thread_id="main",
            sequence=seq,
            event_time=scene.narrative_time,
            record_time="2026-12-16T12:00:00+00:00",
            initiator=initiator,
            initiator_kind="user" if seq % 2 == 1 else "ai",
            action=action,
            action_type="say",
            scene_id="default",
            causal_parent=None,
            payload={"demo": True},
        )
        return repo.append(record)

    _build(1, "来访者", "你好。")
    _build(2, "冷旭帆", "嗯。")
    _build(3, "来访者", "今天怎么样")
    return tmp_event_file, repo


# =========================================================
#  Part A: 哈希链校验
# =========================================================


class TestVerifyHashChain:
    def test_file_missing_returns_ok(self, tmp_event_file):
        """文件不存在 → 视作 0 条事件、无断裂。"""
        result = verify_hash_chain(tmp_event_file)
        assert isinstance(result, IntegrityResult)
        assert result.total_lines == 0
        assert result.total_events == 0
        assert result.ok is True
        assert result.broken_count == 0

    def test_legit_chain_passes(self, seeded_repo):
        event_file, _repo = seeded_repo
        result = verify_hash_chain(event_file)
        assert result.ok is True
        assert result.total_events == 3
        assert result.broken_count == 0
        assert result.issues == []

    def test_jsonl_body_tampered_triggers_record_hash_failure(self, seeded_repo):
        """把第 2 行的 action 改成别的 → record_hash 自校验失败。"""
        event_file, _repo = seeded_repo
        lines = _read_lines(event_file)
        payload = json.loads(lines[1])
        payload["action"] = "我被篡改了"
        lines[1] = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        _write_lines(event_file, lines)

        result = verify_hash_chain(event_file)
        assert result.ok is False
        assert result.broken_count == 1
        issue = result.issues[0]
        assert issue.line_no == 2
        assert issue.sequence == 2
        assert "record_hash" in issue.reason

    def test_middle_line_deleted_triggers_prev_hash_gap(self, seeded_repo):
        """删掉第 2 行 → 第 3 行的 prev_hash 对不上新链尾。"""
        event_file, _repo = seeded_repo
        lines = _read_lines(event_file)
        del lines[1]
        _write_lines(event_file, lines)

        result = verify_hash_chain(event_file)
        assert result.ok is False
        assert result.broken_count == 1
        issue = result.issues[0]
        # 删中间行之后，第三条的 prev_hash 不匹配链尾，或序号不连续
        assert issue.line_no == 2
        assert ("prev_hash" in issue.reason) or ("序号" in issue.reason)


# =========================================================
#  Part B: 污染扫描
# =========================================================


class TestPollutionScan:
    def test_missing_file_returns_zero_hits(self, tmp_event_file):
        result = scan_pollution(tmp_event_file)
        assert isinstance(result, PollutionReport)
        assert result.total_events == 0
        assert result.hit_count == 0

    def test_js_object_hit(self, tmp_event_file, tmp_path):
        """action = '[object Object]' 被标记为 js_object 污染。"""
        lines = [
            _make_event_line(seq=1, action="[object Object]", eid="evt_jsobj_01"),
            _make_event_line(seq=2, action="正常消息", eid="evt_normal_01"),
        ]
        _write_lines(tmp_event_file, lines)
        result = scan_pollution(tmp_event_file)
        assert result.total_events == 2
        assert result.hit_count == 1
        hit = result.hits[0]
        assert hit.rule == "js_object"
        assert hit.sequence == 1
        assert hit.event_id == "evt_jsobj_01"

    def test_question_marks_hit(self, tmp_event_file):
        """action 含连续 ≥ 3 个问号被标记为 question_marks。"""
        lines = [
            _make_event_line(seq=1, action="????这是乱码", eid="evt_qm_01"),
            _make_event_line(seq=2, action="今天天气怎么样", eid="evt_ok_01"),
        ]
        _write_lines(tmp_event_file, lines)
        result = scan_pollution(tmp_event_file)
        assert result.hit_count == 1
        assert result.hits[0].rule == "question_marks"

    def test_encoding_error_hit(self, tmp_event_file):
        """手动写入一个非 UTF-8 字节行（合法 UTF-8 的 event 行 + 一行 GBK 字节）。"""
        lines = [
            _make_event_line(seq=1, action="合法 UTF-8", eid="evt_ok_01"),
        ]
        _write_lines(tmp_event_file, lines)
        with open(tmp_event_file, "ab") as fb:
            # GBK 编码的 "被" → 2字节；以二进制形式追加，确保 UTF-8 decode 失败
            fb.write(b"\xbf\xbesecond_line_not_utf8\n")

        result = scan_pollution(tmp_event_file)
        assert result.encoding_errors == 1
        enc_hits = [h for h in result.hits if h.rule == "encoding"]
        assert len(enc_hits) == 1

    def test_clean_event_no_false_positive(self, seeded_repo):
        event_file, _repo = seeded_repo
        result = scan_pollution(event_file)
        assert result.hit_count == 0
        assert result.encoding_errors == 0


# =========================================================
#  Part C: 安全重置
# =========================================================


class TestGenesisReset:
    def test_reset_creates_backup_and_empties_events(self, tmp_path):
        """一次正常重置：备份目录存在、events.jsonl 清空、scene.json 重建。"""
        v2_data = tmp_path / "v2_data"
        backup_dir = tmp_path / "backup"
        v2_data.mkdir()

        # 先造点东西进去
        event_file = v2_data / "events.jsonl"
        event_file.write_text(
            _make_event_line(seq=1, action="test", eid="evt_x_01") + "\n",
            encoding="utf-8",
        )
        scene_file = v2_data / "scene.json"
        scene_file.write_text(
            json.dumps({"scene_id": "default", "location": "999室"}),
            encoding="utf-8",
        )
        # 一个旧备份目录（不应被删除）
        old_backup = backup_dir / "20260101_000000_old_backup"
        old_backup.mkdir(parents=True)
        (old_backup / "dummy.txt").write_text("old", encoding="utf-8")

        report = reset_event_chain(
            str(v2_data),
            str(backup_dir),
            seed=False,
        )
        assert isinstance(report, ResetReport)
        assert report.backup_dir != ""
        assert os.path.isdir(report.backup_dir)
        assert report.backup_size_bytes > 0
        assert os.path.exists(report.events_file)
        assert os.path.exists(report.scene_file)
        # events.jsonl 应为空文件
        assert os.path.getsize(report.events_file) == 0
        # scene.json 是合法 JSON
        with open(report.scene_file, "r", encoding="utf-8") as f:
            scene_data = json.load(f)
        assert "scene_id" in scene_data
        assert report.seeded is False

        # 旧备份没有被删除
        assert old_backup.exists()
        assert (old_backup / "dummy.txt").read_text(encoding="utf-8") == "old"

    def test_two_resets_keep_both_backups(self, tmp_path):
        """连续两次 reset，两次备份目录都存在且互不覆盖。"""
        v2_data = tmp_path / "v2_data"
        backup_dir = tmp_path / "backup"
        v2_data.mkdir()
        (v2_data / "events.jsonl").write_text(
            _make_event_line(seq=1, action="one", eid="evt_1_01") + "\n",
            encoding="utf-8",
        )
        (v2_data / "scene.json").write_text(
            json.dumps({"scene_id": "default"}), encoding="utf-8"
        )

        r1 = reset_event_chain(str(v2_data), str(backup_dir), seed=False)
        (v2_data / "events.jsonl").write_text(
            _make_event_line(seq=1, action="two", eid="evt_2_01") + "\n",
            encoding="utf-8",
        )
        r2 = reset_event_chain(str(v2_data), str(backup_dir), seed=False)

        assert r1.backup_dir != r2.backup_dir
        assert os.path.isdir(r1.backup_dir)
        assert os.path.isdir(r2.backup_dir)
        # 备份 1 里应还有旧事件
        with open(os.path.join(r1.backup_dir, "events.jsonl"), "r", encoding="utf-8") as f:
            content_1 = f.read()
        assert "evt_1_01" in content_1

    def test_reset_with_seed_rebuilds_entities_and_world(self, tmp_path):
        """seed=True 时，entities.json 与 world/ 由 seed_demo_world 重建。"""
        v2_data = tmp_path / "v2_data"
        backup_dir = tmp_path / "backup"
        v2_data.mkdir()
        (v2_data / "events.jsonl").write_text(
            _make_event_line(seq=1, action="x", eid="evt_s_01") + "\n",
            encoding="utf-8",
        )
        (v2_data / "scene.json").write_text(
            json.dumps({"scene_id": "default"}), encoding="utf-8"
        )

        report = reset_event_chain(str(v2_data), str(backup_dir), seed=True)
        assert report.seeded is True
        assert report.seed_report is not None
        # 种子重建后 entities.json 存在
        entities_file = v2_data / "entities.json"
        assert entities_file.exists()
        # world/characters 目录应已创建
        assert (v2_data / "world" / "characters").is_dir()


# =========================================================
#  helpers
# =========================================================


def _make_event_line(*, seq: int, action: str, eid: str) -> str:
    """构造一条可被 EventRecord.from_dict 解析的 JSONL 行，record_hash 自洽。"""
    payload = EventRecord(
        event_id=eid,
        thread_id="main",
        sequence=seq,
        event_time="2026-09-01T08:00:00",
        record_time="2026-12-16T12:00:00+00:00",
        initiator="来访者",
        initiator_kind="user",
        action=action,
        action_type="say",
        scene_id="default",
        causal_parent=None,
        prev_hash=GENESIS_HASH if seq == 1 else "",
    )
    # 自己填 prev_hash（链头是 GENESIS_HASH）
    # 注意：这里只是造测试数据，integrity 校验时每条的 prev_hash 需要匹配上一条的 record_hash，
    # 所以我们把 seq 传入时由调用方保证链已经闭合；单条造数据时 prev_hash 先填 GENESIS_HASH。
    body = payload.to_dict()
    body["prev_hash"] = GENESIS_HASH if seq == 1 else body["prev_hash"]
    temp = EventRecord.from_dict(body)
    final = temp.to_dict()
    final["record_hash"] = temp.compute_hash()
    return json.dumps(final, ensure_ascii=False, separators=(",", ":"))


def _read_lines(path: str):
    with open(path, "r", encoding="utf-8-sig") as f:
        return [l.rstrip("\n") for l in f if l.strip()]


def _write_lines(path: str, lines):
    with open(path, "w", encoding="utf-8") as f:
        for line in lines:
            f.write(line.rstrip("\n") + "\n")
