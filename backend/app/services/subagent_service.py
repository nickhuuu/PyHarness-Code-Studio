"""可配置 Subagent 资产管理服务。

使用与 Pydantic AI Harness `agent_folders` 同构的 Markdown + YAML Frontmatter 格式
存储全球与工作区级 Subagent 定义（`agents/*.md` 与 `<workspace>/.agents/agents/*.md`），
同时支持内置 `self` 自委派能力的启停管理。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml

from app.schemas import CreateSubagentRequest, SubagentDescriptor, UpdateSubagentRequest

_NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-_]{0,47}$")
_FRONTMATTER_PATTERN = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n(.*))?\Z", re.DOTALL)

EditableSubagentScope = Literal["global", "workspace"]


class SubagentError(ValueError):
    """Subagent 读取、写入、校验或路径越界错误。"""


class SubagentService:
    """管理全局、工作区与内置 self Subagent 定义。"""

    def __init__(self, global_dir: Path, workspace_dir: Path) -> None:
        self._global_dir = global_dir.resolve()
        self._workspace_dir = workspace_dir.resolve()
        # 内置 self 自委派默认开启，可通过前端开关动态调整
        self._self_enabled = True

    @property
    def self_enabled(self) -> bool:
        """返回内置 self 子助手是否启用。"""
        return self._self_enabled

    def set_workspace_dir(self, workspace_agents_dir: Path) -> None:
        """切换活跃工作区时同步更新工作区 Subagent 目录。"""
        self._workspace_dir = workspace_agents_dir.resolve()

    def _scope_root(self, scope: EditableSubagentScope) -> Path:
        if scope == "global":
            return self._global_dir
        if scope == "workspace":
            return self._workspace_dir
        raise SubagentError(f"不支持的 Subagent 来源：{scope}")

    def _resolve_file(self, scope: EditableSubagentScope, name: str) -> Path:
        if name == "self" or not _NAME_PATTERN.match(name):
            raise SubagentError(
                "Subagent 名称非法（仅允许小写字母、数字、短横线、下划线，且不能为 self）"
            )
        root = self._scope_root(scope)
        target = (root / f"{name}.md").resolve()
        if target.parent != root:
            raise SubagentError("检测到非法路径穿越，已拒绝访问")
        return target

    def _parse_file(
        self,
        scope: EditableSubagentScope,
        file_path: Path,
        overridden: bool = False,
    ) -> SubagentDescriptor | None:
        if not file_path.is_file():
            return None
        raw = file_path.read_text(encoding="utf-8")
        match = _FRONTMATTER_PATTERN.match(raw)
        if not match:
            return None

        try:
            meta = yaml.safe_load(match.group(1)) or {}
        except yaml.YAMLError:
            return None
        if not isinstance(meta, dict):
            return None

        slug = file_path.stem
        body = (match.group(2) or "").strip()
        return SubagentDescriptor(
            name=str(meta.get("name") or slug).strip(),
            title=str(meta.get("title") or slug).strip(),
            role=str(meta.get("role") or "专项协作子助手").strip(),
            description=str(meta.get("description") or "").strip(),
            readonly=bool(meta.get("readonly", True)),
            enabled=bool(meta.get("enabled", True)),
            scope=scope,
            instructions=body,
            file_path=str(file_path),
            overridden_by_workspace=overridden,
        )

    def _serialize_markdown(self, item: SubagentDescriptor) -> str:
        tools_str = (
            "read_file, list_directory, search_files, find_files, file_info"
            if item.readonly
            else "read_file, list_directory, search_files, edit_file, write_file, run_command"
        )
        frontmatter = yaml.safe_dump(
            {
                "name": item.name,
                "title": item.title,
                "role": item.role,
                "description": item.description,
                "readonly": item.readonly,
                "enabled": item.enabled,
                "tools": tools_str,
            },
            allow_unicode=True,
            sort_keys=False,
        ).strip()
        return f"---\n{frontmatter}\n---\n\n{item.instructions.strip()}\n"

    def _scan_scope(self, scope: EditableSubagentScope) -> list[SubagentDescriptor]:
        root = self._scope_root(scope)
        if not root.exists():
            return []
        results: list[SubagentDescriptor] = []
        for path in sorted(root.glob("*.md"), key=lambda p: p.stem.lower()):
            parsed = self._parse_file(scope, path)
            if parsed is not None:
                results.append(parsed)
        return results

    def _builtin_self(self) -> SubagentDescriptor:
        return SubagentDescriptor(
            name="self",
            title="编程子助手",
            role="独立上下文编程委派",
            description="以独立上下文窗口执行自包含编程子任务，完整继承当前执行模式与审批权限边界。",
            readonly=False,
            enabled=self._self_enabled,
            scope="builtin",
            instructions="复用主 Agent 的完整 Coder 能力与审批权限边界执行独立子任务。",
            file_path=None,
        )

    def list_subagents(self) -> list[SubagentDescriptor]:
        """列出全部工作区、全局及内置 self Subagent 定义。"""
        ws_items = self._scan_scope("workspace")
        gl_items = self._scan_scope("global")
        ws_names = {item.name.lower() for item in ws_items}

        combined: list[SubagentDescriptor] = list(ws_items)
        for item in gl_items:
            if item.name.lower() in ws_names:
                item.overridden_by_workspace = True
            combined.append(item)
        combined.append(self._builtin_self())
        return combined

    def get_active_definitions(self) -> tuple[list[SubagentDescriptor], bool]:
        """返回供 AgentFactory 装配的有效 Subagent 列表（去重且仅含启用项）及 self 开关。"""
        active_by_name: dict[str, SubagentDescriptor] = {}
        # 先加载全局，再用工作区同名覆盖
        for item in self._scan_scope("global"):
            active_by_name[item.name.lower()] = item
        for item in self._scan_scope("workspace"):
            active_by_name[item.name.lower()] = item
        enabled_list = [item for item in active_by_name.values() if item.enabled]
        return enabled_list, self._self_enabled

    def get_subagent(self, scope: str, name: str) -> SubagentDescriptor:
        if scope == "builtin" and name == "self":
            return self._builtin_self()
        if scope not in ("global", "workspace"):
            raise SubagentError(f"不支持的 Subagent 来源：{scope}")
        target = self._resolve_file(scope, name)  # type: ignore[arg-type]
        parsed = self._parse_file(scope, target)  # type: ignore[arg-type]
        if parsed is None:
            raise SubagentError(f"未找到 Subagent：{scope}/{name}")
        return parsed

    def create_subagent(
        self,
        scope: EditableSubagentScope,
        payload: CreateSubagentRequest,
    ) -> SubagentDescriptor:
        target = self._resolve_file(scope, payload.name)
        if target.exists():
            raise SubagentError(f"Subagent 已存在：{scope}/{payload.name}")
        descriptor = SubagentDescriptor(
            name=payload.name,
            title=payload.title.strip(),
            role=payload.role.strip(),
            description=payload.description.strip(),
            readonly=payload.readonly,
            enabled=payload.enabled,
            scope=scope,
            instructions=payload.instructions.strip(),
            file_path=str(target),
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self._serialize_markdown(descriptor), encoding="utf-8")
        return self.get_subagent(scope, payload.name)

    def update_subagent(
        self,
        scope: str,
        name: str,
        payload: UpdateSubagentRequest,
    ) -> SubagentDescriptor:
        if scope == "builtin" and name == "self":
            if payload.enabled is not None:
                self._self_enabled = payload.enabled
            return self._builtin_self()
        if scope not in ("global", "workspace"):
            raise SubagentError(f"不支持的 Subagent 来源：{scope}")

        current = self.get_subagent(scope, name)
        updated = current.model_copy(
            update={
                "title": payload.title.strip() if payload.title is not None else current.title,
                "role": payload.role.strip() if payload.role is not None else current.role,
                "description": (
                    payload.description.strip()
                    if payload.description is not None
                    else current.description
                ),
                "readonly": payload.readonly if payload.readonly is not None else current.readonly,
                "enabled": payload.enabled if payload.enabled is not None else current.enabled,
                "instructions": (
                    payload.instructions.strip()
                    if payload.instructions is not None
                    else current.instructions
                ),
            }
        )
        target = self._resolve_file(scope, name)  # type: ignore[arg-type]
        target.write_text(self._serialize_markdown(updated), encoding="utf-8")
        return self.get_subagent(scope, name)

    def delete_subagent(self, scope: EditableSubagentScope, name: str) -> None:
        target = self._resolve_file(scope, name)
        if not target.is_file():
            raise SubagentError(f"待删除的 Subagent 不存在：{scope}/{name}")
        target.unlink()
