"""演示工作区浏览、动态切换、一键重置与 Git 变更安全回滚路由。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from app.agent.runner import AgentRunner
from app.routers.settings import _build_status
from app.schemas import (
    GitFileChangeItem,
    GitFileDiffResponse,
    RevertChangeRequest,
    RevertChangeResponse,
    SettingsStatusResponse,
    SwitchWorkspaceRequest,
    WorkspaceFileContent,
    WorkspaceNode,
    WorkspacePreset,
)
from app.services.git_change_service import GitChangeError, GitChangeService
from app.services.session_store import SessionStore
from app.services.skill_service import SkillService
from app.services.subagent_service import SubagentService
from app.services.workspace_service import WorkspaceError, WorkspaceService

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


def _assert_workspace_mutable(request: Request) -> None:
    """P0 状态一致性校验：存在执行中任务或待审批工具调用时禁止切换/重置工作区。"""
    agent_runner: AgentRunner = request.app.state.agent_runner
    session_store: SessionStore = request.app.state.session_store
    if agent_runner.is_busy or session_store.has_any_pending_approval():
        raise HTTPException(
            status_code=409,
            detail=(
                "当前存在正在执行的任务或待审批工具调用，为避免恢复到错误工作区，"
                "请先完成审批或停止生成后再切换/重置工作区。"
            ),
        )


@router.get("/presets", response_model=list[WorkspacePreset])
async def list_workspace_presets(request: Request) -> list[WorkspacePreset]:
    """返回可用的预置演示工作区列表及当前激活状态。"""
    service: WorkspaceService = request.app.state.workspace_service
    return service.list_presets()


@router.post("/switch", response_model=SettingsStatusResponse)
async def switch_active_workspace(
    payload: SwitchWorkspaceRequest,
    request: Request,
) -> SettingsStatusResponse:
    """动态切换活跃工作区，并原子联动刷新 Skill、Subagent、Git 变更追踪与 AgentRunner。"""
    _assert_workspace_mutable(request)
    workspace_service: WorkspaceService = request.app.state.workspace_service
    skill_service: SkillService = request.app.state.skill_service
    subagent_service: SubagentService = request.app.state.subagent_service
    git_change_service: GitChangeService = request.app.state.git_change_service
    agent_runner: AgentRunner = request.app.state.agent_runner

    try:
        new_root = workspace_service.switch_workspace(
            preset_id=payload.preset_id,
            custom_path=payload.custom_path,
        )
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    skill_service.set_workspace_dir(new_root / ".agents" / "skills")
    subagent_service.set_workspace_dir(new_root / ".agents" / "agents")
    git_change_service.set_workspace_dir(new_root)
    agent_runner.set_workspace_dir(new_root)
    return _build_status(request)


@router.post("/reset", response_model=list[WorkspaceNode])
async def reset_demo_workspace(request: Request) -> list[WorkspaceNode]:
    """一键将内置演示工作区恢复到初始演示状态，便于反复复现审批与修复流程。"""
    _assert_workspace_mutable(request)
    service: WorkspaceService = request.app.state.workspace_service
    git_change_service: GitChangeService = request.app.state.git_change_service
    try:
        service.reset_current_demo()
        git_change_service.clear_baseline()
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return service.list_tree()


@router.get("/tree", response_model=list[WorkspaceNode])
async def get_workspace_tree(request: Request) -> list[WorkspaceNode]:
    """获取演示工作区的实时文件目录树。"""
    service: WorkspaceService = request.app.state.workspace_service
    return service.list_tree()


@router.get("/file", response_model=WorkspaceFileContent)
async def get_workspace_file(
    request: Request,
    path: str = Query(..., description="相对于演示工作区根目录的文件路径"),
) -> WorkspaceFileContent:
    """只读预览演示工作区中的指定源码文件。"""
    service: WorkspaceService = request.app.state.workspace_service
    try:
        return service.read_file(path)
    except WorkspaceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/changes", response_model=list[GitFileChangeItem])
async def list_workspace_changes(request: Request) -> list[GitFileChangeItem]:
    """获取当前工作区的 Git 变更文件总览（含 Agent 修改标记与用户原修改保护标记）。"""
    git_service: GitChangeService = request.app.state.git_change_service
    return git_service.list_changes()


@router.get("/changes/diff", response_model=GitFileDiffResponse)
async def get_workspace_change_diff(
    request: Request,
    path: str = Query(..., description="相对于当前工作区根目录的变更文件路径"),
) -> GitFileDiffResponse:
    """获取指定变更文件的文件级 Unified Diff。"""
    git_service: GitChangeService = request.app.state.git_change_service
    try:
        return git_service.get_file_diff_response(path)
    except GitChangeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/changes/revert", response_model=RevertChangeResponse)
async def revert_workspace_changes(
    payload: RevertChangeRequest,
    request: Request,
) -> RevertChangeResponse:
    """安全回滚 Agent 产生的变更（绝不覆盖用户原有未提交修改）。"""
    _assert_workspace_mutable(request)
    git_service: GitChangeService = request.app.state.git_change_service
    try:
        if payload.scope == "agent_only":
            reverted = git_service.revert_agent_changes()
        elif payload.path:
            reverted = [git_service.revert_file(payload.path)]
        else:
            raise GitChangeError("请指定需要回滚的文件路径或选择回滚本次 Agent 变更")
    except GitChangeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return RevertChangeResponse(
        reverted_files=reverted,
        remaining_changes=git_service.list_changes(),
    )
