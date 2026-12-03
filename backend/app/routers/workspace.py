"""演示工作区浏览、动态切换与一键重置路由。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from app.agent.runner import AgentRunner
from app.routers.settings import _build_status
from app.schemas import (
    SettingsStatusResponse,
    SwitchWorkspaceRequest,
    WorkspaceFileContent,
    WorkspaceNode,
    WorkspacePreset,
)
from app.services.skill_service import SkillService
from app.services.subagent_service import SubagentService
from app.services.workspace_service import WorkspaceError, WorkspaceService

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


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
    """动态切换活跃工作区，并原子联动刷新 Skill、Subagent 与 AgentRunner 沙箱目录。"""
    workspace_service: WorkspaceService = request.app.state.workspace_service
    skill_service: SkillService = request.app.state.skill_service
    subagent_service: SubagentService = request.app.state.subagent_service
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
    agent_runner.set_workspace_dir(new_root)
    return _build_status(request)


@router.post("/reset", response_model=list[WorkspaceNode])
async def reset_demo_workspace(request: Request) -> list[WorkspaceNode]:
    """一键将内置演示工作区恢复到初始演示状态，便于反复复现审批与修复流程。"""
    service: WorkspaceService = request.app.state.workspace_service
    try:
        service.reset_current_demo()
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
