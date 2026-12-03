"""全局与工作区 Skills 管理服务。

负责按来源（global / workspace）扫描、解析、预览、创建、编辑与删除
符合 Pydantic AI Harness 规范的 `SKILL.md` 文件。
"""

from __future__ import annotations

import re
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from app.config import SkillScope
from app.schemas import CreateSkillRequest, SkillDetail, SkillFileContent, SkillItem

# 仅允许安全的小写字母、数字、短横线与下划线作为 Skill 目录标识
_SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-_]{0,63}$")
_FRONTMATTER_PATTERN = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n(.*))?\Z", re.DOTALL)

_FILE_LANG_MAP = {
    ".py": "python",
    ".md": "markdown",
    ".sh": "bash",
    ".ps1": "powershell",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".ts": "typescript",
    ".js": "javascript",
    ".txt": "plaintext",
}


class SkillError(ValueError):
    """Skill 读写、校验或路径越界错误。"""


def parse_skill_markdown(raw_content: str) -> tuple[dict[str, Any], str]:
    """解析并校验 SKILL.md 的 YAML Frontmatter 与 Markdown 正文。"""
    match = _FRONTMATTER_PATTERN.match(raw_content)
    if not match:
        raise SkillError("SKILL.md 必须以标准 YAML Frontmatter（--- ... ---）开头")

    yaml_text, body = match.group(1), (match.group(2) or "")
    try:
        frontmatter = yaml.safe_load(yaml_text)
    except yaml.YAMLError as exc:
        raise SkillError(f"YAML Frontmatter 语法错误：{exc}") from exc

    if not isinstance(frontmatter, dict):
        raise SkillError("YAML Frontmatter 必须为键值对对象")

    name = str(frontmatter.get("name", "")).strip()
    description = str(frontmatter.get("description", "")).strip()
    if not name or not description:
        raise SkillError("YAML Frontmatter 必须同时包含非空的 name 与 description 字段")

    return frontmatter, body.strip()


