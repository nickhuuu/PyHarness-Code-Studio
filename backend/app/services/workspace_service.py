"""演示工作区文件树浏览与只读预览服务。

严格限定所有读取操作位于配置的演示目录（demo-workspace）内部，
为前端提供实时文件树与源码只读预览能力。
"""

from __future__ import annotations

from pathlib import Path

from app.schemas import WorkspaceFileContent, WorkspaceNode

# 浏览目录树时默认跳过的缓存与构建目录
_IGNORED_NAMES = {
    ".git",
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
    """工作区路径越界或文件读取失败错误。"""


class WorkspaceService:
    """面向演示工作区的安全文件浏览服务。"""

    def __init__(self, workspace_root: Path) -> None:
        self._root = workspace_root.resolve()

    @property
    def root(self) -> Path:
        """返回规范化后的工作区根目录。"""
        return self._root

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
