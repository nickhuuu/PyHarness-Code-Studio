"""Pydantic AI + Pydantic AI Harness 原生 Agent 工厂模块。

严格优先复用 SDK 既有能力：
- `DeepSeekProvider` / `OpenAIProvider` + `OpenAIChatModel`：接入 DeepSeek 与兼容端点
- `WindowsWorkspace` / `LocalWorkspace`：跨平台演示目录工作区
- `Coder`：文件读写、搜索、Shell 与仓库上下文
- `Permissions`：映射「编辑需审批（read-only）」与「全自动（full）」执行模式
- `Skills`：按 Workspace 优先、Global 兜底动态加载多文件 Skill 技能包（`read_files=True`）
- `Thinking`：统一思考强度控制
- `SubAgents`：动态加载可配置 Subagent 定义、透传实时事件流并共享 `DeferredStateStore`
"""

from __future__ import annotations

import os
import sys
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
from pydantic_ai_harness.shell import Shell
from pydantic_ai_harness.sub_agents import SubAgent
from pydantic_ai_harness.sub_agents._deferred import DeferredStateStore

from app.config import AppSettings, ExecutionMode, ThinkingEffort
from app.schemas import SubagentDescriptor

# 兜底默认 Subagent 描述（当磁盘目录尚未初始化时回退使用）
BUILTIN_SUBAGENTS: list[SubagentDescriptor] = [
    SubagentDescriptor(
        name="explorer",
        title="代码探索员",
        role="只读代码库调研",
        description="专注于快速遍历目录、搜索符号、阅读源码与提炼项目结构，绝不修改文件。",
        readonly=True,
        enabled=True,
        scope="global",
        instructions="你是只读代码库探索专家（explorer）。请高效阅读源码并汇报目录结构与关键函数，不要修改文件。",
    ),
    SubagentDescriptor(
        name="reviewer",
        title="代码审查官",
        role="只读质量与安全审查",
        description="从边界条件、缺陷风险、测试覆盖率与可读性角度对代码给出结构化审查报告。",
        readonly=True,
        enabled=True,
        scope="global",
        instructions="你是严谨的代码审查专家（reviewer）。请分析正确性、边界条件与测试覆盖率，不要修改文件。",
    ),
    SubagentDescriptor(
        name="self",
        title="编程子助手",
        role="独立上下文编程委派",
        description="以独立上下文窗口执行自包含子任务（遵循与主 Agent 一致的审批权限边界）。",
        readonly=False,
        enabled=True,
        scope="builtin",
        instructions="复用主 Agent 的完整 Coder 能力与审批权限边界执行独立子任务。",
    ),
]

_MAIN_INSTRUCTIONS = """你是 ORION 编程助手，运行在受控的工作区中。
请遵循以下工作准则：
1. 默认使用清晰、简洁的中文与用户交流，并在回复中准确引用文件路径与行号。
2. 修改代码前先通过只读工具阅读相关文件与测试；所有读写与命令操作均限制在当前工作区内。
3. 当任务涉及独立的代码库调研、代码质量审查或专项测试编写时，可主动通过 `delegate_task`
   委派给已启用的子 Agent（如 `explorer`、`reviewer`、`test-writer` 或 `self`）。
4. 若当前存在匹配的 Skill，请先加载其 `SKILL.md`；若含 `references/` 或 `scripts/`，
   可按需阅读参考文件并通过命令执行对应检查脚本。
5. 如果用户的工具审批被拒绝，请尊重用户意见并根据拒绝理由调整方案，不要强行重复同一操作。"""


def build_workspace_capability(workspace_dir: Path) -> LocalWorkspace[Any] | WindowsWorkspace[Any]:
    """根据运行操作系统自动选用 WindowsWorkspace 或 LocalWorkspace，并注入当前 venv PATH。"""
    resolved = str(workspace_dir.resolve())
    venv_bin = str(Path(sys.executable).resolve().parent)
    current_path = os.environ.get("PATH", "")
    merged_path = f"{venv_bin}{os.pathsep}{current_path}" if current_path else venv_bin
    env = {"PATH": merged_path}
    if os.name == "nt":
        return WindowsWorkspace(resolved, env=env)
    return LocalWorkspace(resolved, env=env)


