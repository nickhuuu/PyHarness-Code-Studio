"""演示工作区文件树浏览与只读预览服务。

严格限定所有读取操作位于配置的演示目录（demo-workspace）内部，
为前端提供实时文件树与源码只读预览能力。
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.schemas import WorkspaceFileContent, WorkspaceNode, WorkspacePreset

# 浏览目录树时默认跳过的缓存与构建目录
_IGNORED_NAMES = {
    ".git",
    ".pydantic-ai-harness",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
}

_LANGUAGE_BY_EXT = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".vue": "html",
    ".json": "json",
    ".md": "markdown",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".toml": "ini",
    ".css": "css",
    ".html": "html",
    ".sh": "bash",
    ".ps1": "powershell",
    ".sql": "sql",
    ".txt": "plaintext",
}

# 单文件只读预览大小上限（256 KB）
_MAX_PREVIEW_BYTES = 256 * 1024


class WorkspaceError(ValueError):
    """工作区路径越界、切换或文件读取失败错误。"""


@dataclass(frozen=True)
class PresetSpec:
    """内置演示工作区规格定义。"""

    id: str
    name: str
    path: Path
    description: str
    resettable: bool = True


class WorkspaceService:
    """面向演示工作区的安全文件浏览、动态切换与一键重置服务。"""

    def __init__(
        self,
        workspace_root: Path,
        *,
        project_root: Path | None = None,
        presets: list[PresetSpec] | None = None,
    ) -> None:
        self._root = workspace_root.resolve()
        self._project_root = project_root.resolve() if project_root else None
        self._presets: list[PresetSpec] = presets or []

    @property
    def root(self) -> Path:
        """返回规范化后的当前活跃工作区根目录。"""
        return self._root

    def list_presets(self) -> list[WorkspacePreset]:
        """返回所有预置工作区列表并标出当前激活项。"""
        items: list[WorkspacePreset] = []
        for spec in self._presets:
            resolved = spec.path.resolve()
            if not resolved.is_dir():
                continue
            items.append(
                WorkspacePreset(
                    id=spec.id,
                    name=spec.name,
                    path=str(resolved),
                    description=spec.description,
                    resettable=spec.resettable,
                    active=resolved == self._root,
                )
            )
        return items

    def is_resettable(self) -> bool:
        """判断当前活跃工作区是否为支持一键重置的内置演示目录。"""
        for spec in self._presets:
            if spec.resettable and spec.path.resolve() == self._root:
                return True
        return False

    def switch_workspace(
        self,
        *,
        preset_id: str | None = None,
        custom_path: str | None = None,
    ) -> Path:
        """动态切换当前活跃工作区，校验目标目录真实存在。"""
        target: Path | None = None
        if preset_id:
            for spec in self._presets:
                if spec.id == preset_id:
                    target = spec.path.resolve()
                    break
            if target is None:
                raise WorkspaceError(f"未找到预置工作区：{preset_id}")
        elif custom_path and custom_path.strip():
            raw = Path(custom_path.strip()).expanduser()
            if not raw.is_absolute() and self._project_root is not None:
                target = (self._project_root / raw).resolve()
            else:
                target = raw.resolve()
        else:
            raise WorkspaceError("请提供预置工作区 ID 或有效的本地目录路径")

        if not target.exists() or not target.is_dir():
            raise WorkspaceError(f"目标工作区目录不存在：{target}")

        self._root = target
        return self._root

    def reset_current_demo(self) -> None:
        """将当前内置演示工作区还原至 Git 初始演示状态（不影响其他目录）。"""
        if not self.is_resettable() or self._project_root is None:
            raise WorkspaceError("仅内置演示工作区支持一键重置，自定义目录不会自动还原")

        rel = str(self._root.relative_to(self._project_root)).replace("\\", "/")
        checkout = subprocess.run(
            ["git", "checkout", "--", rel],
            cwd=str(self._project_root),
            capture_output=True,
            text=True,
        )
        if checkout.returncode != 0:
            raise WorkspaceError(f"重置演示目录失败：{checkout.stderr.strip()}")
        # 清理演示目录内代理产生的未追踪临时文件
        subprocess.run(
            ["git", "clean", "-fd", "--", rel],
            cwd=str(self._project_root),
            capture_output=True,
            text=True,
        )

    def resolve_safe_path(self, relative_path: str) -> Path:
        """将相对路径解析到工作区内部，拦截任何目录穿越企图。"""
        cleaned = relative_path.strip().lstrip("/\\")
        candidate = (self._root / cleaned).resolve()
        try:
            candidate.relative_to(self._root)
        except ValueError as exc:
            raise WorkspaceError("路径超出演示工作区允许范围") from exc
        return candidate

    def list_tree(self, max_depth: int = 5) -> list[WorkspaceNode]:
        """递归构建演示工作区目录树。"""
        if not self._root.exists():
            return []
        return self._walk(self._root, depth=0, max_depth=max_depth)

    def _walk(self, current: Path, depth: int, max_depth: int) -> list[WorkspaceNode]:
        """内部递归扫描实现：目录优先，其次按名称排序。"""
        if depth > max_depth:
            return []

        nodes: list[WorkspaceNode] = []
        entries = sorted(
            current.iterdir(),
            key=lambda p: (not p.is_dir(), p.name.lower()),
        )
        for entry in entries:
            if entry.name in _IGNORED_NAMES:
                continue
            rel_path = str(entry.relative_to(self._root)).replace("\\", "/")
            if entry.is_dir():
                children = self._walk(entry, depth + 1, max_depth)
                nodes.append(
                    WorkspaceNode(
                        name=entry.name,
                        path=rel_path,
                        kind="directory",
                        children=children,
                    )
                )
            elif entry.is_file():
                nodes.append(
                    WorkspaceNode(
                        name=entry.name,
                        path=rel_path,
                        kind="file",
                        size=entry.stat().st_size,
                    )
                )
        return nodes

    def read_file(self, relative_path: str) -> WorkspaceFileContent:
        """安全读取演示工作区内的文本文件内容。"""
        target = self.resolve_safe_path(relative_path)
        if not target.is_file():
            raise WorkspaceError(f"文件不存在：{relative_path}")

        size = target.stat().st_size
        if size > _MAX_PREVIEW_BYTES:
            raise WorkspaceError(f"文件体积过大（{size} 字节），超出预览限制")

        try:
            content = target.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            raise WorkspaceError("该文件不是 UTF-8 文本文件，暂不支持预览") from exc

        rel_path = str(target.relative_to(self._root)).replace("\\", "/")
        language = _LANGUAGE_BY_EXT.get(target.suffix.lower(), "plaintext")
        return WorkspaceFileContent(
            path=rel_path,
            name=target.name,
            content=content,
            size=size,
            language=language,
        )
