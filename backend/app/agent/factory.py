"""Pydantic AI + Pydantic AI Harness 原生 Agent 工厂模块。

严格优先复用 SDK 既有能力：
- `DeepSeekProvider` / `OpenAIProvider` + `OpenAIChatModel`：接入 DeepSeek 与兼容端点
- `WindowsWorkspace` / `LocalWorkspace`：跨平台演示目录工作区
- `Coder`：文件读写、搜索、Shell 与仓库上下文
- `Permissions`：映射「编辑需审批（read-only）」与「全自动（full）」执行模式
- `Skills`：按 Workspace 优先、Global 兜底动态加载 `SKILL.md`
- `Thinking`：统一思考强度控制
- `SubAgents`：角色化子 Agent 委派与实时事件流透传
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pydantic_ai import Agent, DeferredToolRequests
from pydantic_ai.agent import EventStreamHandler
from pydantic_ai.capabilities import LocalWorkspace, Thinking, WindowsWorkspace
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.deepseek import DeepSeekProvider
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai_harness import Coder, Permissions, Skills, SubAgents
from pydantic_ai_harness.file_system import FileSystem
from pydantic_ai_harness.sub_agents import SubAgent

from app.config import AppSettings, ExecutionMode, ThinkingEffort
from app.schemas import SubagentDescriptor

# 对外展示的内置 Subagent 名册元数据
BUILTIN_SUBAGENTS: list[SubagentDescriptor] = [
    SubagentDescriptor(
        name="explorer",
        title="代码探索员",
        role="只读代码库调研",
        description="专注于快速遍历目录、搜索符号、阅读源码与提炼项目结构，绝不修改文件。",
        readonly=True,
    ),
    SubagentDescriptor(
        name="reviewer",
        title="代码审查官",
        role="只读质量与安全审查",
        description="从边界条件、缺陷风险、测试覆盖率与可读性角度对代码给出结构化审查报告。",
        readonly=True,
    ),
    SubagentDescriptor(
        name="self",
        title="编程子助手",
        role="独立上下文编程委派",
        description="以独立上下文窗口执行自包含子任务（遵循与主 Agent 一致的审批权限边界）。",
        readonly=False,
    ),
]

_MAIN_INSTRUCTIONS = """你是 ORION 编程助手，运行在受控的演示工作区中。
请遵循以下工作准则：
1. 默认使用清晰、简洁的中文与用户交流，并在回复中准确引用文件路径与行号。
2. 修改代码前先通过只读工具阅读相关文件与测试；所有读写与命令操作均限制在当前演示工作区内。
3. 当任务涉及独立的代码库调研或代码质量审查时，可主动通过 `delegate_task`
   委派给 `explorer`、`reviewer` 或 `self` 子 Agent。
