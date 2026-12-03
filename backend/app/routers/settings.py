"""系统状态与模型配置路由。"""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.agent.factory import BUILTIN_SUBAGENTS
from app.config import AppSettings
from app.schemas import SettingsStatusResponse, UpdateSettingsRequest

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _mask_key(api_key: str) -> str:
    """脱敏显示 API Key，仅保留前缀与末四位。"""
    cleaned = api_key.strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return "*" * len(cleaned)
    return f"{cleaned[:4]}••••{cleaned[-4:]}"


def _build_status(cfg: AppSettings) -> SettingsStatusResponse:
    """构建前端所需的配置与 Subagent 名册状态对象。"""
    key = cfg.effective_api_key
    return SettingsStatusResponse(
        api_key_configured=bool(key),
        api_key_masked=_mask_key(key),
        base_url=cfg.effective_base_url,
        default_model=cfg.effective_default_model,
        available_models=cfg.available_models,
        workspace_dir=str(cfg.workspace_path),
        global_skills_dir=str(cfg.global_skills_path),
        workspace_skills_dir=str(cfg.workspace_skills_path),
        subagents=BUILTIN_SUBAGENTS,
    )


@router.get("", response_model=SettingsStatusResponse)
async def get_settings_status(request: Request) -> SettingsStatusResponse:
    """返回当前 API Key 配置状态、工作区目录、Skill 路径与 Subagent 名册。"""
    cfg: AppSettings = request.app.state.settings
    return _build_status(cfg)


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
    return _build_status(cfg)
