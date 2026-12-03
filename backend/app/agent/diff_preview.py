"""工具调用审批前的 Unified Diff 预览生成器。

在用户决定是否批准 `edit_file` 或 `write_file` 之前，依据当前演示目录中的
实际文件内容模拟变更并生成标准 Unified Diff，辅助用户直观审查修改。
"""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Any


def _safe_target_file(workspace_root: Path, raw_path: str) -> Path | None:
    """将工具参数中的路径限定在工作区内部，越界时返回 None。"""
    root = workspace_root.resolve()
    candidate = Path(raw_path)
    resolved = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        return None
    return resolved


def build_tool_diff_preview(
    workspace_root: Path,
    tool_name: str,
    args: dict[str, Any],
) -> str | None:
    """为文件编辑与写入工具生成可读的 Unified Diff 文本。"""
    raw_path = args.get("path")
    if not isinstance(raw_path, str) or not raw_path.strip():
        return None

    target = _safe_target_file(workspace_root, raw_path)
    if target is None:
        return None

    display_path = str(target.relative_to(workspace_root.resolve())).replace("\\", "/")
    original_text = ""
    if target.is_file():
        try:
            original_text = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return None

    proposed_text: str | None = None
    if tool_name == "write_file":
        content = args.get("content")
        if isinstance(content, str):
            proposed_text = content
    elif tool_name == "edit_file":
        replacements = args.get("replacements")
        if isinstance(replacements, list) and replacements:
            updated = original_text
            for item in replacements:
                if not isinstance(item, dict):
                    continue
                old_seg = item.get("old_text") or item.get("old") or item.get("search")
                new_seg = item.get("new_text")
                if new_seg is None:
                    new_seg = item.get("new")
                if new_seg is None:
                    new_seg = item.get("replace")
                if isinstance(old_seg, str) and isinstance(new_seg, str) and old_seg in updated:
                    updated = updated.replace(old_seg, new_seg, 1)
            proposed_text = updated
        else:
            old_text = args.get("old_text")
            new_text = args.get("new_text")
            if isinstance(old_text, str) and isinstance(new_text, str):
                count = (
                    replacements
                    if isinstance(replacements, int) and replacements > 0
                    else 1
                )
                if old_text in original_text:
                    proposed_text = original_text.replace(old_text, new_text, count)
                else:
                    # 即使片段未完全命中，也展示意图变更帮助用户判断
                    proposed_text = original_text

    if proposed_text is None:
        return None

    diff_lines = list(
        difflib.unified_diff(
            original_text.splitlines(keepends=True),
            proposed_text.splitlines(keepends=True),
            fromfile=f"a/{display_path}",
            tofile=f"b/{display_path}",
            n=3,
        )
    )
    if not diff_lines:
        return f"--- a/{display_path}\n+++ b/{display_path}\n@@ 无文本差异 @@"
    return "".join(diff_lines)
