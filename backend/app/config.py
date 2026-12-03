"""后端全局配置模块。

统一加载项目根目录 .env 配置，优先支持 DeepSeek 开放平台 API，
同时兼容标准 OpenAI 协议的自定义接口与模型配置，便于本地调试与评审复现。
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# 项目仓库根目录（ORI/）
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class AppSettings(BaseSettings):
    """应用运行配置。"""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 主推荐配置：DeepSeek 开放平台
    deepseek_api_key: str = Field(default="", description="DeepSeek 开放平台 API 密钥")
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com",
        description="DeepSeek OpenAI 兼容接口地址",
    )
    deepseek_default_model: str = Field(
        default="deepseek-chat",
        description="默认模型标识（deepseek-chat / deepseek-reasoner）",
    )

    # 可选兼容配置：其他 OpenAI 协议兼容接口（仅在未填写 DeepSeek Key 时回退使用）
    openai_api_key: str = Field(default="", description="可选 OpenAI 兼容接口密钥")
    openai_api_base: str = Field(default="", description="可选 OpenAI 兼容接口地址")
    openai_api_model: str = Field(default="", description="可选 OpenAI 兼容模型名称")

    workspace_dir: str = Field(
        default="./demo-workspace",
        description="演示编程工作区目录",
    )
    global_skills_dir: str = Field(
        default="./skills/global",
        description="全局 Skills 根目录",
    )
    global_agents_dir: str = Field(
        default="./agents",
        description="全局自定义 Subagent 定义目录（Markdown 格式）",
    )
    sessions_dir_path: str = Field(
        default="",
        description="可选自定义会话持久化目录（默认写入 backend/data/sessions）",
    )
    backend_host: str = Field(default="127.0.0.1")
    backend_port: int = Field(default=8000)

    def resolve_path(self, raw_path: str) -> Path:
        """将配置路径解析为绝对路径，支持 ~ 与相对仓库根目录路径。"""
        expanded = Path(raw_path).expanduser()
        if expanded.is_absolute():
            return expanded.resolve()
        return (PROJECT_ROOT / expanded).resolve()

    @property
    def effective_api_key(self) -> str:
        """返回当前生效的 API Key（优先 DeepSeek，其次回退 OpenAI 兼容配置）。"""
        return (self.deepseek_api_key or self.openai_api_key).strip()

    @property
    def effective_base_url(self) -> str:
        """返回当前生效的接口 Base URL。"""
        if self.deepseek_api_key.strip():
            return self.deepseek_base_url.strip() or "https://api.deepseek.com"
        if self.openai_api_key.strip() and self.openai_api_base.strip():
            return self.openai_api_base.strip()
        return self.deepseek_base_url.strip() or "https://api.deepseek.com"

    @property
    def effective_default_model(self) -> str:
        """返回当前生效的默认模型名称。"""
        if self.deepseek_api_key.strip():
            return self.deepseek_default_model.strip() or "deepseek-chat"
        if self.openai_api_key.strip() and self.openai_api_model.strip():
            return self.openai_api_model.strip()
        return self.deepseek_default_model.strip() or "deepseek-chat"

    @property
    def is_deepseek_provider(self) -> bool:
        """判断当前生效的接口是否为 DeepSeek 官方端点。"""
        return "deepseek.com" in self.effective_base_url.lower()

    @property
    def available_models(self) -> list[str]:
        """返回前端模型下拉列表候选值。"""
        models = ["deepseek-chat", "deepseek-reasoner"]
        current = self.effective_default_model
        if current and current not in models:
            models.insert(0, current)
        return models

    @property
    def workspace_path(self) -> Path:
        """返回演示工作区的绝对路径。"""
        return self.resolve_path(self.workspace_dir)

    @property
    def workspace_skills_path(self) -> Path:
        """返回当前演示工作区内置 Skills 目录路径。"""
        return self.workspace_path / ".agents" / "skills"

    @property
    def global_skills_path(self) -> Path:
        """返回全局 Skills 目录的绝对路径。"""
        return self.resolve_path(self.global_skills_dir)

    @property
    def global_agents_path(self) -> Path:
        """返回全局 Subagent Markdown 定义目录。"""
        return self.resolve_path(self.global_agents_dir)

    @property
    def workspace_agents_path(self) -> Path:
        """返回当前工作区内置 Subagent 定义目录。"""
        return self.workspace_path / ".agents" / "agents"

    @property
    def sessions_dir(self) -> Path:
        """返回本地会话持久化目录路径。"""
        if self.sessions_dir_path.strip():
            return self.resolve_path(self.sessions_dir_path)
        return (PROJECT_ROOT / "backend" / "data" / "sessions").resolve()


ExecutionMode = Literal["approve_edits", "full_auto"]
ThinkingEffort = Literal["off", "low", "medium", "high"]
SkillScope = Literal["global", "workspace"]

# 全局单例配置（测试中可通过 create_app 传入隔离配置）
settings = AppSettings()
