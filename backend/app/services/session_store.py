"""会话存储与 Pydantic AI 消息历史持久化服务。

使用本地 JSON 文件持久化两类数据：
1. 面向前端渲染的结构化展示消息（思考过程、工具卡片、Subagent 轨迹、审批项）；
2. Pydantic AI 原生 `ModelMessage` 序列化历史（借助 `ModelMessagesTypeAdapter`），
   确保审批暂停后跨 HTTP 请求恢复执行与服务重启后对话上下文不丢失。
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic_ai.messages import ModelMessage, ModelMessagesTypeAdapter

from app.config import ExecutionMode, ThinkingEffort
from app.schemas import ChatMessageRecord, PendingApprovalItem, SessionDetail, SessionSummary


class SessionNotFoundError(KeyError):
    """请求操作的会话不存在。"""


@dataclass
class StoredSession:
    """会话在内存与磁盘之间的统一承载结构。"""

    id: str
    title: str
    execution_mode: ExecutionMode
    thinking_effort: ThinkingEffort
    model: str
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageRecord] = field(default_factory=list)
    pending_approvals: list[PendingApprovalItem] = field(default_factory=list)
    pydantic_messages: list[ModelMessage] = field(default_factory=list)
    raw_deferred_requests: dict[str, Any] | None = None

    def to_summary(self) -> SessionSummary:
        """转换为会话列表摘要对象。"""
        return SessionSummary(
            id=self.id,
            title=self.title,
            execution_mode=self.execution_mode,
            thinking_effort=self.thinking_effort,
            model=self.model,
            has_pending_approval=len(self.pending_approvals) > 0,
            message_count=len(self.messages),
            created_at=self.created_at,
            updated_at=self.updated_at,
        )

    def to_detail(self) -> SessionDetail:
        """转换为完整会话详情对象。"""
        return SessionDetail(
            id=self.id,
            title=self.title,
            execution_mode=self.execution_mode,
            thinking_effort=self.thinking_effort,
            model=self.model,
            has_pending_approval=len(self.pending_approvals) > 0,
            message_count=len(self.messages),
            created_at=self.created_at,
            updated_at=self.updated_at,
            messages=self.messages,
            pending_approvals=self.pending_approvals,
        )


class SessionStore:
    """基于本地 JSON 文件的轻量会话存储。"""

    def __init__(self, base_dir: Path, default_model: str = "deepseek-chat") -> None:
        self._base_dir = base_dir.resolve()
        self._base_dir.mkdir(parents=True, exist_ok=True)
        self._default_model = default_model
        self._cache: dict[str, StoredSession] = {}
        self._load_existing()

    def _file_for(self, session_id: str) -> Path:
        """返回指定会话对应的持久化文件路径。"""
        return self._base_dir / f"{session_id}.json"

    def _load_existing(self) -> None:
        """启动时恢复磁盘上已存在的历史会话。"""
        for path in sorted(self._base_dir.glob("*.json")):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                pydantic_msgs = ModelMessagesTypeAdapter.validate_python(
                    raw.get("pydantic_messages", [])
                )
                session = StoredSession(
                    id=raw["id"],
                    title=raw.get("title", "新对话"),
                    execution_mode=raw.get("execution_mode", "approve_edits"),
                    thinking_effort=raw.get("thinking_effort", "medium"),
                    model=raw.get("model", self._default_model),
                    created_at=datetime.fromisoformat(raw["created_at"]),
                    updated_at=datetime.fromisoformat(raw["updated_at"]),
                    messages=[
                        ChatMessageRecord.model_validate(m) for m in raw.get("messages", [])
                    ],
                    pending_approvals=[
                        PendingApprovalItem.model_validate(a)
                        for a in raw.get("pending_approvals", [])
                    ],
                    pydantic_messages=pydantic_msgs,
                    raw_deferred_requests=raw.get("raw_deferred_requests"),
                )
                self._cache[session.id] = session
            except Exception:
                # 忽略损坏的单个历史文件，避免影响整体启动
                continue

    def save(self, session: StoredSession) -> None:
        """将会话元信息与 Pydantic AI 原始消息原子写入磁盘。"""
        session.updated_at = datetime.now(UTC)
        payload: dict[str, Any] = {
            "id": session.id,
            "title": session.title,
            "execution_mode": session.execution_mode,
            "thinking_effort": session.thinking_effort,
            "model": session.model,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "messages": [m.model_dump(mode="json") for m in session.messages],
            "pending_approvals": [a.model_dump(mode="json") for a in session.pending_approvals],
            "pydantic_messages": json.loads(
                ModelMessagesTypeAdapter.dump_json(session.pydantic_messages).decode("utf-8")
            ),
            "raw_deferred_requests": session.raw_deferred_requests,
        }
        target = self._file_for(session.id)
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(target)
        self._cache[session.id] = session

    def create_session(
        self,
        *,
        title: str | None = None,
        execution_mode: ExecutionMode = "approve_edits",
        thinking_effort: ThinkingEffort = "medium",
        model: str | None = None,
    ) -> StoredSession:
        """创建并持久化一条新会话。"""
        now = datetime.now(UTC)
        session = StoredSession(
            id=uuid.uuid4().hex[:12],
            title=(title or "新编程会话").strip() or "新编程会话",
            execution_mode=execution_mode,
            thinking_effort=thinking_effort,
            model=(model or self._default_model).strip(),
            created_at=now,
            updated_at=now,
        )
        self.save(session)
        return session

    def list_sessions(self) -> list[SessionSummary]:
        """按最近更新时间倒序返回全部会话摘要。"""
        ordered = sorted(self._cache.values(), key=lambda s: s.updated_at, reverse=True)
        return [s.to_summary() for s in ordered]

    def has_any_pending_approval(self) -> bool:
        """检查是否存在尚未完成审批的挂起会话，用于工作区切换一致性保护。"""
        return any(len(s.pending_approvals) > 0 for s in self._cache.values())

    def get(self, session_id: str) -> StoredSession:
        """获取指定会话对象，不存在时抛出 SessionNotFoundError。"""
        session = self._cache.get(session_id)
        if session is None:
            raise SessionNotFoundError(f"未找到会话：{session_id}")
        return session

    def update(
        self,
        session_id: str,
        *,
        title: str | None = None,
        execution_mode: ExecutionMode | None = None,
        thinking_effort: ThinkingEffort | None = None,
        model: str | None = None,
    ) -> StoredSession:
        """更新会话配置并持久化。"""
        session = self.get(session_id)
        if title is not None and title.strip():
            session.title = title.strip()
        if execution_mode is not None:
            session.execution_mode = execution_mode
        if thinking_effort is not None:
            session.thinking_effort = thinking_effort
        if model is not None and model.strip():
            session.model = model.strip()
        self.save(session)
        return session

    def delete(self, session_id: str) -> None:
        """删除会话及其磁盘文件。"""
        if session_id not in self._cache:
            raise SessionNotFoundError(f"未找到会话：{session_id}")
        del self._cache[session_id]
        path = self._file_for(session_id)
        if path.exists():
            path.unlink()
