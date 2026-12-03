"""Skill 管理服务单元测试（TDD 先行）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.schemas import CreateSkillRequest
from app.services.skill_service import SkillError, SkillService


def _seed_skill(root: Path, slug: str, name: str, desc: str, body: str) -> Path:
    """测试辅助函数：快速写入一个标准 SKILL.md 文件。"""
    skill_dir = root / slug
    skill_dir.mkdir(parents=True, exist_ok=True)
    file_path = skill_dir / "SKILL.md"
    file_path.write_text(
        f"---\nname: {name}\ndescription: {desc}\n---\n\n{body}\n",
        encoding="utf-8",
    )
    return file_path


def test_list_skills_groups_global_and_workspace_and_marks_override(tmp_path: Path) -> None:
    """应同时列出全局与工作区 Skills，并准确标记被工作区同名的全局覆盖状态。"""
    global_dir = tmp_path / "global_skills"
    workspace_dir = tmp_path / "workspace_skills"

    _seed_skill(global_dir, "code-review", "code-review", "全局审查指南", "# 全局正文")
    _seed_skill(global_dir, "refactor", "refactor", "全局重构指南", "# 重构正文")
    _seed_skill(workspace_dir, "code-review", "code-review", "工作区定制审查", "# 定制正文")

    service = SkillService(global_dir=global_dir, workspace_dir=workspace_dir)
    items = service.list_skills()

    assert len(items) == 3

    global_review = next(i for i in items if i.scope == "global" and i.slug == "code-review")
    workspace_review = next(i for i in items if i.scope == "workspace" and i.slug == "code-review")
    global_refactor = next(i for i in items if i.scope == "global" and i.slug == "refactor")

    assert global_review.overridden_by_workspace is True
    assert workspace_review.overridden_by_workspace is False
    assert global_refactor.overridden_by_workspace is False


def test_get_create_update_and_delete_skill_lifecycle(tmp_path: Path) -> None:
    """应完整支持 Skill 的创建、读取详情、编辑保存与删除生命周期。"""
    service = SkillService(
        global_dir=tmp_path / "global_skills",
        workspace_dir=tmp_path / "workspace_skills",
    )

    created = service.create_skill(
        "workspace",
        CreateSkillRequest(
            slug="api-design",
            name="api-design",
            description="REST API 设计规范",
            body="# REST 约定\n\n使用语义化状态码。",
        ),
    )
    assert created.slug == "api-design"
    assert created.scope == "workspace"
    assert "使用语义化状态码" in created.body

    updated_raw = (
        "---\n"
        "name: api-design\n"
        "description: 更新后的 REST API 规范\n"
        "---\n\n"
        "# 更新后的正文\n"
    )
    updated = service.update_skill("workspace", "api-design", updated_raw)
    assert updated.description == "更新后的 REST API 规范"
    assert "更新后的正文" in updated.body

    fetched = service.get_skill("workspace", "api-design")
    assert fetched.raw_content == updated_raw

    service.delete_skill("workspace", "api-design")
    with pytest.raises(SkillError):
        service.get_skill("workspace", "api-design")


def test_update_skill_rejects_invalid_frontmatter(tmp_path: Path) -> None:
    """缺少合法 YAML Frontmatter 或 name/description 字段时应拒绝保存。"""
    service = SkillService(
        global_dir=tmp_path / "global_skills",
        workspace_dir=tmp_path / "workspace_skills",
    )
    _seed_skill(tmp_path / "global_skills", "demo", "demo", "示例描述", "# 正文")

    with pytest.raises(SkillError):
        service.update_skill("global", "demo", "# 没有 Frontmatter 的非法内容")

    with pytest.raises(SkillError):
        service.update_skill("global", "demo", "---\nname: demo\n---\n# 缺少 description")


def test_skill_slug_prevents_path_traversal(tmp_path: Path) -> None:
    """非法 slug（包含路径穿越字符）应被安全拦截。"""
    service = SkillService(
        global_dir=tmp_path / "global_skills",
        workspace_dir=tmp_path / "workspace_skills",
    )
    with pytest.raises(SkillError):
        service.get_skill("global", "../secret")


def test_skill_bundled_extra_files_crud_and_path_safety(tmp_path: Path) -> None:
    """应支持读写与删除 Skill 附属脚本/参考文件，并拦截路径穿越与删除 SKILL.md。"""
    global_dir = tmp_path / "global_skills"
    _seed_skill(global_dir, "code-review", "code-review", "代码审查技能包", "# 指南")

    service = SkillService(global_dir=global_dir, workspace_dir=tmp_path / "ws_skills")

    saved = service.save_skill_file(
        "global",
        "code-review",
        "scripts/audit.py",
        "print('audit ok')\n",
    )
    assert saved.relative_path == "scripts/audit.py"
    assert saved.language == "python"

    detail = service.get_skill("global", "code-review")
    assert "scripts/audit.py" in detail.extra_files
    assert detail.extra_files_count == 1

    fetched = service.read_skill_file("global", "code-review", "scripts/audit.py")
    assert "audit ok" in fetched.content

    # 路径穿越与误删 SKILL.md 必须被拦截
    with pytest.raises(SkillError):
        service.read_skill_file("global", "code-review", "../../secret.txt")
    with pytest.raises(SkillError):
        service.delete_skill_file("global", "code-review", "SKILL.md")

    service.delete_skill_file("global", "code-review", "scripts/audit.py")
    assert service.get_skill("global", "code-review").extra_files == []
