"""Agent 流式执行器：统一封装 SSE 事件流、审批挂起恢复（含子 Agent 转发审批）与事件桥接。"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid
from collections.abc import AsyncIterable, AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter
from pydantic_ai import (
    Agent,
    AgentRunResultEvent,
    AgentStreamEvent,
    DeferredToolRequests,
    DeferredToolResults,
    FunctionToolCallEvent,
    FunctionToolResultEvent,
    PartDeltaEvent,
    PartStartEvent,
    RunContext,
    TextPart,
    TextPartDelta,
    ThinkingPart,
    ThinkingPartDelta,
    ToolApproved,
    ToolCallPart,
    ToolCallPartDelta,
    ToolDenied,
)
from pydantic_ai.models import Model
from pydantic_ai_harness.sub_agents._deferred import (
    InMemoryDeferredStateStore,
    delegated_requests,
    delegated_results,
)

from app.agent.diff_preview import build_tool_diff_preview
from app.agent.factory import build_coding_agent, resolve_model
from app.config import AppSettings, ExecutionMode, ThinkingEffort
from app.schemas import ChatMessageRecord, PendingApprovalItem
from app.services.git_change_service import GitChangeService
from app.services.session_store import SessionStore, StoredSession
from app.services.subagent_service import SubagentService

_SENTINEL = object()
_DEFERRED_REQ_ADAPTER = TypeAdapter(DeferredToolRequests)
logger = logging.getLogger(__name__)


def _append_coalesced_subagent_event(
    events: list[dict[str, Any]],
    payload: dict[str, Any],
) -> None:
    """将子 Agent 连续到达的 thinking/text 增量合并到同一条目，避免持久化 JSON 膨胀。"""
    kind = payload.get("kind")
    if (
        kind in ("thinking", "text")
        and events
        and events[-1].get("kind") == kind
        and events[-1].get("parent_call_id") == payload.get("parent_call_id")
    ):
        events[-1]["content"] = f"{events[-1].get('content', '')}{payload.get('content', '')}"
        return
    events.append(dict(payload))


def _format_run_error(exc: Exception) -> str:
    """生成带异常类型的清晰中文错误提示，避免出现空字符串报错。"""
    detail = str(exc).strip()
    exc_name = type(exc).__name__
    if os.name == "nt" and isinstance(exc, NotImplementedError):
        return (
            "Agent 执行出错（NotImplementedError）：Windows 下 Uvicorn 使用 --reload "
            "会回退为 SelectorEventLoop 导致无法执行异步 Shell 命令；"
            "请去掉 --reload 重启后端（uvicorn app.main:app --host 127.0.0.1 --port 8000）。"
        )
    if detail:
        return f"Agent 执行出错（{exc_name}）：{detail}"
    return f"Agent 执行出错（{exc_name}）"


def _parse_args_dict(raw_args: Any) -> dict[str, Any]:
    """将工具参数安全转换为字典，容错 JSON 字符串与 None。"""
    if isinstance(raw_args, dict):
        return raw_args
    if isinstance(raw_args, str) and raw_args.strip():
        try:
            parsed = json.loads(raw_args)
            return parsed if isinstance(parsed, dict) else {"raw": raw_args}
        except json.JSONDecodeError:
            return {"raw": raw_args}
    return {}


def _classify_tool(tool_name: str) -> str:
    """根据工具名称归类审批展示类型。"""
    if tool_name == "edit_file":
        return "file_edit"
    if tool_name in {"write_file", "create_directory"}:
        return "file_write"
    if tool_name in {"run_command", "start_command", "shell"}:
        return "shell"
    return "other"


def _stringify_tool_result(content: Any) -> str:
    """将工具返回内容转为适合前端展示的紧凑文本。"""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    try:
        return json.dumps(content, ensure_ascii=False, indent=2)
    except TypeError:
        return str(content)


class AgentRunner:
    """负责驱动单次对话与审批恢复，并将底层 SDK 事件归一化为前端 SSE 事件字典。"""

    def __init__(
        self,
        *,
        workspace_dir: Path,
        global_skills_dir: Path,
        session_store: SessionStore,
        subagent_service: SubagentService | None = None,
        git_change_service: GitChangeService | None = None,
        app_settings: AppSettings | None = None,
        model_override: Model | None = None,
    ) -> None:
        self._workspace_dir = workspace_dir.resolve()
        self._global_skills_dir = global_skills_dir.resolve()
        self._session_store = session_store
        self._subagent_service = subagent_service
        self._git_change_service = git_change_service
        self._settings = app_settings
        self._model_override = model_override
        # 跨 HTTP 请求共享的子 Agent 审批挂起状态存储（确保 forward_deferred_calls 可正确恢复）
        self._deferred_state_store = InMemoryDeferredStateStore()
        # 正在执行中的会话集合，用于在执行期间锁定工作区切换与重置
        self._active_runs: set[str] = set()

    @property
    def is_busy(self) -> bool:
        """返回当前是否存在正在执行的 Agent 流式任务。"""
        return len(self._active_runs) > 0

    def set_workspace_dir(self, workspace_dir: Path) -> None:
        """动态切换活跃工作区目录，立即作用于下一轮 Agent 运行。"""
        self._workspace_dir = workspace_dir.resolve()

    def _resolve_model_for_session(
        self,
        session: StoredSession,
        model_name: str | None,
        thinking_effort: ThinkingEffort,
    ) -> tuple[Model, str]:
        """优先使用测试注入模型，否则根据配置创建真实 LLM 模型并返回生效模型名。"""
        if self._model_override is not None:
            return self._model_override, (model_name or session.model)
        if self._settings is None:
            raise ValueError("缺少 AppSettings 配置，无法初始化模型")
        return resolve_model(
            self._settings,
            requested_model=model_name or session.model,
            thinking_effort=thinking_effort,
        )

    async def stream_user_message(
        self,
        session_id: str,
        content: str,
        *,
        execution_mode: ExecutionMode | None = None,
        thinking_effort: ThinkingEffort | None = None,
        model_name: str | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """处理用户输入并输出结构化流式事件。"""
        session = self._session_store.get(session_id)
        if session.pending_approvals:
            yield {
                "type": "error",
                "message": "当前会话仍有待处理的工具审批，请先批准或拒绝后再发送新消息。",
            }
            return

        if execution_mode is not None:
            session.execution_mode = execution_mode
        if thinking_effort is not None:
            session.thinking_effort = thinking_effort
        if model_name is not None and model_name.strip():
            session.model = model_name.strip()

        # 是否需要在首轮结束后通过轻量模型自动总结会话标题
        should_auto_title = not session.messages and session.title in {"新编程会话", "新对话"}
        if should_auto_title:
            trimmed = content.strip().splitlines()[0]
            session.title = trimmed[:24] + ("…" if len(trimmed) > 24 else "")

        user_record = ChatMessageRecord(
            id=uuid.uuid4().hex[:10],
            role="user",
            content=content,
            created_at=datetime.now(UTC),
        )
        session.messages.append(user_record)
        self._session_store.save(session)

        async for evt in self._run_stream(
            session=session,
            user_prompt=content,
            deferred_tool_results=None,
            auto_summarize_title=should_auto_title,
        ):
            yield evt

    async def stream_approval_resume(
        self,
        session_id: str,
        decisions: list[dict[str, Any]],
    ) -> AsyncIterator[dict[str, Any]]:
        """接收用户审批结果，通过原生 DeferredToolResults + delegated_results 恢复挂起运行。"""
        session = self._session_store.get(session_id)
        if not session.pending_approvals:
            yield {"type": "error", "message": "当前会话没有待处理的审批请求。"}
            return

        approval_map: dict[str, ToolApproved | ToolDenied] = {}
        decision_lookup = {d["tool_call_id"]: d for d in decisions}
        for pending in session.pending_approvals:
            decision = decision_lookup.get(pending.tool_call_id)
            if decision and decision.get("approved"):
                approval_map[pending.tool_call_id] = ToolApproved()
            else:
                reason = (decision or {}).get("message") or "用户拒绝执行此敏感操作。"
                approval_map[pending.tool_call_id] = ToolDenied(message=str(reason))

        flat_results = DeferredToolResults(approvals=approval_map)
        routed_results = flat_results
        if session.raw_deferred_requests is not None:
            raw_deferred = _DEFERRED_REQ_ADAPTER.validate_python(session.raw_deferred_requests)
            routed_results = delegated_results(raw_deferred, flat_results)

        if session.messages and session.messages[-1].role == "assistant":
            last_assistant = session.messages[-1]
            for tc in last_assistant.tool_calls:
                cid = tc.get("tool_call_id")
                if cid in decision_lookup:
                    approved = bool(decision_lookup[cid].get("approved"))
                    tc["status"] = "approved" if approved else "denied"
                    tc["decision_message"] = decision_lookup[cid].get("message")
            last_assistant.pending_approvals = []

        session.pending_approvals = []
        session.raw_deferred_requests = None
        self._session_store.save(session)

        async for evt in self._run_stream(
            session=session,
            user_prompt=None,
            deferred_tool_results=routed_results,
        ):
            yield evt

    async def _run_stream(
        self,
        *,
        session: StoredSession,
        user_prompt: str | None,
        deferred_tool_results: DeferredToolResults | None,
        auto_summarize_title: bool = False,
    ) -> AsyncIterator[dict[str, Any]]:
        """核心流式驱动逻辑：并发消费主 Agent 事件与 Subagent 回调事件队列。"""
        try:
            model, effective_model = self._resolve_model_for_session(
                session,
                session.model,
                session.thinking_effort,
            )
        except Exception as exc:
            yield {"type": "error", "message": str(exc)}
            return

        queue: asyncio.Queue[Any] = asyncio.Queue()
        active_subagent_calls: list[dict[str, Any]] = []
        tool_call_index: dict[str, dict[str, Any]] = {}
        subagent_index: dict[str, dict[str, Any]] = {}
        thinking_started_at: float | None = None

        if (
            deferred_tool_results is not None
            and session.messages
            and session.messages[-1].role == "assistant"
        ):
            assistant_record = session.messages[-1]
            for tc in assistant_record.tool_calls:
                if tc.get("tool_call_id"):
                    tool_call_index[tc["tool_call_id"]] = tc
            for sub in assistant_record.subagents:
                if sub.get("tool_call_id"):
                    subagent_index[sub["tool_call_id"]] = sub
                    if sub.get("status") == "running":
                        active_subagent_calls.append(sub)
        else:
            assistant_record = ChatMessageRecord(
                id=uuid.uuid4().hex[:10],
                role="assistant",
                resolved_model=effective_model,
                execution_mode=session.execution_mode,
                thinking_effort=session.thinking_effort,
                created_at=datetime.now(UTC),
            )
            session.messages.append(assistant_record)

        async def handle_subagent_events(
            ctx: RunContext[Any],
            events: AsyncIterable[AgentStreamEvent],
        ) -> None:
            """捕获 SubAgents 子运行流事件，关联到外层 delegate_task 调用并实时入队。"""
            parent_ref = active_subagent_calls[-1] if active_subagent_calls else None
            parent_call_id = (
                parent_ref["tool_call_id"] if parent_ref else (ctx.run_id or "subagent")
            )
            agent_name = parent_ref["agent_name"] if parent_ref else "subagent"

            async for sub_event in events:
                payload = self._serialize_subagent_event(
                    parent_call_id=parent_call_id,
                    agent_name=agent_name,
                    event=sub_event,
                )
                if payload is not None:
                    sub_record = subagent_index.get(parent_call_id)
                    if sub_record is not None:
                        _append_coalesced_subagent_event(
                            sub_record.setdefault("events", []),
                            payload,
                        )
                    await queue.put(payload)

        subagent_defs = None
        include_self = True
        if self._subagent_service is not None:
            subagent_defs, include_self = self._subagent_service.get_active_definitions()

        agent = build_coding_agent(
            model=model,
            workspace_dir=self._workspace_dir,
            global_skills_dir=self._global_skills_dir,
            execution_mode=session.execution_mode,
            thinking_effort=session.thinking_effort,
            subagent_definitions=subagent_defs,
            include_self_subagent=include_self,
            subagent_event_handler=handle_subagent_events,
            deferred_state_store=self._deferred_state_store,
        )

        async def _producer() -> None:
            nonlocal thinking_started_at
            self._active_runs.add(session.id)
            if self._git_change_service is not None:
                self._git_change_service.capture_pre_run_snapshot()
            await queue.put(
                {
                    "type": "run_start",
                    "session_id": session.id,
                    "message_id": assistant_record.id,
                    "execution_mode": session.execution_mode,
                    "thinking_effort": session.thinking_effort,
                    "model": session.model,
                    "resolved_model": effective_model,
                    "is_resume": deferred_tool_results is not None,
                }
            )
            try:
                async with agent.run_stream_events(
                    user_prompt,
                    message_history=session.pydantic_messages or None,
                    deferred_tool_results=deferred_tool_results,
                ) as event_stream:
                    async for event in event_stream:
                        await self._handle_parent_event(
                            event=event,
                            queue=queue,
                            session=session,
                            assistant_record=assistant_record,
                            tool_call_index=tool_call_index,
                            subagent_index=subagent_index,
                            active_subagent_calls=active_subagent_calls,
                        )
                        if isinstance(event, PartStartEvent) and isinstance(
                            event.part, ThinkingPart
                        ):
                            thinking_started_at = time.perf_counter()
                        elif (
                            isinstance(event, PartStartEvent)
                            and isinstance(event.part, TextPart)
                            and thinking_started_at is not None
                        ):
                            elapsed = int((time.perf_counter() - thinking_started_at) * 1000)
                            assistant_record.thinking_ms += elapsed
                            thinking_started_at = None

                # 首轮对话后自动调用轻量模型总结精炼中文标题并实时推送给前端
                if auto_summarize_title and user_prompt:
                    new_title = await self._summarize_session_title(
                        user_prompt=user_prompt,
                        assistant_reply=assistant_record.content,
                        fallback_model=model,
                    )
                    if new_title:
                        session.title = new_title
                        await queue.put(
                            {
                                "type": "session_title_updated",
                                "session_id": session.id,
                                "title": new_title,
                            }
                        )
            except Exception as exc:
                logger.exception("Agent 流式执行异常")
                await queue.put({"type": "error", "message": _format_run_error(exc)})
            finally:
                self._active_runs.discard(session.id)
                if self._git_change_service is not None:
                    self._git_change_service.sync_agent_touches_after_run()
                if thinking_started_at is not None:
                    assistant_record.thinking_ms += int(
                        (time.perf_counter() - thinking_started_at) * 1000
                    )
                    thinking_started_at = None
                self._session_store.save(session)
                await queue.put(_SENTINEL)

        producer_task = asyncio.create_task(_producer())
        try:
            while True:
                item = await queue.get()
                if item is _SENTINEL:
                    break
                yield item
        finally:
            if not producer_task.done():
                producer_task.cancel()
                try:
                    await producer_task
                except asyncio.CancelledError:
                    pass

    async def _summarize_session_title(
        self,
        *,
        user_prompt: str,
        assistant_reply: str,
        fallback_model: Model,
    ) -> str | None:
        """使用关闭思考的轻量 Pydantic AI Agent 自动提炼简短中文会话标题。"""
        try:
            title_model = fallback_model
            if self._model_override is None and self._settings is not None:
                # 标题总结固定关闭思考以降低延迟与成本
                title_model, _ = resolve_model(
                    self._settings,
                    requested_model=self._settings.effective_default_model,
                    thinking_effort="off",
                )

            summarizer = Agent(
                title_model,
                instructions=(
                    "你是会话标题生成器。请根据用户需求与助手处理摘要，"
                    "提炼一个不超过 14 个汉字的精准中文标题。"
                    "只输出标题本身，不要加书名号、引号、句号或任何前缀。"
                ),
            )
            prompt_text = (
                f"用户指令：{user_prompt[:300]}\n"
                f"处理摘要：{(assistant_reply or '执行编程工具任务')[:300]}"
            )
            async def _collect_title() -> str:
                async with summarizer.run_stream(prompt_text) as stream:
                    return str(await stream.get_output())

            raw_output = await asyncio.wait_for(_collect_title(), timeout=12.0)
            cleaned = (
                raw_output.strip()
                .splitlines()[0]
                .strip(" \t\"'“”‘’《》【】。.!！?？")
            )
            if cleaned:
                return cleaned[:22]
        except Exception:
            # 标题总结失败时优雅静默回退，绝不阻塞主对话流程
            return None
        return None

    def _serialize_subagent_event(
        self,
        *,
        parent_call_id: str,
        agent_name: str,
        event: AgentStreamEvent,
    ) -> dict[str, Any] | None:
        """将子 Agent 内部的流式事件提炼为轻量级嵌套展示事件。"""
        if isinstance(event, PartStartEvent) and isinstance(event.part, ThinkingPart):
            if event.part.content:
                return {
                    "type": "subagent_event",
                    "parent_call_id": parent_call_id,
                    "agent_name": agent_name,
                    "kind": "thinking",
                    "content": event.part.content,
                }
        elif isinstance(event, PartDeltaEvent) and isinstance(event.delta, ThinkingPartDelta):
            if event.delta.content_delta:
                return {
                    "type": "subagent_event",
                    "parent_call_id": parent_call_id,
                    "agent_name": agent_name,
                    "kind": "thinking",
                    "content": event.delta.content_delta,
                }
        elif isinstance(event, PartStartEvent) and isinstance(event.part, TextPart):
            if event.part.content:
                return {
                    "type": "subagent_event",
                    "parent_call_id": parent_call_id,
                    "agent_name": agent_name,
                    "kind": "text",
                    "content": event.part.content,
                }
        elif isinstance(event, PartDeltaEvent) and isinstance(event.delta, TextPartDelta):
            if event.delta.content_delta:
                return {
                    "type": "subagent_event",
                    "parent_call_id": parent_call_id,
                    "agent_name": agent_name,
                    "kind": "text",
                    "content": event.delta.content_delta,
                }
        elif isinstance(event, FunctionToolCallEvent):
            return {
                "type": "subagent_event",
                "parent_call_id": parent_call_id,
                "agent_name": agent_name,
                "kind": "tool_call",
                "tool_call_id": event.part.tool_call_id,
                "tool_name": event.part.tool_name,
                "args": _parse_args_dict(event.part.args),
            }
        elif isinstance(event, FunctionToolResultEvent):
            part = getattr(event, "part", None)
            raw_output = getattr(part, "content", None)
            if raw_output is None:
                raw_output = event.content
            return {
                "type": "subagent_event",
                "parent_call_id": parent_call_id,
                "agent_name": agent_name,
                "kind": "tool_result",
                "tool_call_id": event.tool_call_id,
                "tool_name": str(getattr(part, "tool_name", "") or ""),
                "output": _stringify_tool_result(raw_output)[:1200],
            }
        return None

    async def _handle_parent_event(
        self,
        *,
        event: Any,
        queue: asyncio.Queue[Any],
        session: StoredSession,
        assistant_record: ChatMessageRecord,
        tool_call_index: dict[str, dict[str, Any]],
        subagent_index: dict[str, dict[str, Any]],
        active_subagent_calls: list[dict[str, Any]],
    ) -> None:
        """处理主 Agent 的每个流式事件并写入展示记录与输出队列。"""
        if isinstance(event, PartStartEvent):
            part = event.part
            if isinstance(part, ThinkingPart) and part.content:
                assistant_record.thinking += part.content
                await queue.put({"type": "thinking_delta", "delta": part.content})
            elif isinstance(part, TextPart) and part.content:
                assistant_record.content += part.content
                await queue.put({"type": "text_delta", "delta": part.content})
            elif isinstance(part, ToolCallPart):
                args = _parse_args_dict(part.args)
                record = {
                    "tool_call_id": part.tool_call_id,
                    "tool_name": part.tool_name,
                    "args": args,
                    "status": "running",
                    "output": "",
                    "started_at": time.perf_counter(),
                    "duration_ms": 0,
                }
                tool_call_index[part.tool_call_id] = record
                assistant_record.tool_calls.append(record)
                await queue.put(
                    {
                        "type": "tool_call_start",
                        "tool_call_id": part.tool_call_id,
                        "tool_name": part.tool_name,
                        "args": args,
                    }
                )

        elif isinstance(event, PartDeltaEvent):
            delta = event.delta
            if isinstance(delta, ThinkingPartDelta) and delta.content_delta:
                assistant_record.thinking += delta.content_delta
                await queue.put({"type": "thinking_delta", "delta": delta.content_delta})
            elif isinstance(delta, TextPartDelta) and delta.content_delta:
                assistant_record.content += delta.content_delta
                await queue.put({"type": "text_delta", "delta": delta.content_delta})
            elif isinstance(delta, ToolCallPartDelta) and delta.args_delta:
                await queue.put(
                    {
                        "type": "tool_call_delta",
                        "tool_call_id": delta.tool_call_id,
                        "args_delta": delta.args_delta,
                    }
                )

        elif isinstance(event, FunctionToolCallEvent):
            part = event.part
            args = _parse_args_dict(part.args)
            record = tool_call_index.get(part.tool_call_id)
            if record is None:
                record = {
                    "tool_call_id": part.tool_call_id,
                    "tool_name": part.tool_name,
                    "args": args,
                    "status": "running",
                    "output": "",
                    "started_at": time.perf_counter(),
                    "duration_ms": 0,
                }
                tool_call_index[part.tool_call_id] = record
                assistant_record.tool_calls.append(record)
            else:
                record["args"] = args
                record["status"] = "running"

            await queue.put(
                {
                    "type": "tool_call_start",
                    "tool_call_id": part.tool_call_id,
                    "tool_name": part.tool_name,
                    "args": args,
                }
            )

            if part.tool_name == "delegate_task":
                agent_name = str(args.get("agent_name") or args.get("agent") or "self")
                task_text = str(args.get("task") or args.get("prompt") or "")
                existing_sub = subagent_index.get(part.tool_call_id)
                if existing_sub is None:
                    sub_record = {
                        "tool_call_id": part.tool_call_id,
                        "agent_name": agent_name,
                        "task": task_text,
                        "status": "running",
                        "events": [],
                        "summary": "",
                        "started_at": time.perf_counter(),
                        "duration_ms": 0,
                    }
                    subagent_index[part.tool_call_id] = sub_record
                    active_subagent_calls.append(sub_record)
                    assistant_record.subagents.append(sub_record)
                    await queue.put(
                        {
                            "type": "subagent_start",
                            "tool_call_id": part.tool_call_id,
                            "agent_name": agent_name,
                            "task": task_text,
                        }
                    )

        elif isinstance(event, FunctionToolResultEvent):
            cid = event.tool_call_id
            part = getattr(event, "part", None)
            raw_output = getattr(part, "content", None)
            if raw_output is None:
                raw_output = event.content
            output_text = _stringify_tool_result(raw_output)
            record = tool_call_index.get(cid)
            tool_name = str(
                getattr(part, "tool_name", "")
                or (record.get("tool_name", "") if record is not None else "")
            )
            duration_ms = 0
            if record is not None:
                started = record.pop("started_at", None)
                if isinstance(started, float):
                    duration_ms = int((time.perf_counter() - started) * 1000)
                record["duration_ms"] = duration_ms
                record["output"] = output_text[:4000]
                if record.get("status") != "denied":
                    record["status"] = "completed"
                    if (
                        self._git_change_service is not None
                        and tool_name in {"edit_file", "write_file"}
                        and isinstance(record.get("args", {}).get("path"), str)
                    ):
                        self._git_change_service.record_agent_touch(record["args"]["path"])

            await queue.put(
                {
                    "type": "tool_result",
                    "tool_call_id": cid,
                    "tool_name": tool_name,
                    "output": output_text[:4000],
                    "duration_ms": duration_ms,
                }
            )

            sub_record = subagent_index.get(cid)
            if sub_record is not None:
                started = sub_record.pop("started_at", None)
                sub_duration = (
                    int((time.perf_counter() - started) * 1000)
                    if isinstance(started, float)
                    else duration_ms
                )
                sub_record["duration_ms"] = sub_duration
                sub_record["status"] = "completed"
                sub_record["summary"] = output_text[:4000]
                active_subagent_calls[:] = [
                    item for item in active_subagent_calls if item["tool_call_id"] != cid
                ]
                await queue.put(
                    {
                        "type": "subagent_end",
                        "tool_call_id": cid,
                        "agent_name": sub_record["agent_name"],
                        "summary": output_text[:4000],
                        "duration_ms": sub_duration,
                    }
                )

        elif isinstance(event, AgentRunResultEvent):
            result = event.result
            session.pydantic_messages = list(result.all_messages())
            usage_obj = result.usage
            usage_dict = {
                "requests": usage_obj.requests,
                "input_tokens": usage_obj.input_tokens,
                "output_tokens": usage_obj.output_tokens,
                "total_tokens": usage_obj.total_tokens,
            }
            assistant_record.usage = usage_dict
            await queue.put({"type": "usage_update", "usage": usage_dict})

            for tc in assistant_record.tool_calls:
                tc.pop("started_at", None)
            for sub in assistant_record.subagents:
                sub.pop("started_at", None)

            if isinstance(result.output, DeferredToolRequests):
                raw_deferred = result.output
                session.raw_deferred_requests = _DEFERRED_REQ_ADAPTER.dump_python(
                    raw_deferred, mode="json"
                )
                flat_deferred = delegated_requests(raw_deferred)
                pending_items = self._build_pending_approvals(flat_deferred)
                session.pending_approvals = pending_items
                assistant_record.pending_approvals = pending_items
                for item in pending_items:
                    tc = tool_call_index.get(item.tool_call_id)
                    if tc is not None:
                        tc["status"] = "awaiting_approval"
                await queue.put(
                    {
                        "type": "approval_required",
                        "approvals": [item.model_dump(mode="json") for item in pending_items],
                    }
                )
                await queue.put(
                    {
                        "type": "run_end",
                        "status": "awaiting_approval",
                        "session_id": session.id,
                        "message_id": assistant_record.id,
                    }
                )
            else:
                session.pending_approvals = []
                session.raw_deferred_requests = None
                assistant_record.pending_approvals = []
                await queue.put(
                    {
                        "type": "run_end",
                        "status": "completed",
                        "session_id": session.id,
                        "message_id": assistant_record.id,
                    }
                )

    def _build_pending_approvals(
        self,
        deferred: DeferredToolRequests,
    ) -> list[PendingApprovalItem]:
        """将（已扁平化的）DeferredToolRequests 转化为带 Diff / 命令与子 Agent 来源的审批项。"""
        items: list[PendingApprovalItem] = []
        raw_calls = list(deferred.approvals) + list(deferred.calls)
        metadata_map = deferred.metadata or {}

        for call in raw_calls:
            args = _parse_args_dict(call.args)
            meta = metadata_map.get(call.tool_call_id, {})
            raw_path = meta.get("agent_path")
            agent_path = [str(p) for p in raw_path] if isinstance(raw_path, (list, tuple)) else []
            default_reason = (
                f"子 Agent @{' → @'.join(agent_path)} 请求执行敏感操作，需经您确认。"
                if agent_path
                else "当前处于「编辑需审批」模式，敏感操作需经您确认后执行。"
            )
            reason = str(meta.get("reason") or default_reason)
            category = _classify_tool(call.tool_name)
            diff_preview = build_tool_diff_preview(
                workspace_root=self._workspace_dir,
                tool_name=call.tool_name,
                args=args,
            )
            target_path = args.get("path") if isinstance(args.get("path"), str) else None
            command = args.get("command") if isinstance(args.get("command"), str) else None

            items.append(
                PendingApprovalItem(
                    tool_call_id=call.tool_call_id,
                    tool_name=call.tool_name,
                    args=args,
                    reason=reason,
                    category=category,  # type: ignore[arg-type]
                    diff_preview=diff_preview,
                    target_path=target_path,
                    command=command,
                    agent_path=agent_path,
                )
            )
        return items
