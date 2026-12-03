"""FastAPI 路由层集成测试（TDD 先行）。"""

from __future__ import annotations

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import AppSettings
from app.main import create_app
from app.schemas import PendingApprovalItem


@pytest.mark.asyncio
async def test_settings_workspace_and_skills_endpoints(tmp_path: Path) -> None:
    """验证配置状态、工作区目录树、Skills CRUD 与会话基础 REST 接口。"""
    workspace = tmp_path / "demo-ws"
    workspace.mkdir()
    (workspace / "hello.py").write_text("print('hi')\n", encoding="utf-8")

    global_skills = tmp_path / "global-skills"
    global_skills.mkdir()

    custom_settings = AppSettings(
        deepseek_api_key="",
        workspace_dir=str(workspace),
        global_skills_dir=str(global_skills),
        sessions_dir_path=str(tmp_path / "sessions"),
    )
    app = create_app(custom_settings)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. 系统状态
        res = await client.get("/api/settings")
        assert res.status_code == 200
        body = res.json()
        assert body["api_key_configured"] is False
        assert len(body["subagents"]) >= 2

        # 2. 工作区浏览
        tree_res = await client.get("/api/workspace/tree")
        assert tree_res.status_code == 200
        assert any(node["name"] == "hello.py" for node in tree_res.json())

        file_res = await client.get("/api/workspace/file", params={"path": "hello.py"})
        assert file_res.status_code == 200
        assert "print('hi')" in file_res.json()["content"]

        # 3. Skills 创建、查询与更新
        create_skill_res = await client.post(
            "/api/skills/workspace",
            json={
                "slug": "unit-test-rule",
                "name": "unit-test-rule",
                "description": "测试规范",
                "body": "# 单元测试规范",
            },
        )
        assert create_skill_res.status_code == 201
        list_res = await client.get("/api/skills")
        assert list_res.status_code == 200
        assert any(item["slug"] == "unit-test-rule" for item in list_res.json())

        # 4. 会话创建与模式切换
        sess_res = await client.post(
            "/api/sessions",
            json={
                "title": "测试会话",
                "execution_mode": "approve_edits",
                "thinking_effort": "high",
            },
        )
        assert sess_res.status_code == 201
        sess_id = sess_res.json()["id"]

        patch_res = await client.patch(
            f"/api/sessions/{sess_id}",
            json={"execution_mode": "full_auto"},
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["execution_mode"] == "full_auto"

        # 5. 动态切换工作区：文件树与 Workspace Skill 同步切换，Global Skill 保持共享
        ws2 = tmp_path / "demo-ws-2"
        ws2.mkdir()
        (ws2 / "todo.py").write_text("TASKS = []\n", encoding="utf-8")
        ws2_skill = ws2 / ".agents" / "skills" / "ws2-only"
        ws2_skill.mkdir(parents=True)
        (ws2_skill / "SKILL.md").write_text(
            "---\nname: ws2-only\ndescription: 第二工作区专属\n---\n\n# WS2\n",
            encoding="utf-8",
        )

        switch_res = await client.post(
            "/api/workspace/switch",
            json={"custom_path": str(ws2)},
        )
        assert switch_res.status_code == 200
        assert switch_res.json()["workspace_name"] == "demo-ws-2"

        tree2_res = await client.get("/api/workspace/tree")
        assert any(node["name"] == "todo.py" for node in tree2_res.json())

        skills2_res = await client.get("/api/skills")
        ws_slugs = [s["slug"] for s in skills2_res.json() if s["scope"] == "workspace"]
        assert "ws2-only" in ws_slugs
        assert "unit-test-rule" not in ws_slugs

        # 6. P0 状态一致性：存在待审批任务时，切换或重置工作区必须返回 409 Conflict
        stored = app.state.session_store.get(sess_id)
        stored.pending_approvals = [
            PendingApprovalItem(
                tool_call_id="pending_lock_1",
                tool_name="edit_file",
                args={"path": "todo.py"},
                category="file_edit",
            )
        ]
        app.state.session_store.save(stored)

        blocked_switch = await client.post(
            "/api/workspace/switch",
            json={"custom_path": str(workspace)},
        )
        assert blocked_switch.status_code == 409

        blocked_reset = await client.post("/api/workspace/reset")
        assert blocked_reset.status_code == 409

        # 清空待审批后应恢复允许切换
        stored.pending_approvals = []
        app.state.session_store.save(stored)
        unblocked_switch = await client.post(
            "/api/workspace/switch",
            json={"custom_path": str(workspace)},
        )
        assert unblocked_switch.status_code == 200
