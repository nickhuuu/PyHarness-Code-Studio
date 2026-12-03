"""演示工作区浏览路由。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from app.schemas import WorkspaceFileContent, WorkspaceNode
from app.services.workspace_service import WorkspaceError, WorkspaceService

router = APIRouter(prefix="/api/workspace", tags=["workspace"])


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
