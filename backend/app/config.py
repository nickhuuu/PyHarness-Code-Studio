"""后端全局配置模块。

统一加载项目根目录 .env 配置，解析演示工作区路径、全局 Skills 目录
以及 DeepSeek API 连接参数，同时支持运行期覆盖 API 密钥以便本地调试。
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

    deepseek_api_key: str = Field(default="", description="DeepSeek 开放平台 API 密钥")
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com",
        description="DeepSeek OpenAI 兼容接口地址",
    )
    deepseek_default_model: str = Field(
        default="deepseek-chat",
        description="默认模型标识（deepseek-chat / deepseek-reasoner）",
    )
    workspace_dir: str = Field(
        default="./demo-workspace",
        description="演示编程工作区目录",
    )
    global_skills_dir: str = Field(
        default="./skills/global",
        description="全局 Skills 根目录",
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
    def sessions_dir(self) -> Path:
        """返回本地会话持久化目录路径。"""
        return (PROJECT_ROOT / "backend" / "data" / "sessions").resolve()


ExecutionMode = Literal["approve_edits", "full_auto"]
ThinkingEffort = Literal["off", "low", "medium", "high"]
SkillScope = Literal["global", "workspace"]

# 全局单例配置（测试中可通过依赖覆盖替换）
settings = AppSettings()
