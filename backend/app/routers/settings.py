"""系统状态与模型配置路由。"""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.config import AppSettings
from app.schemas import SettingsStatusResponse, UpdateSettingsRequest
from app.services.subagent_service import SubagentService

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _mask_key(api_key: str) -> str:
    """脱敏显示 API Key，仅保留前缀与末四位。"""
    cleaned = api_key.strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return "*" * len(cleaned)
    return f"{cleaned[:4]}••••{cleaned[-4:]}"


def _build_status(request: Request) -> SettingsStatusResponse:
    """构建前端所需的配置、工作区预设与实时 Subagent 名册状态对象。"""
    cfg: AppSettings = request.app.state.settings
    subagent_service: SubagentService = request.app.state.subagent_service
    workspace_service = request.app.state.workspace_service
    key = cfg.effective_api_key
    return SettingsStatusResponse(
        api_key_configured=bool(key),
        api_key_masked=_mask_key(key),
        base_url=cfg.effective_base_url,
        default_model=cfg.effective_default_model,
        available_models=cfg.available_models,
        workspace_dir=str(workspace_service.root),
        workspace_name=workspace_service.root.name,
        workspace_resettable=getattr(workspace_service, "is_resettable", lambda: False)(),
        workspace_presets=getattr(workspace_service, "list_presets", lambda: [])(),
        global_skills_dir=str(cfg.global_skills_path),
        workspace_skills_dir=str(workspace_service.root / ".agents" / "skills"),
        subagents=subagent_service.list_subagents(),
    )


@router.get("", response_model=SettingsStatusResponse)
async def get_settings_status(request: Request) -> SettingsStatusResponse:
    """返回当前 API Key 配置状态、工作区目录、Skill 路径与 Subagent 名册。"""
    return _build_status(request)


@router.patch("", response_model=SettingsStatusResponse)
async def update_runtime_settings(
    payload: UpdateSettingsRequest,
    request: Request,
) -> SettingsStatusResponse:
    """支持在运行期于页面内更新 API Key / Base URL / 默认模型（仅驻留内存，不落盘）。"""
    cfg: AppSettings = request.app.state.settings
    if payload.deepseek_api_key is not None:
        cfg.deepseek_api_key = payload.deepseek_api_key.strip()
    if payload.deepseek_base_url is not None and payload.deepseek_base_url.strip():
        cfg.deepseek_base_url = payload.deepseek_base_url.strip()
    if payload.default_model is not None and payload.default_model.strip():
        cfg.deepseek_default_model = payload.default_model.strip()
    return _build_status(request)
