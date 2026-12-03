"""FastAPI 应用入口模块。

通过 `create_app()` 工厂装配配置、服务实例与路由，兼顾生产运行与测试隔离。
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.agent.runner import AgentRunner
from app.config import PROJECT_ROOT, AppSettings
from app.config import settings as default_settings
from app.routers import chat, settings, skills, subagents, workspace
from app.services.git_change_service import GitChangeService
from app.services.session_store import SessionStore
from app.services.skill_service import SkillService
from app.services.subagent_service import SubagentService
from app.services.workspace_service import PresetSpec, WorkspaceService


def create_app(app_settings: AppSettings | None = None) -> FastAPI:
    """创建并装配 FastAPI 应用实例。"""
    cfg = app_settings or default_settings

    # 确保演示工作区与 Skills 根目录存在
    cfg.workspace_path.mkdir(parents=True, exist_ok=True)
    cfg.global_skills_path.mkdir(parents=True, exist_ok=True)
    cfg.workspace_skills_path.mkdir(parents=True, exist_ok=True)

    app = FastAPI(
        title="ORION Coding Agent API",
        description="基于 Pydantic AI 与 Pydantic AI Harness 的轻量级本地编程代理后端",
        version="0.1.0",
    )

    # 本地前端开发服务器跨域支持
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    session_store = SessionStore(
        base_dir=cfg.sessions_dir,
        default_model=cfg.effective_default_model,
    )
    skill_service = SkillService(
        global_dir=cfg.global_skills_path,
        workspace_dir=cfg.workspace_skills_path,
    )
    subagent_service = SubagentService(
        global_dir=cfg.global_agents_path,
        workspace_dir=cfg.workspace_agents_path,
    )
    presets = [
        PresetSpec(
            id="demo-workspace",
            name="demo-workspace · 计算与统计库",
            path=PROJECT_ROOT / "demo-workspace",
            description=(
                "预置 Python 计算库（含边界缺陷与规范校验 Skill），"
                "适合体验 Diff 审批与 TDD 修复。"
            ),
            resettable=True,
        ),
        PresetSpec(
            id="demo-todo-app",
            name="demo-todo-app · 任务管理器",
            path=PROJECT_ROOT / "demo-todo-app",
            description=(
                "第二演示工作区（含独立 Todo 领域 Skill 与专属 Subagent），"
                "适合对比多工作区切换。"
            ),
            resettable=True,
        ),
    ]
    workspace_service = WorkspaceService(
        cfg.workspace_path,
        project_root=PROJECT_ROOT,
        presets=presets,
    )
    git_change_service = GitChangeService(cfg.workspace_path)
    agent_runner = AgentRunner(
        workspace_dir=cfg.workspace_path,
        global_skills_dir=cfg.global_skills_path,
        session_store=session_store,
        subagent_service=subagent_service,
        git_change_service=git_change_service,
        app_settings=cfg,
    )

    app.state.settings = cfg
    app.state.session_store = session_store
    app.state.skill_service = skill_service
    app.state.subagent_service = subagent_service
    app.state.workspace_service = workspace_service
    app.state.git_change_service = git_change_service
    app.state.agent_runner = agent_runner

    app.include_router(settings.router)
    app.include_router(workspace.router)
    app.include_router(skills.router)
    app.include_router(subagents.router)
    app.include_router(chat.router)

    @app.get("/api/health")
    async def health_check() -> dict[str, str]:
        """健康检查接口。"""
        return {"status": "ok"}

    return app


app = create_app()
