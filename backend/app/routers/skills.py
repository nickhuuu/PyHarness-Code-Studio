"""全局与工作区 Skills 管理路由。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request, status

from app.config import SkillScope
from app.schemas import (
    CreateSkillRequest,
    SaveSkillFileRequest,
    SkillDetail,
    SkillFileContent,
    SkillItem,
    UpdateSkillRequest,
)
from app.services.skill_service import SkillError, SkillService

router = APIRouter(prefix="/api/skills", tags=["skills"])


@router.get("", response_model=list[SkillItem])
async def list_all_skills(request: Request) -> list[SkillItem]:
    """列出全部 Global 与 Workspace Skills（含覆盖状态标记）。"""
    service: SkillService = request.app.state.skill_service
    return service.list_skills()


@router.get("/{scope}/{slug}", response_model=SkillDetail)
async def get_skill_detail(
    scope: SkillScope,
    slug: str,
    request: Request,
) -> SkillDetail:
    """获取单个 Skill 的完整 Markdown 与元数据详情。"""
    service: SkillService = request.app.state.skill_service
    try:
        return service.get_skill(scope, slug)
    except SkillError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{scope}", response_model=SkillDetail, status_code=status.HTTP_201_CREATED)
async def create_new_skill(
    scope: SkillScope,
    payload: CreateSkillRequest,
    request: Request,
) -> SkillDetail:
    """在指定来源（global / workspace）下新建一个 Skill。"""
    service: SkillService = request.app.state.skill_service
    try:
        return service.create_skill(scope, payload)
    except SkillError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/{scope}/{slug}", response_model=SkillDetail)
async def update_existing_skill(
    scope: SkillScope,
    slug: str,
    payload: UpdateSkillRequest,
    request: Request,
) -> SkillDetail:
    """校验并保存编辑后的 SKILL.md 内容，下一轮 Agent 对话即时生效。"""
    service: SkillService = request.app.state.skill_service
    try:
        return service.update_skill(scope, slug, payload.raw_content)
    except SkillError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{scope}/{slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_existing_skill(
    scope: SkillScope,
    slug: str,
    request: Request,
) -> None:
    """删除指定来源下的 Skill 目录。"""
    service: SkillService = request.app.state.skill_service
    try:
        service.delete_skill(scope, slug)
    except SkillError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{scope}/{slug}/files", response_model=SkillFileContent)
async def read_skill_extra_file(
    scope: SkillScope,
    slug: str,
    request: Request,
    path: str = Query(..., description="Skill 目录内的相对文件路径，例如 scripts/static_audit.py"),
) -> SkillFileContent:
    """读取 Skill 附属脚本或参考模板文件。"""
    service: SkillService = request.app.state.skill_service
    try:
        return service.read_skill_file(scope, slug, path)
    except SkillError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.put("/{scope}/{slug}/files", response_model=SkillFileContent)
async def save_skill_extra_file(
    scope: SkillScope,
    slug: str,
    payload: SaveSkillFileRequest,
    request: Request,
) -> SkillFileContent:
    """创建或更新 Skill 附属脚本或参考文件。"""
    service: SkillService = request.app.state.skill_service
    try:
        return service.save_skill_file(scope, slug, payload.relative_path, payload.content)
    except SkillError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/{scope}/{slug}/files", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill_extra_file(
    scope: SkillScope,
    slug: str,
    request: Request,
    path: str = Query(..., description="待删除的附属文件相对路径"),
) -> None:
    """删除 Skill 目录下的单个附属文件。"""
    service: SkillService = request.app.state.skill_service
    try:
        service.delete_skill_file(scope, slug, path)
    except SkillError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