4. 若当前存在匹配的 Skill，请按需加载并严格遵循其规范。
5. 如果用户的工具审批被拒绝，请尊重用户意见并根据拒绝理由调整方案，不要强行重复同一操作。"""

_EXPLORER_INSTRUCTIONS = """你是只读代码库探索专家（explorer）。
你的任务是高效检索并阅读演示工作区文件，梳理目录结构、关键函数签名、依赖关系与潜在缺陷，
最后返回一份简洁、准确、附带文件路径与行号的调研摘要。不要尝试修改任何文件。"""

_REVIEWER_INSTRUCTIONS = """你是严谨的代码审查专家（reviewer）。
请阅读目标源码与对应单元测试，围绕正确性、边界条件、异常处理、安全性与可维护性输出结构化审查意见，
指出具体文件与行号并给出可落地的修改建议。不要修改文件。"""


def build_workspace_capability(workspace_dir: Path) -> LocalWorkspace[Any] | WindowsWorkspace[Any]:
    """根据运行操作系统自动选用 WindowsWorkspace 或 LocalWorkspace。"""
    resolved = str(workspace_dir.resolve())
    if os.name == "nt":
        return WindowsWorkspace(resolved)
    return LocalWorkspace(resolved)


def resolve_model(
    app_settings: AppSettings,
    *,
    requested_model: str | None = None,
    thinking_effort: ThinkingEffort = "medium",
) -> Model:
    """构造 DeepSeek 或 OpenAI 兼容模型实例。

    DeepSeek 开放平台上 `deepseek-reasoner` 原生支持思考链（reasoning_content），
    当用户开启思考强度且当前使用 DeepSeek 端点时自动选择 `deepseek-reasoner`，
    关闭思考时使用 `deepseek-chat`。
    """
    api_key = app_settings.effective_api_key
    if not api_key:
        raise ValueError("尚未配置 API Key，请在 .env 中设置 DEEPSEEK_API_KEY 或在右上角设置中填写")

    base_url = app_settings.effective_base_url
    model_name = (requested_model or app_settings.effective_default_model).strip()

    if app_settings.is_deepseek_provider:
        # DeepSeek 官方端点：思考开启时优先匹配推理模型，关闭时匹配对话模型
        if thinking_effort != "off" and model_name == "deepseek-chat":
            model_name = "deepseek-reasoner"
        elif thinking_effort == "off" and model_name == "deepseek-reasoner":
            model_name = "deepseek-chat"
        provider = DeepSeekProvider(api_key=api_key, base_url=base_url)
        return OpenAIChatModel(model_name, provider=provider)

    # 其他 OpenAI 兼容接口（例如测试用 Gitee AI Qwen3-32B 等）
    provider = OpenAIProvider(api_key=api_key, base_url=base_url)
    return OpenAIChatModel(model_name, provider=provider)


def build_thinking_capability(thinking_effort: ThinkingEffort) -> Thinking:
    """将前端思考强度选项映射为 Pydantic AI 原生 Thinking 能力。"""
    if thinking_effort == "off":
        return Thinking(effort=False)
    return Thinking(effort=thinking_effort, summary=True)


def build_coding_agent(
    *,
    model: Model,
    workspace_dir: Path,
    global_skills_dir: Path,
    execution_mode: ExecutionMode,
    thinking_effort: ThinkingEffort,
    subagent_event_handler: EventStreamHandler[Any] | None = None,
) -> Agent[None, str | DeferredToolRequests]:
    """组装包含完整 Harness 能力的 Coding Agent。"""
    workspace_cap = build_workspace_capability(workspace_dir)
    permission_mode = "read-only" if execution_mode == "approve_edits" else "full"
    permissions_cap = Permissions(mode=permission_mode)
    thinking_cap = build_thinking_capability(thinking_effort)

    # 仅保留已存在的 Skill 目录，避免空目录引发异常；Workspace 同名优先覆盖 Global
    skill_dirs: list[str] = []
    workspace_skills_dir = (workspace_dir / ".agents" / "skills").resolve()
    if workspace_skills_dir.exists():
        skill_dirs.append(str(workspace_skills_dir))
    if global_skills_dir.exists():
        skill_dirs.append(str(global_skills_dir.resolve()))

    # 构造两个只读专业 Subagent（复用原生 FileSystem(read_only=True)）
    explorer_agent: Agent[None, str] = Agent(
        model,
        instructions=_EXPLORER_INSTRUCTIONS,
        capabilities=[
            workspace_cap,
            FileSystem(read_only=True),
        ],
    )
    reviewer_agent: Agent[None, str] = Agent(
        model,
        instructions=_REVIEWER_INSTRUCTIONS,
        capabilities=[
            workspace_cap,
            FileSystem(read_only=True),
        ],
    )

    subagents_cap = SubAgents(
        agents=[
            SubAgent(
                explorer_agent,
                name="explorer",
                description="只读代码库调研助手：快速搜索目录结构、阅读关键源码并汇报发现。",
                read_only=True,
                contain_errors=True,
            ),
            SubAgent(
                reviewer_agent,
                name="reviewer",
                description="只读代码审查专家：检查逻辑缺陷、边界条件、安全性与测试覆盖率。",
                read_only=True,
                contain_errors=True,
            ),
        ],
        include_self=True,
        shared_capabilities=[permissions_cap],
        event_stream_handler=subagent_event_handler,
        forward_deferred_calls=True,
        contain_errors=True,
    )

    capabilities: list[Any] = [
        workspace_cap,
        Coder(
            instructions=_MAIN_INSTRUCTIONS,
            sub_agents=False,
            repo_context=True,
            caching=False,
        ),
        subagents_cap,
        permissions_cap,
        thinking_cap,
    ]

    if skill_dirs:
        capabilities.append(
            Skills(
                skill_dirs,
                missing_directories="skip",
                duplicate_names="keep_first",
                read_files=True,
            )
        )

    return Agent(
        model,
        output_type=[str, DeferredToolRequests],
        capabilities=capabilities,
    )
