"""旧数据静默迁移脚本测试：幂等、截断、跳过、缺失、草稿实体、dry-run 零写入。"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from migrate_old_data import migrate  # noqa: E402


def _write(path, text, encoding="utf-8"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding=encoding, newline="\n") as f:
        f.write(text)


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _run(tmp_path, sources, *, dry_run=False, limit_files=1000, max_total_mb=100):
    data = tmp_path / "data"
    world = tmp_path / "world"
    return migrate(
        sources=[str(item) for item in sources],
        data_dir=str(data),
        world_dir=str(world),
        ledger_path=str(data / "migration_ledger.json"),
        dry_run=dry_run,
        limit_files=limit_files,
        max_total_mb=max_total_mb,
    ), data, world


def test_second_run_is_unchanged_and_idempotent(tmp_path):
    src = tmp_path / "src"
    _write(str(src / "小说创作" / "甲.md"), "# 甲\n\n第一段设定。\n")
    _write(str(src / "小说创作" / "乙.txt"), "乙的正文，没有标签。\n")
    (src / "小说创作" / "封面.png").write_bytes(b"png-bytes")

    first, data, world = _run(tmp_path, [src])
    assert first["imported"] == 2
    assert first["unchanged"] == 0
    assert first["skipped_non_text"] == 1
    assert first["created_entities"] == 0
    assert first["missing_paths"] == []

    written = sorted(first["written"])
    assert written == ["_Old_Draft/src/小说创作/乙.md", "_Old_Draft/src/小说创作/甲.md"]
    for rel in written:
        assert (world / rel).is_file()

    second, _, _ = _run(tmp_path, [src])
    assert second["imported"] == 0
    assert second["unchanged"] == 2
    assert second["created_entities"] == 0
    assert second["written"] == []
    assert second["skipped_non_text"] == 1

    ledger = json.loads((data / "migration_ledger.json").read_text(encoding="utf-8"))
    assert len(ledger["entries"]) == 2
    assert not (data / "entities.json").exists()


def test_truncation_is_annotated_in_file_header(tmp_path):
    src = tmp_path / "src"
    content = "# 超长篇\n\n" + "字" * 25000
    _write(str(src / "超长篇.md"), content)

    report, _, world = _run(tmp_path, [src])
    assert report["imported"] == 1
    assert len(report["truncated_files"]) == 1
    item = report["truncated_files"][0]
    assert item["original_chars"] == len(content)
    assert item["kept_chars"] == 5000

    target = world / "_Old_Draft" / "src" / "超长篇.md"
    text = _read(str(target))
    assert f"<!-- 已截断：原文 {len(content)} 字，仅保留前 5000 字 -->" in text
    assert "truncated: true" in text
    body = text.split("---\n", 2)[2]
    assert len(body) < 5200


def test_non_text_and_undecodable_are_reported_without_crashing(tmp_path):
    src = tmp_path / "src"
    src.mkdir(parents=True, exist_ok=True)
    (src / "图片.bmp").write_bytes(b"\x00\x01")
    _write(str(src / "中文GBK.txt"), "这是一段 GBK 编码的中文。\n", encoding="gbk")
    (src / "坏编码.bin.md").write_bytes(b"\xff\xff\xff\xff")

    report, _, world = _run(tmp_path, [src])
    assert report["skipped_non_text"] == 1
    assert len(report["undecodable"]) == 1
    assert report["undecodable"][0]["path"].endswith("坏编码.bin.md")
    assert report["imported"] == 1
    assert report["encodings"].get("gbk") == 1
    assert (world / "_Old_Draft" / "src" / "中文GBK.md").is_file()


def test_missing_paths_are_reported_not_fatal(tmp_path):
    src = tmp_path / "src"
    _write(str(src / "有效.md"), "# 有效\n\n正文。\n")
    gone = str(tmp_path / "不存在的目录")

    report, _, _ = _run(tmp_path, [src, gone])
    assert report["missing_paths"] == [gone]
    assert report["imported"] == 1
    missing_entry = next(item for item in report["sources"] if item["path"] == gone)
    assert missing_entry["exists"] is False and missing_entry["kind"] == "missing"


def test_tagged_file_creates_marked_draft_entity(tmp_path):
    src = tmp_path / "src"
    _write(str(src / "档案" / "【角色】沈见山.md"), "# 沈见山\n\n守夜人。\n")
    _write(str(src / "随笔" / "随手记.md"), "随手记，没有标签。\n")

    report, data, world = _run(tmp_path, [src])
    assert report["created_entities"] == 1
    assert report["reused_entities"] == 0
    assert report["entity_conflicts"] == []

    entities = json.loads((data / "entities.json").read_text(encoding="utf-8"))["entities"]
    draft = next(item for item in entities if item["entity_id"] == "character:沈见山")
    assert draft["entity_type"] == "character"
    assert draft["public_attributes"]["old_data_draft"] is True
    assert draft["public_attributes"]["draft_layer"] == "_Old_Draft"
    attrs_tags = draft["public_attributes"]["tags"]
    assert "old_data_draft" in attrs_tags
    assert draft["metadata"]["world_file"].startswith("_Old_Draft/")

    draft_file = world / draft["metadata"]["world_file"]
    assert "entity_type: draft" in _read(str(draft_file))
    assert "old_data_draft: true" in _read(str(draft_file))

    # 无标签文件只作为草稿存在，绝不造实体
    plain = world / "_Old_Draft" / "src" / "随笔" / "随手记.md"
    assert plain.is_file()
    assert "entity_type: draft" in _read(str(plain))

    second, _, _ = _run(tmp_path, [src])
    assert second["created_entities"] == 0
    assert second["reused_entities"] == 0
    assert second["unchanged"] == 2


def test_filename_compound_word_is_not_a_tag(tmp_path):
    src = tmp_path / "src"
    _write(str(src / "02_角色生成公式.md"), "# 角色生成公式\n\n这是规则文档，不是角色。\n")

    report, _, world = _run(tmp_path, [src])
    assert report["imported"] == 1
    assert report["created_entities"] == 0

    text = _read(str(world / "_Old_Draft" / "src" / "02_角色生成公式.md"))
    assert "name: 02_角色生成公式" in text
    assert "entity_id:" not in text


def test_dry_run_writes_nothing(tmp_path):
    src = tmp_path / "src"
    _write(str(src / "【角色】某人.md"), "# 某人\n\n草稿。\n")
    _write(str(src / "笔记.md"), "笔记正文。\n")

    def snapshot():
        files = []
        for root in (tmp_path / "data", tmp_path / "world"):
            if not root.exists():
                continue
            for dirpath, _dirs, names in os.walk(root):
                for name in sorted(names):
                    path = os.path.join(dirpath, name)
                    stat = os.stat(path)
                    files.append((os.path.relpath(path, str(tmp_path)), stat.st_size, stat.st_mtime_ns))
        return sorted(files)

    before = snapshot()
    report, data, world = _run(tmp_path, [src], dry_run=True)
    after = snapshot()

    assert before == after == []
    assert report["dry_run"] is True
    assert report["persisted"] is False
    assert report["imported"] == 2
    assert report["created_entities"] == 1
    assert sorted(report["would_write"]) == [
        "_Old_Draft/src/【角色】某人.md",
        "_Old_Draft/src/笔记.md",
    ]
    assert not (data / "migration_ledger.json").exists()
    assert not (data / "entities.json").exists()
    assert not world.exists()


def test_rescan_does_not_create_entities_for_draft_layer(tmp_path):
    from entities import EntityService, JsonEntityRepository
    from services.entity_markdown import EntityMarkdownService

    world = tmp_path / "world"
    os.makedirs(str(world / "_Old_Draft"))
    _write(str(world / "_Old_Draft" / "路人甲.md"), "# 路人甲\n\n纯文本，无标签。\n")
    service = EntityMarkdownService(
        entities=EntityService(JsonEntityRepository(str(tmp_path / "data" / "entities.json"))),
        world_dir=str(world),
    )
    result = service.rescan()
    assert result["added"] == 0
    assert any(
        item["file"] == "_Old_Draft/路人甲.md" and "草稿层" in item["reason"]
        for item in result["skipped"]
    )
    assert not (tmp_path / "data" / "entities.json").exists()


def test_draft_entities_are_not_injected_into_chat_context(tmp_path, monkeypatch):
    from orchestrator import get_orchestrator, reset_orchestrator

    src = tmp_path / "src"
    _write(str(src / "【角色】沈见山.md"), "# 沈见山\n\n守夜人。\n")
    _, data, world = _run(tmp_path, [src])
    assert (data / "entities.json").exists()

    monkeypatch.setenv("VB_V2_DATA_DIR", str(data))
    monkeypatch.setenv("VB_WORLD_DIR", str(world))
    reset_orchestrator()
    captured = {}

    def engine(context):
        captured.update(context)
        return "嗯。"

    try:
        orchestrator = get_orchestrator()
        orchestrator.handle_chat(char_id="lengxufan", user_id="demo", message="你好", reply_engine=engine)
    finally:
        reset_orchestrator()

    dumped = json.dumps(captured, ensure_ascii=False)
    assert "沈见山" not in dumped
    assert "old_data_draft" not in dumped
    assert captured["character"]["entity_id"] == "character:lengxufan"
    assert "memories" in captured