class SkillService:
    """管理全局目录与当前 Workspace 目录下的 Skills。"""

    def __init__(self, global_dir: Path, workspace_dir: Path) -> None:
        self._global_dir = global_dir.resolve()
        self._workspace_dir = workspace_dir.resolve()

    def set_workspace_dir(self, workspace_skills_dir: Path) -> None:
        """动态切换工作区时同步更新工作区 Skills 根目录。"""
        self._workspace_dir = workspace_skills_dir.resolve()

    def _scope_root(self, scope: SkillScope) -> Path:
        """根据来源范围返回对应 Skill 根目录。"""
        if scope == "global":
            return self._global_dir
        if scope == "workspace":
            return self._workspace_dir
        raise SkillError(f"不支持的 Skill 来源：{scope}")

    def _resolve_skill_dir(self, scope: SkillScope, slug: str) -> Path:
        """校验 slug 合法性并防止路径穿越，返回目标 Skill 目录路径。"""
        if not _SLUG_PATTERN.match(slug):
            raise SkillError("Skill 标识仅支持小写字母、数字、短横线与下划线")
        root = self._scope_root(scope)
        target = (root / slug).resolve()
        if target.parent != root:
            raise SkillError("检测到非法路径穿越，已拒绝访问")
        return target

    def _read_skill_record(
        self,
        scope: SkillScope,
        skill_dir: Path,
        overridden: bool = False,
    ) -> SkillDetail | None:
        """读取单个 Skill 目录中的 SKILL.md 并构建完整详情对象。"""
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.is_file():
            return None

        raw_content = skill_file.read_text(encoding="utf-8")
        try:
            frontmatter, body = parse_skill_markdown(raw_content)
        except SkillError:
            # 列表扫描时对损坏文件做容错展示，便于用户通过前端编辑器修复
            frontmatter = {
                "name": skill_dir.name,
                "description": "（Frontmatter 格式异常，请编辑修复）",
            }
            body = raw_content

        stat = skill_file.stat()
        updated_at = datetime.fromtimestamp(stat.st_mtime, tz=UTC)
        preview_lines = [line.strip() for line in body.splitlines() if line.strip()]
        preview = " ".join(preview_lines)[:160]

        extra_files = sorted(
            str(p.relative_to(skill_dir)).replace("\\", "/")
            for p in skill_dir.rglob("*")
            if p.is_file() and p.name != "SKILL.md"
        )

        root = self._scope_root(scope)
        relative_path = str(skill_file.relative_to(root)).replace("\\", "/")

        return SkillDetail(
            slug=skill_dir.name,
            name=str(frontmatter.get("name", skill_dir.name)).strip(),
            description=str(frontmatter.get("description", "")).strip(),
            scope=scope,
            file_path=str(skill_file),
            relative_path=relative_path,
            overridden_by_workspace=overridden,
            preview=preview,
            extra_files_count=len(extra_files),
            updated_at=updated_at,
            raw_content=raw_content,
            body=body,
            frontmatter=frontmatter,
            extra_files=extra_files,
        )

    def _scan_scope(self, scope: SkillScope) -> list[SkillDetail]:
        """扫描指定来源目录下的所有直接子 Skill 目录。"""
        root = self._scope_root(scope)
        if not root.exists():
            return []

        results: list[SkillDetail] = []
        for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
            if not entry.is_dir():
                continue
            detail = self._read_skill_record(scope, entry)
            if detail is not None:
                results.append(detail)
        return results

    def list_skills(self) -> list[SkillItem]:
        """按来源列出全部 Skills，并标记被 Workspace 同名覆盖的全局项。"""
        workspace_skills = self._scan_scope("workspace")
        global_skills = self._scan_scope("global")

        workspace_names = {item.name.lower() for item in workspace_skills}
        items: list[SkillItem] = []

        for detail in workspace_skills:
            items.append(SkillItem.model_validate(detail.model_dump()))

        for detail in global_skills:
            is_overridden = detail.name.lower() in workspace_names
            data = detail.model_dump()
            data["overridden_by_workspace"] = is_overridden
            items.append(SkillItem.model_validate(data))

        return items

    def get_skill(self, scope: SkillScope, slug: str) -> SkillDetail:
        """读取指定来源与标识的 Skill 完整详情。"""
        skill_dir = self._resolve_skill_dir(scope, slug)
        detail = self._read_skill_record(scope, skill_dir)
        if detail is None:
            raise SkillError(f"未找到 Skill：{scope}/{slug}")

        if scope == "global":
            workspace_names = {item.name.lower() for item in self._scan_scope("workspace")}
            detail.overridden_by_workspace = detail.name.lower() in workspace_names
        return detail

    def create_skill(self, scope: SkillScope, payload: CreateSkillRequest) -> SkillDetail:
        """在指定来源目录下创建新的 SKILL.md 文件。"""
        skill_dir = self._resolve_skill_dir(scope, payload.slug)
        skill_file = skill_dir / "SKILL.md"
        if skill_file.exists():
            raise SkillError(f"Skill 已存在：{scope}/{payload.slug}")

        frontmatter_yaml = yaml.safe_dump(
            {"name": payload.name.strip(), "description": payload.description.strip()},
            allow_unicode=True,
            sort_keys=False,
        ).strip()
        raw_content = f"---\n{frontmatter_yaml}\n---\n\n{payload.body.strip()}\n"
        # 创建前复用解析校验，确保落盘内容完全符合规范
        parse_skill_markdown(raw_content)

        skill_dir.mkdir(parents=True, exist_ok=True)
        skill_file.write_text(raw_content, encoding="utf-8")
        return self.get_skill(scope, payload.slug)

    def update_skill(self, scope: SkillScope, slug: str, raw_content: str) -> SkillDetail:
        """校验并更新已有 SKILL.md 的完整内容。"""
        skill_dir = self._resolve_skill_dir(scope, slug)
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.is_file():
            raise SkillError(f"待更新的 Skill 不存在：{scope}/{slug}")

        # 保存前强制校验 Frontmatter，防止非法格式导致 Agent 加载失败
        parse_skill_markdown(raw_content)
        normalized = raw_content if raw_content.endswith("\n") else f"{raw_content}\n"
        skill_file.write_text(normalized, encoding="utf-8")
        return self.get_skill(scope, slug)

    def delete_skill(self, scope: SkillScope, slug: str) -> None:
        """删除指定 Skill 目录及其内容。"""
        skill_dir = self._resolve_skill_dir(scope, slug)
        if not skill_dir.exists():
            raise SkillError(f"待删除的 Skill 不存在：{scope}/{slug}")
        shutil.rmtree(skill_dir)

    def _resolve_extra_file(self, scope: SkillScope, slug: str, relative_path: str) -> Path:
        """解析 Skill 附属文件相对路径，严格防止路径穿越与误覆盖 SKILL.md。"""
        skill_dir = self._resolve_skill_dir(scope, slug)
        if not (skill_dir / "SKILL.md").is_file():
            raise SkillError(f"未找到 Skill：{scope}/{slug}")

        cleaned = relative_path.strip().replace("\\", "/").lstrip("/")
        if not cleaned or cleaned.upper() == "SKILL.MD":
            raise SkillError("附属文件路径非法（请使用主编辑接口修改 SKILL.md）")

        target = (skill_dir / cleaned).resolve()
        try:
            target.relative_to(skill_dir)
        except ValueError as exc:
            raise SkillError("检测到非法路径穿越，已拒绝访问附属文件") from exc
        return target

    def read_skill_file(
        self,
        scope: SkillScope,
        slug: str,
        relative_path: str,
    ) -> SkillFileContent:
        """读取 Skill 附属脚本或参考模板文件内容。"""
        skill_dir = self._resolve_skill_dir(scope, slug)
        target = self._resolve_extra_file(scope, slug, relative_path)
        if not target.is_file():
            raise SkillError(f"附属文件不存在：{relative_path}")
        try:
            content = target.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise SkillError("附属文件不是有效的 UTF-8 文本") from exc
        rel = str(target.relative_to(skill_dir)).replace("\\", "/")
        return SkillFileContent(
            relative_path=rel,
            content=content,
            language=_FILE_LANG_MAP.get(target.suffix.lower(), "plaintext"),
            size=target.stat().st_size,
        )

    def save_skill_file(
        self,
        scope: SkillScope,
        slug: str,
        relative_path: str,
        content: str,
    ) -> SkillFileContent:
        """新建或更新 Skill 附属脚本/参考文件。"""
        target = self._resolve_extra_file(scope, slug, relative_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        normalized = content if (not content or content.endswith("\n")) else f"{content}\n"
        target.write_text(normalized, encoding="utf-8")
        return self.read_skill_file(scope, slug, relative_path)

    def delete_skill_file(self, scope: SkillScope, slug: str, relative_path: str) -> None:
        """删除指定的 Skill 附属文件（禁止删除主 SKILL.md）。"""
        target = self._resolve_extra_file(scope, slug, relative_path)
        if not target.is_file():
            raise SkillError(f"待删除的附属文件不存在：{relative_path}")
        target.unlink()
