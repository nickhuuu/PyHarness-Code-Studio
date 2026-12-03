"""后端 REST 与 SSE 协议的数据模型定义。

统一约束前后端交互契约，涵盖会话、流式事件、工具审批、多文件 Skill 技能包、
可配置 Subagent 名册以及多演示工作区动态切换接口。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.config import ExecutionMode, SkillScope, ThinkingEffort

SubagentScope = Literal["global", "workspace", "builtin"]


class SubagentDescriptor(BaseModel):
    """对外展示与配置的 Subagent 完整定义。"""

    name: str
    title: str
    description: str
    role: str
    readonly: bool = False
    enabled: bool = True
    scope: SubagentScope = "global"
    instructions: str = ""
    file_path: str | None = None
    overridden_by_workspace: bool = False


class CreateSubagentRequest(BaseModel):
    """新建自定义 Subagent 请求体。"""

    name: str = Field(..., min_length=1, max_length=48, pattern=r"^[a-z0-9][a-z0-9-_]*$")
    title: str = Field(..., min_length=1, max_length=60)
    role: str = Field(default="专项协作子助手", max_length=80)
    description: str = Field(..., min_length=1, max_length=300)
    readonly: bool = True
    enabled: bool = True
    instructions: str = Field(..., min_length=1)


class UpdateSubagentRequest(BaseModel):
    """更新 Subagent 属性与 System Prompt 的请求体。"""

    title: str | None = None
    role: str | None = None
    description: str | None = None
    readonly: bool | None = None
    enabled: bool | None = None
    instructions: str | None = None


class WorkspacePreset(BaseModel):
    """可切换的工作区预设项。"""

    id: str
    name: str
    path: str
    description: str
    resettable: bool = False
    active: bool = False


class SwitchWorkspaceRequest(BaseModel):
    """切换当前活跃工作区请求体（支持预设 ID 或自定义本地目录路径）。"""

    preset_id: str | None = None
    custom_path: str | None = None


class SettingsStatusResponse(BaseModel):
    """系统配置与 DeepSeek 连接状态响应。"""

    api_key_configured: bool
    api_key_masked: str
    base_url: str
    default_model: str
    available_models: list[str]
    workspace_dir: str
    workspace_name: str
    workspace_resettable: bool = False
    workspace_presets: list[WorkspacePreset] = Field(default_factory=list)
    global_skills_dir: str
    workspace_skills_dir: str
    subagents: list[SubagentDescriptor]


class UpdateSettingsRequest(BaseModel):
    """运行期更新 API Key 或 Base URL 的请求体（仅保存在当前进程内存，不写入代码仓库）。"""

    deepseek_api_key: str | None = None
    deepseek_base_url: str | None = None
    default_model: str | None = None


class CreateSessionRequest(BaseModel):
    """新建会话请求体。"""

    title: str | None = None
    execution_mode: ExecutionMode = "approve_edits"
    thinking_effort: ThinkingEffort = "medium"
    model: str | None = None


class UpdateSessionRequest(BaseModel):
    """更新会话元信息（标题、模式、思考强度、模型）的请求体。"""

    title: str | None = None
    execution_mode: ExecutionMode | None = None
    thinking_effort: ThinkingEffort | None = None
    model: str | None = None


class PendingApprovalItem(BaseModel):
    """单个待用户审批的工具调用请求（支持标识来自子 Agent 的转发审批）。"""

    tool_call_id: str
    tool_name: str
    args: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""
    category: Literal["file_edit", "file_write", "shell", "other"] = "other"
    diff_preview: str | None = None
    target_path: str | None = None
    command: str | None = None
    agent_path: list[str] = Field(default_factory=list)


class ChatMessageRecord(BaseModel):
    """面向前端渲染的会话展示记录（与 Pydantic AI 原始消息历史互补）。"""

    id: str
    role: Literal["user", "assistant"]
    content: str = ""
    thinking: str = ""
    thinking_ms: int = 0
    resolved_model: str | None = None
    execution_mode: ExecutionMode | None = None
    thinking_effort: ThinkingEffort | None = None
    tool_calls: list[dict[str, Any]] = Field(default_factory=list)
    subagents: list[dict[str, Any]] = Field(default_factory=list)
    pending_approvals: list[PendingApprovalItem] = Field(default_factory=list)
    usage: dict[str, Any] | None = None
    created_at: datetime


class SessionSummary(BaseModel):
    """会话列表摘要项。"""

    id: str
    title: str
    execution_mode: ExecutionMode
    thinking_effort: ThinkingEffort
    model: str
    has_pending_approval: bool = False
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class SessionDetail(SessionSummary):
    """完整会话详情（包含展示消息列表与待审批项）。"""

    messages: list[ChatMessageRecord] = Field(default_factory=list)
    pending_approvals: list[PendingApprovalItem] = Field(default_factory=list)


class SendMessageRequest(BaseModel):
    """发送用户消息请求体。"""

    content: str = Field(..., min_length=1, description="用户输入的自然语言指令")
    execution_mode: ExecutionMode | None = None
    thinking_effort: ThinkingEffort | None = None
    model: str | None = None


class ApprovalDecisionItem(BaseModel):
    """单个工具调用的审批决策。"""

    tool_call_id: str
    approved: bool
    message: str | None = Field(
        default=None,
        description="拒绝或批准时可选附带的说明，会作为反馈提供给 Agent",
    )


class SubmitApprovalRequest(BaseModel):
    """提交审批决策以恢复挂起运行的请求体。"""

    decisions: list[ApprovalDecisionItem] = Field(..., min_length=1)


class SkillItem(BaseModel):
    """Skill 列表条目元数据。"""

    slug: str
    name: str
    description: str
    scope: SkillScope
    file_path: str
    relative_path: str
    overridden_by_workspace: bool = False
    preview: str = ""
    extra_files_count: int = 0
    updated_at: datetime


class SkillDetail(SkillItem):
    """Skill 完整内容（原始 Markdown + 解析后的正文与附属脚本/参考文件列表）。"""

    raw_content: str
    body: str
    frontmatter: dict[str, Any] = Field(default_factory=dict)
    extra_files: list[str] = Field(default_factory=list)


class SkillFileContent(BaseModel):
    """Skill 附属文件（如 scripts/*.py、references/*.md）的内容响应。"""

    relative_path: str
    content: str
    language: str
    size: int


class SaveSkillFileRequest(BaseModel):
    """创建或更新 Skill 附属文件的请求体。"""

    relative_path: str = Field(..., min_length=1, max_length=160)
    content: str = Field(default="")


class CreateSkillRequest(BaseModel):
    """新建 Skill 请求体。"""

    slug: str = Field(..., min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9-_]*$")
    name: str = Field(..., min_length=1, max_length=80)
    description: str = Field(..., min_length=1, max_length=400)
    body: str = Field(default="# Skill 指南\n\n请在此编写该 Skill 的触发场景与执行步骤。\n")


class UpdateSkillRequest(BaseModel):
    """保存编辑后的 SKILL.md 请求体。"""

    raw_content: str = Field(..., min_length=1)


class WorkspaceNode(BaseModel):
    """工作区目录树节点。"""

    name: str
    path: str
    kind: Literal["file", "directory"]
    size: int | None = None
    children: list[WorkspaceNode] = Field(default_factory=list)


class WorkspaceFileContent(BaseModel):
    """工作区文件只读预览响应。"""

    path: str
    name: str
    content: str
    size: int
    language: str


class GitFileChangeItem(BaseModel):
    """工作区单个文件的 Git 变更摘要。"""

    path: str
    status: Literal["modified", "added", "deleted", "untracked"]
    additions: int = 0
    deletions: int = 0
    agent_modified: bool = False
    had_user_edits_before_agent: bool = False
    safe_to_revert: bool = False


class GitFileDiffResponse(BaseModel):
    """工作区单个文件的 Unified Diff 详情。"""

    path: str
    status: Literal["modified", "added", "deleted", "untracked"]
    diff: str
    agent_modified: bool = False
    had_user_edits_before_agent: bool = False
    safe_to_revert: bool = False


class RevertChangeRequest(BaseModel):
    """安全回滚请求体：指定单个文件路径，或批量回滚仅由 Agent 修改的文件。"""

    path: str | None = None
    scope: Literal["file", "agent_only"] = "file"


class RevertChangeResponse(BaseModel):
    """安全回滚执行结果。"""

    reverted_files: list[str] = Field(default_factory=list)
    remaining_changes: list[GitFileChangeItem] = Field(default_factory=list)
