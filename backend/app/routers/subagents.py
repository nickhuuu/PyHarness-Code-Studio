"""Subagent 配置管理路由。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

from app.schemas import CreateSubagentRequest, SubagentDescriptor, UpdateSubagentRequest
from app.services.subagent_service import EditableSubagentScope, SubagentError, SubagentService

router = APIRouter(prefix="/api/subagents", tags=["subagents"])


@router.get("", response_model=list[SubagentDescriptor])
async def list_subagents(request: Request) -> list[SubagentDescriptor]:
    """列出全部全局、工作区及内置 self Subagent 定义。"""
    service: SubagentService = request.app.state.subagent_service
    return service.list_subagents()


@router.post("/{scope}", response_model=SubagentDescriptor, status_code=status.HTTP_201_CREATED)
async def create_subagent(
    scope: EditableSubagentScope,
    payload: CreateSubagentRequest,
    request: Request,
) -> SubagentDescriptor:
    """新建全局或工作区自定义 Subagent（以标准 Markdown 落盘）。"""
    service: SubagentService = request.app.state.subagent_service
    try:
        return service.create_subagent(scope, payload)
    except SubagentError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.patch("/{scope}/{name}", response_model=SubagentDescriptor)
async def update_subagent(
    scope: str,
    name: str,
    payload: UpdateSubagentRequest,
    request: Request,
) -> SubagentDescriptor:
    """更新 Subagent 的提示词、权限（只读/可读写）或启停开关。"""
    service: SubagentService = request.app.state.subagent_service
    try:
        return service.update_subagent(scope, name, payload)
    except SubagentError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{scope}/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subagent(
    scope: EditableSubagentScope,
    name: str,
    request: Request,
) -> None:
    """删除指定的自定义 Subagent 定义文件。"""
    service: SubagentService = request.app.state.subagent_service
    try:
        service.delete_subagent(scope, name)
    except SubagentError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