def resolve_effective_model_name(
    app_settings: AppSettings,
    *,
    requested_model: str | None = None,
    thinking_effort: ThinkingEffort = "medium",
) -> str:
    """计算当前轮次实际生效的模型标识（供后端路由与前端徽标透显）。"""
    model_name = (requested_model or app_settings.effective_default_model).strip()
    if app_settings.is_deepseek_provider:
        if thinking_effort != "off" and model_name == "deepseek-chat":
            return "deepseek-reasoner"
        if thinking_effort == "off" and model_name == "deepseek-reasoner":
            return "deepseek-chat"
    return model_name


def resolve_model(
    app_settings: AppSettings,
    *,
    requested_model: str | None = None,
    thinking_effort: ThinkingEffort = "medium",
) -> tuple[Model, str]:
    """构造 DeepSeek 或 OpenAI 兼容模型实例，同时返回实际生效的模型名称。"""
    api_key = app_settings.effective_api_key
    if not api_key:
        raise ValueError("尚未配置 API Key，请在 .env 中设置 DEEPSEEK_API_KEY 或在右上角设置中填写")

    base_url = app_settings.effective_base_url
    effective_name = resolve_effective_model_name(
        app_settings,
        requested_model=requested_model,
        thinking_effort=thinking_effort,
    )

    if app_settings.is_deepseek_provider:
        provider = DeepSeekProvider(api_key=api_key, base_url=base_url)
        return OpenAIChatModel(effective_name, provider=provider), effective_name

    provider = OpenAIProvider(api_key=api_key, base_url=base_url)
    return OpenAIChatModel(effective_name, provider=provider), effective_name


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
    subagent_definitions: list[SubagentDescriptor] | None = None,
    include_self_subagent: bool = True,
    subagent_event_handler: EventStreamHandler[Any] | None = None,
    deferred_state_store: DeferredStateStore | None = None,
) -> Agent[None, str | DeferredToolRequests]:
    """组装包含完整 Harness 能力的 Coding Agent。"""
    workspace_cap = build_workspace_capability(workspace_dir)
    permission_mode = "read-only" if execution_mode == "approve_edits" else "full"
    permissions_cap = Permissions(mode=permission_mode)
    thinking_cap = build_thinking_capability(thinking_effort)

    # 仅保留已存在的 Skill 目录，Workspace 同名优先覆盖 Global
    skill_dirs: list[str] = []
    workspace_skills_dir = (workspace_dir / ".agents" / "skills").resolve()
    if workspace_skills_dir.exists():
        skill_dirs.append(str(workspace_skills_dir))
    if global_skills_dir.exists():
        skill_dirs.append(str(global_skills_dir.resolve()))

    # 动态构造已启用的子 Agent 列表（支持只读与可读写两类权限）
    defs = (
        subagent_definitions
        if subagent_definitions is not None
        else [d for d in BUILTIN_SUBAGENTS if d.scope != "builtin"]
    )
    sub_agents_list: list[SubAgent[None]] = []
    for item in defs:
        if not item.enabled or item.name == "self":
            continue
        child_caps: list[Any] = [workspace_cap]
        if item.readonly:
            child_caps.append(FileSystem(read_only=True))
        else:
            child_caps.extend([FileSystem(read_only=False), Shell()])

        child_agent: Agent[None, str] = Agent(
            model,
            instructions=item.instructions or f"你是专项子助手 {item.title}：{item.description}",
            capabilities=child_caps,
        )
        sub_agents_list.append(
            SubAgent(
                child_agent,
                name=item.name,
                description=item.description or item.title,
                read_only=item.readonly,
                contain_errors=True,
            )
        )

    capabilities: list[Any] = [
        workspace_cap,
        Coder(
            instructions=_MAIN_INSTRUCTIONS,
            sub_agents=False,
            repo_context=True,
            caching=False,
        ),
        permissions_cap,
        thinking_cap,
    ]

    if sub_agents_list or include_self_subagent:
        capabilities.append(
            SubAgents(
                agents=sub_agents_list,
                include_self=include_self_subagent,
                shared_capabilities=[permissions_cap],
                event_stream_handler=subagent_event_handler,
                forward_deferred_calls=True,
                deferred_state_store=deferred_state_store,
                contain_errors=True,
            )
        )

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
