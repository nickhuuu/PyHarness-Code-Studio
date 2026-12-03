"""工作区 Git 变更总览、文件级 Diff 与安全回滚服务。

复用底层 Git 能力实现“审批前预览 → 执行后总览 → 安全回滚”的完整闭环：
1. 每次 Agent 运行前采集工作区基线快照，记录哪些文件在 Agent 介入前已存在用户未提交修改；
2. 回滚时严格保护用户原有未提交修改：
   - 若文件原本干净、由 Agent 修改：执行 `git checkout -- <file>`（新增文件则删除）；
   - 若文件在 Agent 介入前已有用户未提交修改：精准还原至 Agent 运行前的快照内容，
     绝不执行会抹掉用户原修改的 `git checkout`；
   - 若文件仅由用户本地修改、Agent 从未触碰：禁止误回滚并明确报错拦截。
"""

from __future__ import annotations

import difflib
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from app.schemas import GitFileChangeItem, GitFileDiffResponse

ChangeStatus = Literal["modified", "added", "deleted", "untracked"]

_IGNORED_PREFIXES = (".pydantic-ai-harness/", "__pycache__/", ".pytest_cache/")


class GitChangeError(ValueError):
    """Git 变更读取或安全回滚失败错误。"""


@dataclass
class _WorkspaceBaseline:
    """单个工作区在当前会话周期内记录的 Agent 触碰与基线快照。"""

    # Agent 首次触碰某文件前，该文件是否已有用户未提交修改及其精确快照文本（None 表示原本不存在）
    pre_agent_snapshots: dict[str, str | None] = field(default_factory=dict)
    pre_agent_dirty_files: set[str] = field(default_factory=set)
    # 当前这一轮运行前工作区文件指纹，用于捕捉通过 shell 命令产生的改动
    last_run_fingerprints: dict[str, tuple[int, int]] = field(default_factory=dict)
    agent_touched: set[str] = field(default_factory=set)


