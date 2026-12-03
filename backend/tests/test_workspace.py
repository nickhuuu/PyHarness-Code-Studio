"""演示工作区浏览服务与 Diff 预览单元测试（TDD 先行）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.agent.diff_preview import build_tool_diff_preview
from app.services.workspace_service import WorkspaceError, WorkspaceService


def test_workspace_tree_and_read_file(tmp_path: Path) -> None:
    """应列出工作区目录树（忽略缓存目录）并正确读取文件与语言标识。"""
    (tmp_path / "app.py").write_text("print('hello')\n", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "notes.md").write_text("# 笔记\n", encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "junk.pyc").write_bytes(b"123")

    service = WorkspaceService(tmp_path)
    tree = service.list_tree()
    names = [node.name for node in tree]

    assert "app.py" in names
    assert "sub" in names
    assert "__pycache__" not in names

    file_content = service.read_file("sub/notes.md")
    assert file_content.language == "markdown"
    assert "# 笔记" in file_content.content


def test_workspace_read_blocks_path_traversal(tmp_path: Path) -> None:
    """尝试读取演示目录之外的文件必须抛出 WorkspaceError。"""
    outside = tmp_path.parent / "outside_secret.txt"
    outside.write_text("top-secret", encoding="utf-8")

    service = WorkspaceService(tmp_path)
    with pytest.raises(WorkspaceError):
        service.read_file("../outside_secret.txt")


def test_diff_preview_for_edit_and_write_file(tmp_path: Path) -> None:
    """应为 edit_file 和 write_file 生成包含变更行的统一 Diff 预览。"""
    target = tmp_path / "calc.py"
    target.write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")

    edit_diff = build_tool_diff_preview(
        workspace_root=tmp_path,
        tool_name="edit_file",
        args={
            "path": "calc.py",
            "old_text": "return a - b",
            "new_text": "return a + b",
        },
    )
    assert edit_diff is not None
    assert "-    return a - b" in edit_diff
    assert "+    return a + b" in edit_diff

    write_diff = build_tool_diff_preview(
        workspace_root=tmp_path,
        tool_name="write_file",
        args={
            "path": "new_module.py",
            "content": "VALUE = 42\n",
        },
    )
    assert write_diff is not None
    assert "+VALUE = 42" in write_diff

    batch_diff = build_tool_diff_preview(
        workspace_root=tmp_path,
        tool_name="edit_file",
        args={
            "path": "calc.py",
            "replacements": [{"old_text": "return a - b", "new_text": "return a + b"}],
        },
    )
    assert batch_diff is not None
    assert "+    return a + b" in batch_diff
