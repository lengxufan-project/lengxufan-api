"""对话 Markdown 导出功能包（只读）。

入口：
    export_conversation_markdown(...) -> dict

只读 v2_data_dir 下的 events.jsonl / memories.json / cognition.json
/ entities.json / scene.json，按事件原始顺序拼装 Markdown，
写入 paths.EXPORT_DIR 下的时间戳文件。绝不修改原数据。
"""
from .markdown_exporter import export_conversation_markdown

__all__ = ["export_conversation_markdown"]