class GitChangeService:
    """面向活跃工作区的 Git 变更追踪与安全回滚服务。"""

    def __init__(self, workspace_root: Path, repo_root: Path | None = None) -> None:
        self._workspace_root = workspace_root.resolve()
        self._repo_root = self._detect_repo_root(repo_root or self._workspace_root)
        self._baselines: dict[Path, _WorkspaceBaseline] = {}

    @property
    def workspace_root(self) -> Path:
        return self._workspace_root

    def set_workspace_dir(self, workspace_root: Path) -> None:
        """切换活跃工作区并重新定位其所属 Git 仓库根目录。"""
        self._workspace_root = workspace_root.resolve()
        self._repo_root = self._detect_repo_root(self._workspace_root)

    def clear_baseline(self) -> None:
        """在重置演示目录后清空当前工作区的历史快照状态。"""
        self._baselines.pop(self._workspace_root, None)

    def _baseline(self) -> _WorkspaceBaseline:
        return self._baselines.setdefault(self._workspace_root, _WorkspaceBaseline())

    def _detect_repo_root(self, start_dir: Path) -> Path | None:
        """查找目录所属的 Git 仓库根目录，不在 Git 仓库中时返回 None。"""
        if not start_dir.exists():
            return None
        proc = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=str(start_dir),
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        return Path(proc.stdout.strip()).resolve()

    def _run_git(self, *args: str) -> subprocess.CompletedProcess[str]:
        if self._repo_root is None:
            raise GitChangeError("当前工作区不在 Git 仓库内，暂不支持 Git 变更总览与回滚")
        return subprocess.run(
            ["git", *args],
            cwd=str(self._repo_root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    def _workspace_rel_prefix(self) -> str:
        """返回当前工作区相对于 Git 仓库根目录的路径前缀（空串表示工作区即仓库根）。"""
        if self._repo_root is None:
            return ""
        try:
            rel = self._workspace_root.relative_to(self._repo_root)
        except ValueError:
            return ""
        text = str(rel).replace("\\", "/")
        return "" if text == "." else text

    def _to_ws_rel(self, repo_rel_path: str) -> str | None:
        """将 Git 仓库相对路径转换为当前工作区相对路径。"""
        norm = repo_rel_path.replace("\\", "/").strip().strip('"')
        prefix = self._workspace_rel_prefix()
        if prefix:
            expected = f"{prefix}/"
            if not norm.startswith(expected):
                return None
            rel = norm[len(expected) :]
        else:
            rel = norm
        if not rel or any(rel.startswith(p) or f"/{p}" in rel for p in _IGNORED_PREFIXES):
            return None
        return rel

    def _to_repo_rel(self, ws_rel_path: str) -> str:
        """将工作区相对路径安全转换为 Git 仓库相对路径。"""
        cleaned = ws_rel_path.strip().replace("\\", "/").lstrip("/")
        candidate = (self._workspace_root / cleaned).resolve()
        try:
            rel_in_ws = str(candidate.relative_to(self._workspace_root)).replace("\\", "/")
        except ValueError as exc:
            raise GitChangeError("文件路径超当前工作区范围") from exc
        prefix = self._workspace_rel_prefix()
        return f"{prefix}/{rel_in_ws}" if prefix else rel_in_ws

    def _read_text_or_none(self, ws_rel: str) -> str | None:
        target = (self._workspace_root / ws_rel).resolve()
        if not target.is_file():
            return None
        try:
            return target.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None

    def _scan_fingerprints(self) -> dict[str, tuple[int, int]]:
        """采集工作区全部可见文件的 (size, mtime_ns) 指纹，便于捕捉 Shell 工具的修改。"""
        fps: dict[str, tuple[int, int]] = {}
        if not self._workspace_root.exists():
            return fps
        for path in self._workspace_root.rglob("*"):
            if not path.is_file():
                continue
            rel = str(path.relative_to(self._workspace_root)).replace("\\", "/")
            if rel.startswith(".git/") or any(
                rel.startswith(p) or f"/{p}" in rel for p in _IGNORED_PREFIXES
            ):
                continue
            try:
                st = path.stat()
                fps[rel] = (st.st_size, st.st_mtime_ns)
            except OSError:
                continue
        return fps

    def _current_git_dirty_map(self) -> dict[str, ChangeStatus]:
        """调用 git status --porcelain 获取当前工作区内的全部未提交/未追踪文件。"""
        if self._repo_root is None:
            return {}
        prefix = self._workspace_rel_prefix()
        args = ["status", "--porcelain=v1", "-uall"]
        if prefix:
            args.extend(["--", prefix])
        proc = self._run_git(*args)
        if proc.returncode != 0:
            return {}

        dirty: dict[str, ChangeStatus] = {}
        for line in proc.stdout.splitlines():
            if len(line) < 4:
                continue
            code = line[:2]
            raw_path = line[3:].strip()
            if " -> " in raw_path:
                raw_path = raw_path.split(" -> ", 1)[1].strip()
            ws_rel = self._to_ws_rel(raw_path)
            if ws_rel is None:
                continue
            if code == "??":
                dirty[ws_rel] = "untracked"
            elif "D" in code:
                dirty[ws_rel] = "deleted"
            elif "A" in code:
                dirty[ws_rel] = "added"
            else:
                dirty[ws_rel] = "modified"
        return dirty

    def _numstat_map(self) -> dict[str, tuple[int, int]]:
        """调用 git diff --numstat 统计每个已追踪变更文件的新增与删除行数。"""
        if self._repo_root is None:
            return {}
        prefix = self._workspace_rel_prefix()
        args = ["diff", "HEAD", "--numstat"]
        if prefix:
            args.extend(["--", prefix])
        proc = self._run_git(*args)
        if proc.returncode != 0:
            return {}

        stats: dict[str, tuple[int, int]] = {}
        for line in proc.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            add_raw, del_raw, path_raw = parts[0], parts[1], parts[2]
            ws_rel = self._to_ws_rel(path_raw)
            if ws_rel is None:
                continue
            adds = int(add_raw) if add_raw.isdigit() else 0
            dels = int(del_raw) if del_raw.isdigit() else 0
            stats[ws_rel] = (adds, dels)
        return stats

    def capture_pre_run_snapshot(self) -> None:
        """在 Agent 开始本轮任务前记录工作区基线与用户已有未提交修改。"""
        base = self._baseline()
        dirty = self._current_git_dirty_map()
        for rel in dirty:
            # 仅对尚未被 Agent 触碰过的脏文件记录为用户原有未提交修改及其精确快照
            if rel not in base.agent_touched and rel not in base.pre_agent_snapshots:
                base.pre_agent_dirty_files.add(rel)
                base.pre_agent_snapshots[rel] = self._read_text_or_none(rel)
        base.last_run_fingerprints = self._scan_fingerprints()

    def record_agent_touch(self, raw_path: str) -> None:
        """记录 Agent 工具明确修改/写入的目标文件路径。"""
        if not raw_path.strip():
            return
        candidate = Path(raw_path)
        resolved = (
            candidate.resolve()
            if candidate.is_absolute()
            else (self._workspace_root / candidate).resolve()
        )
        try:
            ws_rel = str(resolved.relative_to(self._workspace_root)).replace("\\", "/")
        except ValueError:
            return
        if any(ws_rel.startswith(p) or f"/{p}" in ws_rel for p in _IGNORED_PREFIXES):
            return
        base = self._baseline()
        base.agent_touched.add(ws_rel)

    def sync_agent_touches_after_run(self) -> None:
        """在 Agent 单轮结束后对比指纹，将 Shell 命令改写/新建的文件也纳入 Agent 触碰集合。"""
        base = self._baseline()
        before = base.last_run_fingerprints
        after = self._scan_fingerprints()
        for rel, fp in after.items():
            if before.get(rel) != fp:
                base.agent_touched.add(rel)
        for rel in before:
            if rel not in after:
                base.agent_touched.add(rel)

    def list_changes(self) -> list[GitFileChangeItem]:
        """列出当前工作区全部 Git 变更及归属标识（Agent 修改 vs 用户原未提交修改）。"""
        dirty = self._current_git_dirty_map()
        if not dirty:
            return []

        stats = self._numstat_map()
        base = self._baseline()
        items: list[GitFileChangeItem] = []

        for rel in sorted(dirty.keys()):
            status = dirty[rel]
            adds, dels = stats.get(rel, (0, 0))
            if status == "untracked":
                text = self._read_text_or_none(rel) or ""
                adds = len(text.splitlines())
                dels = 0

            agent_modified = rel in base.agent_touched
            had_user_edits = rel in base.pre_agent_dirty_files
            # 只有 Agent 触碰过的文件才允许安全回滚（若有用户原修改则回滚到运行前快照）
            safe_to_revert = agent_modified

            items.append(
                GitFileChangeItem(
                    path=rel,
                    status=status,
                    additions=adds,
                    deletions=dels,
                    agent_modified=agent_modified,
                    had_user_edits_before_agent=had_user_edits,
                    safe_to_revert=safe_to_revert,
                )
            )
        return items

    def get_file_diff(self, ws_rel_path: str) -> str:
        """获取指定工作区文件的完整 Unified Diff（兼容新增未追踪文件）。"""
        repo_rel = self._to_repo_rel(ws_rel_path)
        clean_ws_rel = self._to_ws_rel(repo_rel)
        if clean_ws_rel is None:
            raise GitChangeError("文件路径超当前工作区范围")

        dirty = self._current_git_dirty_map()
        status = dirty.get(clean_ws_rel)
        if status is None:
            raise GitChangeError(f"文件无未提交变更：{clean_ws_rel}")

        if status == "untracked":
            content = self._read_text_or_none(clean_ws_rel) or ""
            lines = list(
                difflib.unified_diff(
                    [],
                    content.splitlines(keepends=True),
                    fromfile="/dev/null",
                    tofile=f"b/{clean_ws_rel}",
                    n=3,
                )
            )
            return "".join(lines) or f"--- /dev/null\n+++ b/{clean_ws_rel}\n@@ 空文件 @@"

        proc = self._run_git("diff", "HEAD", "--", repo_rel)
        if proc.returncode != 0:
            raise GitChangeError(f"读取 Git Diff 失败：{proc.stderr.strip()}")
        return proc.stdout or f"--- a/{clean_ws_rel}\n+++ b/{clean_ws_rel}\n@@ 无文本差异 @@"

    def get_file_diff_response(self, ws_rel_path: str) -> GitFileDiffResponse:
        """返回包含状态归属与完整 Diff 的结构化响应。"""
        changes = {item.path: item for item in self.list_changes()}
        cleaned = ws_rel_path.strip().replace("\\", "/").lstrip("/")
        meta = changes.get(cleaned)
        if meta is None:
            raise GitChangeError(f"文件无未提交变更：{cleaned}")
        return GitFileDiffResponse(
            path=meta.path,
            status=meta.status,
            diff=self.get_file_diff(meta.path),
            agent_modified=meta.agent_modified,
            had_user_edits_before_agent=meta.had_user_edits_before_agent,
            safe_to_revert=meta.safe_to_revert,
        )

    def revert_file(self, ws_rel_path: str) -> str:
        """安全回滚单个由 Agent 修改的文件，绝不覆盖用户原有未提交修改。"""
        repo_rel = self._to_repo_rel(ws_rel_path)
        clean_ws_rel = self._to_ws_rel(repo_rel)
        if clean_ws_rel is None:
            raise GitChangeError("文件路径超当前工作区范围")

        base = self._baseline()
        if clean_ws_rel not in base.agent_touched:
            raise GitChangeError(
                f"文件 {clean_ws_rel} 仅包含您的本地未提交修改（非 Agent 修改），"
                "已拒绝回滚以防丢失数据。"
            )

        dirty = self._current_git_dirty_map()
        status = dirty.get(clean_ws_rel)
        if status is None:
            base.agent_touched.discard(clean_ws_rel)
            return clean_ws_rel

        target = (self._workspace_root / clean_ws_rel).resolve()

        # 关键保护：若 Agent 介入前该文件已有用户未提交修改，精准还原到 Agent 运行前快照
        if clean_ws_rel in base.pre_agent_dirty_files:
            snapshot = base.pre_agent_snapshots.get(clean_ws_rel)
            if snapshot is None:
                if target.exists():
                    target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(snapshot, encoding="utf-8")
            base.agent_touched.discard(clean_ws_rel)
            return clean_ws_rel

        # 若文件原本干净：未追踪新增文件直接删除，已追踪文件使用 git checkout 恢复
        if status == "untracked":
            if target.exists():
                target.unlink()
        else:
            proc = self._run_git("checkout", "HEAD", "--", repo_rel)
            if proc.returncode != 0:
                raise GitChangeError(f"回滚文件失败：{proc.stderr.strip()}")

        base.agent_touched.discard(clean_ws_rel)
        return clean_ws_rel

    def revert_agent_changes(self) -> list[str]:
        """批量安全回滚当前工作区内所有由 Agent 触碰的文件，完整保留用户本地修改。"""
        changes = self.list_changes()
        reverted: list[str] = []
        for item in changes:
            if item.agent_modified:
                reverted.append(self.revert_file(item.path))
        return reverted
