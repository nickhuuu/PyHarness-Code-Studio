"""Subagent 配置管理服务单元测试（TDD 先行）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.schemas import CreateSubagentRequest, UpdateSubagentRequest
from app.services.subagent_service import SubagentError, SubagentService


def test_list_and_crud_subagents_with_workspace_override(tmp_path: Path) -> None:
    """应列出全局与工作区 Subagent，支持创建、编辑 Prompt/权限/开关与删除。"""
    global_dir = tmp_path / "global_agents"
    ws_dir = tmp_path / "ws_agents"
    global_dir.mkdir()
    (global_dir / "explorer.md").write_text(
        "---\nname: explorer\ntitle: 探索员\nrole: 调研\n"
        "description: 全局调研\nreadonly: true\nenabled: true\n---\n\n全局指令\n",
        encoding="utf-8",
    )

    service = SubagentService(global_dir=global_dir, workspace_dir=ws_dir)
    items = service.list_subagents()
    # 包含磁盘上的 explorer 以及内置 self
    assert any(a.name == "explorer" and a.scope == "global" for a in items)
    assert any(a.name == "self" and a.scope == "builtin" for a in items)

    # 创建工作区专属自定义 Subagent
    created = service.create_subagent(
        "workspace",
        CreateSubagentRequest(
            name="doc-writer",
            title="文档助手",
            role="技术文档整理",
            description="根据源码自动梳理 README 与接口文档",
            readonly=False,
            enabled=True,
            instructions="你是严谨的技术文档工程师。",
        ),
    )
    assert created.name == "doc-writer"
    assert created.scope == "workspace"
    assert "技术文档工程师" in created.instructions

    # 更新描述、只读状态与启停开关
    updated = service.update_subagent(
        "workspace",
        "doc-writer",
        UpdateSubagentRequest(
            description="更新后的文档说明",
            readonly=True,
            enabled=False,
            instructions="仅读取源码并输出 Markdown 草稿。",
        ),
    )
    assert updated.readonly is True
    assert updated.enabled is False
    assert updated.description == "更新后的文档说明"

    # 删除自定义 Subagent
    service.delete_subagent("workspace", "doc-writer")
    with pytest.raises(SubagentError):
        service.get_subagent("workspace", "doc-writer")


def test_subagent_name_blocks_path_traversal(tmp_path: Path) -> None:
    """非法 Subagent 名称必须被路径校验拦截。"""
    service = SubagentService(global_dir=tmp_path / "g", workspace_dir=tmp_path / "w")
    with pytest.raises(SubagentError):
        service.get_subagent("global", "../evil")
