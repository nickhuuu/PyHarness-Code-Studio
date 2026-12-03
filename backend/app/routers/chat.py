"""会话管理、SSE 流式对话与工具审批恢复路由。"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.agent.runner import AgentRunner
from app.schemas import (
    CreateSessionRequest,
    SendMessageRequest,
    SessionDetail,
    SessionSummary,
    SubmitApprovalRequest,
    UpdateSessionRequest,
)
from app.services.session_store import SessionNotFoundError, SessionStore

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


async def _to_sse_bytes(events: AsyncIterator[dict[str, Any]]) -> AsyncIterator[bytes]:
    """将结构化事件字典编码为标准 SSE（Server-Sent Events）字节流。"""
    async for evt in events:
        event_type = evt.get("type", "message")
        data_json = json.dumps(evt, ensure_ascii=False)
        yield f"event: {event_type}\ndata: {data_json}\n\n".encode()


def _sse_response(events: AsyncIterator[dict[str, Any]]) -> StreamingResponse:
    """构造禁用缓冲的 SSE 流式响应。"""
    return StreamingResponse(
        _to_sse_bytes(events),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("", response_model=list[SessionSummary])
async def list_sessions(request: Request) -> list[SessionSummary]:
    """列出全部历史会话摘要。"""
    store: SessionStore = request.app.state.session_store
    return store.list_sessions()


@router.post("", response_model=SessionDetail, status_code=status.HTTP_201_CREATED)
async def create_session(payload: CreateSessionRequest, request: Request) -> SessionDetail:
    """新建编程对话会话。"""
    store: SessionStore = request.app.state.session_store
    session = store.create_session(
        title=payload.title,
        execution_mode=payload.execution_mode,
        thinking_effort=payload.thinking_effort,
        model=payload.model,
    )
    return session.to_detail()


@router.get("/{session_id}", response_model=SessionDetail)
async def get_session(session_id: str, request: Request) -> SessionDetail:
    """读取单个会话的完整消息与待审批状态。"""
    store: SessionStore = request.app.state.session_store
    try:
        return store.get(session_id).to_detail()
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/{session_id}", response_model=SessionDetail)
async def update_session(
    session_id: str,
    payload: UpdateSessionRequest,
    request: Request,
) -> SessionDetail:
    """更新会话标题、执行模式、思考强度或模型。"""
    store: SessionStore = request.app.state.session_store
    try:
        updated = store.update(
            session_id,
            title=payload.title,
            execution_mode=payload.execution_mode,
            thinking_effort=payload.thinking_effort,
            model=payload.model,
        )
        return updated.to_detail()
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(session_id: str, request: Request) -> None:
    """删除指定会话。"""
    store: SessionStore = request.app.state.session_store
    try:
        store.delete(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{session_id}/messages")
async def send_message_stream(
    session_id: str,
    payload: SendMessageRequest,
    request: Request,
) -> StreamingResponse:
    """发送用户消息并以 SSE 流式推送思考、工具调用、Subagent 与审批事件。"""
    store: SessionStore = request.app.state.session_store
    runner: AgentRunner = request.app.state.agent_runner
    try:
        store.get(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    stream = runner.stream_user_message(
        session_id=session_id,
        content=payload.content,
        execution_mode=payload.execution_mode,
        thinking_effort=payload.thinking_effort,
        model_name=payload.model,
    )
    return _sse_response(stream)


@router.post("/{session_id}/approve")
async def submit_approval_stream(
    session_id: str,
    payload: SubmitApprovalRequest,
    request: Request,
) -> StreamingResponse:
    """提交用户对挂起工具调用的审批决策，并以 SSE 继续流式恢复 Agent 执行。"""
    store: SessionStore = request.app.state.session_store
    runner: AgentRunner = request.app.state.agent_runner
    try:
        store.get(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    decisions = [item.model_dump() for item in payload.decisions]
    stream = runner.stream_approval_resume(session_id=session_id, decisions=decisions)
    return _sse_response(stream)
