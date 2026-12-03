"""Agent 工厂、流式 SSE、工具审批（HITL）、模式切换与 Subagent 单元测试（TDD）。

使用 Pydantic AI 原生 `FunctionModel(stream_function=...)` 构造确定性流式多步工具调用场景，
在不消耗外部 LLM 额度的前提下端到端验证真实的 `Coder` + `Permissions` + `Skills` + `SubAgents`。
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable
from pathlib import Path
from typing import Any

import pytest
from pydantic_ai.messages import ModelMessage
from pydantic_ai.models.function import (
    AgentInfo,
    DeltaThinkingPart,
    DeltaToolCall,
    FunctionModel,
)

from app.agent.runner import AgentRunner, _append_coalesced_subagent_event, _format_run_error
from app.services.session_store import SessionStore

StreamChunk = str | dict[int, DeltaToolCall] | dict[int, DeltaThinkingPart]


def _make_stream_model(
    turn_fn: Callable[[list[ModelMessage], AgentInfo], list[StreamChunk]],
) -> FunctionModel:
    """将同步剧本函数包装为支持 `run_stream_events()` 的 FunctionModel。"""

    async def stream_fn(
        messages: list[ModelMessage],
        info: AgentInfo,
    ) -> AsyncIterator[StreamChunk]:
        for chunk in turn_fn(messages, info):
            yield chunk

    return FunctionModel(stream_function=stream_fn)


def _tool_chunk(
    name: str,
    args: dict[str, Any],
    call_id: str,
    index: int = 0,
) -> dict[int, DeltaToolCall]:
    """构造单步流式工具调用增量块。"""
    return {
        index: DeltaToolCall(
            name=name,
            json_args=json.dumps(args, ensure_ascii=False),
            tool_call_id=call_id,
        )
    }


def _prepare_demo_env(tmp_path: Path) -> tuple[Path, Path, Path]:
    """构建隔离的演示工作区、全局 Skills 目录与会话目录。"""
    workspace = tmp_path / "demo-workspace"
    workspace.mkdir()
    (workspace / "calc.py").write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")

    ws_skill = workspace / ".agents" / "skills" / "local-rule"
    ws_skill.mkdir(parents=True)
    (ws_skill / "SKILL.md").write_text(
        "---\nname: local-rule\ndescription: 工作区规则\n---\n\n# 规则\n",
        encoding="utf-8",
    )

    global_skills = tmp_path / "global-skills"
    g_skill = global_skills / "review"
    g_skill.mkdir(parents=True)
    (g_skill / "SKILL.md").write_text(
        "---\nname: review\ndescription: 全局审查\n---\n\n# 审查\n",
        encoding="utf-8",
    )

    sessions_dir = tmp_path / "sessions"
    return workspace, global_skills, sessions_dir


def _extract_tool_return_names(messages: list[ModelMessage]) -> list[str]:
    """从消息历史中提取已经返回结果的工具名称列表。"""
    names: list[str] = []
    for msg in messages:
        for part in getattr(msg, "parts", []):
            if getattr(part, "part_kind", None) == "tool-return":
                names.append(part.tool_name)
    return names


async def _collect_events(async_gen: Any) -> list[dict[str, Any]]:
    """收集异步事件流输出的全部事件字典。"""
    events: list[dict[str, Any]] = []
    async for event in async_gen:
        events.append(event)
    return events


@pytest.mark.asyncio
async def test_approve_edits_mode_auto_reads_and_pauses_on_edit_then_resumes(
    tmp_path: Path,
) -> None:
    """在「编辑需审批」模式下：read_file 自动执行，edit_file 挂起审批并生成 Diff，批准后落盘。"""
    workspace, global_skills, sessions_dir = _prepare_demo_env(tmp_path)
    store = SessionStore(sessions_dir)
    session = store.create_session(execution_mode="approve_edits", thinking_effort="medium")

    def script_model(messages: list[ModelMessage], info: AgentInfo) -> list[StreamChunk]:
        returned = _extract_tool_return_names(messages)
        if "read_file" not in returned:
            return [
                {0: DeltaThinkingPart(content="先读取 calc.py 确认缺陷位置。")},
                _tool_chunk("read_file", {"path": "calc.py"}, "call_read_1", index=1),
            ]
        if "edit_file" not in returned:
            return [
                _tool_chunk(
                    "edit_file",
                    {
                        "path": "calc.py",
                        "old_text": "return a - b",
                        "new_text": "return a + b",
                    },
                    "call_edit_1",
                )
            ]
        return ["已成功修复 calc.py 中的加法缺陷。"]

    runner = AgentRunner(
        workspace_dir=workspace,
        global_skills_dir=global_skills,
        session_store=store,
        model_override=_make_stream_model(script_model),
    )

    # 第一阶段：发起对话，read_file 自动执行，edit_file 应触发审批暂停
    events1 = await _collect_events(runner.stream_user_message(session.id, "请修复 calc.py"))
    event_types1 = [e["type"] for e in events1]

    assert "thinking_delta" in event_types1
    assert "tool_result" in event_types1
    read_result_evt = next(e for e in events1 if e["type"] == "tool_result")
    assert "return a - b" in read_result_evt["output"]
    assert "approval_required" in event_types1

    approval_evt = next(e for e in events1 if e["type"] == "approval_required")
    approvals = approval_evt["approvals"]
    assert len(approvals) == 1
    assert approvals[0]["tool_name"] == "edit_file"
    assert approvals[0]["diff_preview"] is not None
    assert "+    return a + b" in approvals[0]["diff_preview"]
    # 批准前文件不应被修改
    assert "return a - b" in (workspace / "calc.py").read_text(encoding="utf-8")

    # 第二阶段：用户批准后恢复执行，文件应落盘并返回最终文本
    events2 = await _collect_events(
        runner.stream_approval_resume(
            session.id,
            decisions=[{"tool_call_id": approvals[0]["tool_call_id"], "approved": True}],
        )
    )
    assert any(e["type"] == "text_delta" and "修复" in e["delta"] for e in events2)
    assert "return a + b" in (workspace / "calc.py").read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_approve_edits_mode_denial_keeps_file_unchanged(tmp_path: Path) -> None:
    """用户拒绝审批时，文件保持原样，且拒绝理由会反馈给 Agent。"""
    workspace, global_skills, sessions_dir = _prepare_demo_env(tmp_path)
    store = SessionStore(sessions_dir)
    session = store.create_session(execution_mode="approve_edits", thinking_effort="off")

    def script_model(messages: list[ModelMessage], info: AgentInfo) -> list[StreamChunk]:
        returned = _extract_tool_return_names(messages)
        if "write_file" not in returned:
            return [
                _tool_chunk(
                    "write_file",
                    {"path": "new.txt", "content": "should not exist"},
                    "call_write_1",
                )
            ]
        return ["收到拒绝反馈，已取消创建文件。"]

    runner = AgentRunner(
        workspace_dir=workspace,
        global_skills_dir=global_skills,
        session_store=store,
        model_override=_make_stream_model(script_model),
    )

    events1 = await _collect_events(runner.stream_user_message(session.id, "创建 new.txt"))
    approval_evt = next(e for e in events1 if e["type"] == "approval_required")
    call_id = approval_evt["approvals"][0]["tool_call_id"]

    events2 = await _collect_events(
        runner.stream_approval_resume(
            session.id,
            decisions=[{"tool_call_id": call_id, "approved": False, "message": "暂不需要该文件"}],
        )
    )
    assert any(e["type"] == "text_delta" and "取消" in e["delta"] for e in events2)
    assert not (workspace / "new.txt").exists()


@pytest.mark.asyncio
async def test_full_auto_mode_executes_write_without_approval(tmp_path: Path) -> None:
    """在「全自动」模式下，演示目录内的文件修改无需人工审批直接完成。"""
    workspace, global_skills, sessions_dir = _prepare_demo_env(tmp_path)
    store = SessionStore(sessions_dir)
    session = store.create_session(execution_mode="full_auto", thinking_effort="off")

    def script_model(messages: list[ModelMessage], info: AgentInfo) -> list[StreamChunk]:
        returned = _extract_tool_return_names(messages)
        if "edit_file" not in returned:
            return [
                _tool_chunk(
                    "edit_file",
                    {
                        "path": "calc.py",
                        "old_text": "return a - b",
                        "new_text": "return a + b",
                    },
                    "call_auto_edit",
                )
            ]
        return ["全自动修复完成。"]

    runner = AgentRunner(
        workspace_dir=workspace,
        global_skills_dir=global_skills,
        session_store=store,
        model_override=_make_stream_model(script_model),
    )

    events = await _collect_events(runner.stream_user_message(session.id, "自动修复"))
    assert not any(e["type"] == "approval_required" for e in events)
    assert "return a + b" in (workspace / "calc.py").read_text(encoding="utf-8")
    # 首轮完成后应触发自动会话标题总结并更新 SessionStore
    title_evts = [e for e in events if e["type"] == "session_title_updated"]
    assert len(title_evts) == 1
    assert store.get(session.id).title == title_evts[0]["title"]


@pytest.mark.asyncio
async def test_subagent_delegation_emits_nested_subagent_events(tmp_path: Path) -> None:
    """当主 Agent 调用 delegate_task 委派子 Agent 时，应透传子 Agent 的生命周期与内部事件。"""
    workspace, global_skills, sessions_dir = _prepare_demo_env(tmp_path)
    store = SessionStore(sessions_dir)
    session = store.create_session(execution_mode="full_auto", thinking_effort="off")

    def multi_model(messages: list[ModelMessage], info: AgentInfo) -> list[StreamChunk]:
        tool_names = {t.name for t in info.function_tools}
        returned = _extract_tool_return_names(messages)
        # 主 Agent 拥有 delegate_task 工具
        if "delegate_task" in tool_names:
            if "delegate_task" not in returned:
                return [
                    _tool_chunk(
                        "delegate_task",
                        {"agent_name": "explorer", "task": "查看 calc.py 内容"},
                        "call_sub_1",
                    )
                ]
            return ["子 Agent 调研已完成。"]
        # 子 Agent (explorer) 直接读取文件并汇报
        if "read_file" not in returned:
            return [_tool_chunk("read_file", {"path": "calc.py"}, "sub_read_1")]
        return ["calc.py 定义了 add 函数。"]

    runner = AgentRunner(
        workspace_dir=workspace,
        global_skills_dir=global_skills,
        session_store=store,
        model_override=_make_stream_model(multi_model),
    )

    events = await _collect_events(runner.stream_user_message(session.id, "委派 explorer 调研"))
    event_types = [e["type"] for e in events]

    assert "subagent_start" in event_types
    assert "subagent_event" in event_types
    assert "subagent_end" in event_types


@pytest.mark.asyncio
async def test_subagent_forwarded_approval_pauses_and_resumes_with_shared_store(
    tmp_path: Path,
) -> None:
    """编辑需审批模式下，子 Agent (@self) 触发 edit_file 应透传审批并支持跨请求恢复落盘。"""
    workspace, global_skills, sessions_dir = _prepare_demo_env(tmp_path)
    store = SessionStore(sessions_dir)
    session = store.create_session(execution_mode="approve_edits", thinking_effort="off")

    def subagent_edit_model(messages: list[ModelMessage], info: AgentInfo) -> list[StreamChunk]:
        tool_names = {t.name for t in info.function_tools}
        returned = _extract_tool_return_names(messages)
        # 顶层主 Agent：先委派 self 去改文件
        user_prompts = [
            getattr(p, "content", "")
            for m in messages
            for p in getattr(m, "parts", [])
            if getattr(p, "part_kind", None) == "user-prompt"
        ]
        is_parent = any("委派修改" in str(text) for text in user_prompts)
        if is_parent and "delegate_task" in tool_names:
            if "delegate_task" not in returned:
                return [
                    _tool_chunk(
                        "delegate_task",
                        {"agent_name": "self", "task": "请修复 calc.py 的减法为加法"},
                        "call_delegate_edit",
                    )
                ]
            return ["子 Agent 已完成修复并汇报。"]

        # 子 Agent (@self)：调用 edit_file 修改 calc.py
        if "edit_file" not in returned:
            return [
                _tool_chunk(
                    "edit_file",
                    {
                        "path": "calc.py",
                        "old_text": "return a - b",
                        "new_text": "return a + b",
                    },
                    "child_edit_1",
                )
            ]
        return ["子 Agent 已成功修改 calc.py。"]

    runner = AgentRunner(
        workspace_dir=workspace,
        global_skills_dir=global_skills,
        session_store=store,
        model_override=_make_stream_model(subagent_edit_model),
    )

    events1 = await _collect_events(runner.stream_user_message(session.id, "请委派修改 calc.py"))
    assert any(e["type"] == "approval_required" for e in events1)

    approval_evt = next(e for e in events1 if e["type"] == "approval_required")
    approvals = approval_evt["approvals"]
    assert len(approvals) == 1
    assert approvals[0]["tool_name"] == "edit_file"
    assert "self" in approvals[0]["agent_path"]
    assert "+    return a + b" in (approvals[0]["diff_preview"] or "")
    # 批准前磁盘文件不应变动
    assert "return a - b" in (workspace / "calc.py").read_text(encoding="utf-8")

    # 通过跨请求恢复审批，应成功恢复挂起的子 Agent 并完成修改
    events2 = await _collect_events(
        runner.stream_approval_resume(
            session.id,
            decisions=[{"tool_call_id": approvals[0]["tool_call_id"], "approved": True}],
        )
    )
    assert any(e["type"] == "text_delta" and "修复" in e["delta"] for e in events2)
    assert "return a + b" in (workspace / "calc.py").read_text(encoding="utf-8")


def test_subagent_delta_coalescing_and_error_formatting() -> None:
    """连续子 Agent 增量应自动合并避免 JSON 膨胀，且空消息异常必须输出明确错误类型。"""
    bucket: list[dict[str, Any]] = []
    _append_coalesced_subagent_event(
        bucket,
        {"parent_call_id": "p1", "kind": "thinking", "content": "第1段"},
    )
    _append_coalesced_subagent_event(
        bucket,
        {"parent_call_id": "p1", "kind": "thinking", "content": "第2段"},
    )
    assert len(bucket) == 1
    assert bucket[0]["content"] == "第1段第2段"

    msg = _format_run_error(NotImplementedError())
    assert "NotImplementedError" in msg
    assert len(msg) > 20
