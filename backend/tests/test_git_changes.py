"""Git 变更总览与安全回滚服务单元测试（TDD 先行）。

在独立临时 Git 仓库中验证：
1. 列出 Agent 修改、新增文件及 +/- 行数统计与文件级 Unified Diff；
2. 安全回滚 Agent 修改的干净文件（通过 git checkout）及新增未追踪文件；
3. 当文件在 Agent 运行前已有用户未提交修改时，回滚仅恢复到 Agent 运行前快照，
   绝不覆盖用户原有的未提交修改；
4. 仅由用户自行修改、Agent 未触碰的文件受保护，不会被批量回滚误删。
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from app.services.git_change_service import GitChangeError, GitChangeService


def _git(cwd: Path, *args: str) -> None:
    """在测试临时目录执行 Git 命令。"""
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"git {args} failed: {proc.stderr}"


def _init_git_repo_with_workspace(tmp_path: Path) -> tuple[Path, Path]:
    """初始化包含演示工作区的临时 Git 仓库。"""
    repo = tmp_path / "repo"
    ws = repo / "demo-workspace"
    ws.mkdir(parents=True)
    (ws / "calc.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")
    (ws / "notes.txt").write_text("line1\n", encoding="utf-8")

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "tester")
    _git(repo, "config", "user.email", "tester@example.com")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init")
    return repo, ws


def test_list_changes_diff_and_revert_agent_modified_and_added_files(tmp_path: Path) -> None:
    """应准确识别 Agent 修改与新增的文件，提供 Diff 预览，并支持安全回滚。"""
    repo, ws = _init_git_repo_with_workspace(tmp_path)
    service = GitChangeService(workspace_root=ws, repo_root=repo)

    # 模拟 Agent 运行前拍快照，随后 Agent 修改 calc.py 并新建 helper.py
    service.capture_pre_run_snapshot()
    (ws / "calc.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (ws / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")
    service.record_agent_touch("calc.py")
    service.record_agent_touch("helper.py")

    changes = service.list_changes()
    by_path = {c.path: c for c in changes}
    assert "calc.py" in by_path
    assert by_path["calc.py"].status == "modified"
    assert by_path["calc.py"].agent_modified is True
    assert by_path["calc.py"].additions == 1
    assert by_path["calc.py"].deletions == 1

    assert "helper.py" in by_path
    assert by_path["helper.py"].status == "untracked"
    assert by_path["helper.py"].agent_modified is True

    diff_text = service.get_file_diff("calc.py")
    assert "+    return a + b" in diff_text

    untracked_diff = service.get_file_diff("helper.py")
    assert "+VALUE = 1" in untracked_diff

    # 回滚本次 Agent 变更：calc.py 恢复初始内容，helper.py 被清理
    reverted = service.revert_agent_changes()
    assert set(reverted) == {"calc.py", "helper.py"}
    assert "return a - b" in (ws / "calc.py").read_text(encoding="utf-8")
    assert not (ws / "helper.py").exists()
    assert service.list_changes() == []


def test_revert_preserves_pre_existing_user_uncommitted_edits(tmp_path: Path) -> None:
    """回滚时必须保护用户原有的未提交修改，绝不能用 git checkout 粗暴覆盖。"""
    repo, ws = _init_git_repo_with_workspace(tmp_path)
    service = GitChangeService(workspace_root=ws, repo_root=repo)

    # 1. Agent 运行前，用户自己先修改了 calc.py 和 notes.txt（未提交）
    user_calc = "def add(a, b):\n    # 用户未提交注释\n    return a - b\n"
    user_notes = "line1\n用户私有草稿\n"
    (ws / "calc.py").write_text(user_calc, encoding="utf-8")
    (ws / "notes.txt").write_text(user_notes, encoding="utf-8")

    # 2. Agent 运行前采集基线快照，随后 Agent 在 calc.py 上继续修改（未动 notes.txt）
    service.capture_pre_run_snapshot()
    (ws / "calc.py").write_text(
        "def add(a, b):\n    # 用户未提交注释\n    return a + b\n",
        encoding="utf-8",
    )
    service.record_agent_touch("calc.py")

    changes = {c.path: c for c in service.list_changes()}
    assert changes["calc.py"].agent_modified is True
    assert changes["calc.py"].had_user_edits_before_agent is True
    assert changes["notes.txt"].agent_modified is False
    assert changes["notes.txt"].safe_to_revert is False

    # 3. 批量回滚 Agent 变更：calc.py 必须精准还原到用户修改后的快照，notes.txt 完全不受影响
    reverted = service.revert_agent_changes()
    assert reverted == ["calc.py"]
    assert (ws / "calc.py").read_text(encoding="utf-8") == user_calc
    assert (ws / "notes.txt").read_text(encoding="utf-8") == user_notes

    # 4. 尝试单独回滚仅含用户本地修改的文件应被安全拦截
    with pytest.raises(GitChangeError):
        service.revert_file("notes.txt")
