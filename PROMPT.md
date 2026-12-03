# One-Shot 工程复现提示词（PROMPT.md）

> 以下内容为面向另一个 Coding Agent 的单轮（One-Shot）完整工程规范提示词，旨在仅通过这一轮消息即可高质量复现本仓库中的 **ORION Coder** 全栈应用。

---

你是一名资深全栈架构师与前端视觉工程师。请在本仓库中从零开始，严格采用 **TDD（测试驱动开发）** 与清晰的模块化结构，构建一个可在本地运行的 **Vue 3 + Pydantic AI（含 Pydantic AI Harness）Coding Agent Web 应用**，并保持完整的中文代码注释与语义化中文 Git 提交历史。

## 1. 核心目标与架构铁律

1. **后端轻量化，严格优先复用 SDK 原生能力**：
   - 使用 Python `>=3.11`、FastAPI、`pydantic-ai`、`pydantic-ai-harness[coder]`。
   - **禁止手写**文件读写工具、Shell 执行器、Skill 加载器、权限拦截器或 Subagent 调度框架；必须直接组合使用 SDK 原生组件：
     - **模型与思考**：`OpenAIChatModel` + `DeepSeekProvider`（主推荐，面向 DeepSeek 开放平台）并支持回退 `OpenAIProvider` 兼容其他端点；`Thinking(effort=False | 'low' | 'medium' | 'high', summary=True)` 控制思考强度（对接 DeepSeek 官方端点时，开启思考自动路由 `deepseek-reasoner`，关闭思考路由 `deepseek-chat`，并在流式事件中透传实际生效的 `resolved_model`）。
     - **工作区与切换**：`WindowsWorkspace(workspace_dir)`（Windows）与 `LocalWorkspace(workspace_dir)`（POSIX），支持在预置双演示目录（`demo-workspace/` 与 `demo-todo-app/`）以及任意合法本地目录间动态切换，并提供内置演示目录的 `git checkout/clean` 一键安全重置。
     - **编程工具集**：`Coder(sub_agents=False, repo_context=True, caching=False)`。
     - **执行模式与人工审批（含子 Agent 转发审批）**：`Permissions(mode='read-only')` 对应「编辑需审批」，`Permissions(mode='full')` 对应「全自动」；主 Agent 设 `output_type=[str, DeferredToolRequests]`，使用 `ModelMessagesTypeAdapter` 持久化 `all_messages()` 与原始 `DeferredToolRequests`。**关键要点**：`AgentRunner` 必须持有跨 HTTP 请求共享的 `InMemoryDeferredStateStore()` 传入 `SubAgents(..., forward_deferred_calls=True, deferred_state_store=...)`，暂停时通过 `delegated_requests()` 扁平化并提取 `agent_path`（标识来自哪个子 Agent 的审批），恢复时通过 `delegated_results()` 路由回子 Agent 上下文。
     - **双源多文件 Skill 技能包**：`Skills([workspace_skills_dir, global_skills_dir], duplicate_names='keep_first', missing_directories='skip', read_files=True)`；每个 Skill 为完整技能包目录（`SKILL.md` + `scripts/*.py` 可执行脚本 + `references/*.md` 参考清单），支持网页热编辑并在下一轮对话即时生效。
     - **可配置 Subagent 协作**：采用与 Harness `agent_folders` 同构的 Markdown + YAML Frontmatter 文件存储全局（`agents/*.md`）与工作区（`<workspace>/.agents/agents/*.md`）Subagent 定义，由 `SubagentService` 动态提供给 `AgentFactory` 构造 `SubAgent`（只读挂载 `FileSystem(read_only=True)`，可读写挂载 `FileSystem(read_only=False)` + `Shell()` 并通过 `shared_capabilities=[permissions]` 继承审批边界），同时通过 `SubAgents(event_stream_handler=...)` 与主事件流共享 `asyncio.Queue` 实时透传子 Agent 嵌套轨迹。
     - **会话标题自动总结**：首轮对话完成后，使用关闭思考的轻量 Pydantic AI `Agent` 提炼不超过 14 字的简洁中文标题，持久化并通过 `session_title_updated` SSE 事件实时更新左侧历史会话列表（失败时静默回退首句截断，绝不阻塞主流程）。
2. **安全边界与配置卫生**：
   - 严禁在任何提交到 Git 的文件中硬编码 API 密钥；提供 `.env.example`（留空 `DEEPSEEK_API_KEY=`）并将 `.env`、虚拟环境、构建产物、运行期会话数据与 `*.tsbuildinfo` 加入 `.gitignore`。
   - 所有工作区只读预览、Skill 及其附属文件读写、Subagent 读写必须做 `resolve()` + `relative_to(root)` 严格路径校验，拦截目录穿越。
3. **开发流程与工程规范**：
   - 按模块分阶段执行 TDD（后端 `pytest` + `FunctionModel(stream_function=...)` + `httpx.ASGITransport`；前端 `Vitest` + `@vue/test-utils`），测试通过且 `ruff check` / `vue-tsc --noEmit` / `vite build` 0 报错后再提交语义化中文 Git Commit。

---

## 2. 仓库目录规划

```text
.
├── .gitignore
├── .env.example
├── README.md
├── agents/                                # 全局可配置 Subagent（explorer.md / reviewer.md / test-writer.md）
├── skills/global/                         # 全局多文件 Skill 技能包
│   ├── code-review/                       # SKILL.md + scripts/static_audit.py (AST审计) + references/review_checklist.md
│   └── tdd-workflow/                      # SKILL.md + scripts/run_tdd_gate.py + references/pytest_patterns.md
├── demo-workspace/                        # 演示工作区 1：calculator.py（含演示缺陷）+ test_calculator.py + .agents/skills/demo-project-conventions/（含 scripts/verify_conventions.py）
├── demo-todo-app/                         # 演示工作区 2：todo_store.py + test_todo_store.py + .agents/skills/todo-domain-rules/ + .agents/agents/domain-architect.md
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py                        # create_app(app_settings) 工厂，注册双演示工作区预设与全部服务
│   │   ├── config.py                      # AppSettings（DeepSeek 主配置 + OpenAI 回退 + 路径与测试隔离目录）
│   │   ├── schemas.py                     # 完整 REST / SSE / 多文件 Skill / Subagent / Workspace 契约
│   │   ├── agent/                         # factory.py / runner.py / diff_preview.py（兼容 old_text/new_text 与数组式 replacements）
│   │   ├── services/                      # session_store.py / skill_service.py / subagent_service.py / workspace_service.py
│   │   └── routers/                       # settings.py / workspace.py / skills.py / subagents.py / chat.py
│   └── tests/                             # test_skill_service / test_subagent_service / test_workspace / test_agent_flow / test_api_routes
└── frontend/
    ├── package.json                       # Vue 3, Vite, TypeScript, Tailwind CSS v4, lucide-vue-next, markdown-it, highlight.js, vitest
    ├── vite.config.ts                     # 显式绑定 host: '127.0.0.1', port: 5173，代理 /api 至 127.0.0.1:8000
    └── src/
        ├── types/protocol.ts
        ├── utils/                         # sseParser.ts / diffParser.ts / markdown.ts（含代码块复制按钮）及测试
        ├── api/client.ts
        ├── composables/                   # useChatSession.ts（纯函数 applyStreamEvent）/ useSkills.ts（多文件）/ useWorkspace.ts
        ├── styles/main.css                # 深色极客艳丽渐变设计系统
        └── components/                    # SidebarNav / TopControlBar / MessageTimeline / ThinkingBlock / ToolCallCard / ApprovalCard / SubagentCard / SubagentModal / ChatComposer / SkillsManager / FileViewerModal / SettingsModal
```

---

## 3. 后端接口与 SSE 事件契约

### 3.1 REST 接口清单
- `GET /api/health` → 健康检查。
- `GET / PATCH /api/settings` → 脱敏密钥状态、Base URL、可选模型、当前工作区与预设列表、Skill 路径与实时 Subagent 名册；`PATCH` 仅更新运行期内存。
- `GET /api/workspace/presets`、`POST /api/workspace/switch`（切换后原子同步 `WorkspaceService`、`SkillService`、`SubagentService`、`AgentRunner`）、`POST /api/workspace/reset`、`GET /api/workspace/tree`、`GET /api/workspace/file?path=...`。
- `GET /api/skills`、`GET/PUT/DELETE /api/skills/{scope}/{slug}`、`POST /api/skills/{scope}`，以及附属文件接口 `GET/PUT/DELETE /api/skills/{scope}/{slug}/files`（支持创建/编辑 `scripts/*`、`references/*`）。
- `GET /api/subagents`、`POST /api/subagents/{scope}`、`PATCH /api/subagents/{scope}/{name}`、`DELETE /api/subagents/{scope}/{name}`。
- `GET/POST /api/sessions`、`GET/PATCH/DELETE /api/sessions/{id}`、`POST /api/sessions/{id}/messages`（SSE）、`POST /api/sessions/{id}/approve`（SSE 恢复）。

### 3.2 SSE 事件模型（`event: <type>\ndata: <JSON>\n\n`）
- `run_start`（含 `resolved_model`, `execution_mode`, `thinking_effort`, `is_resume`）
- `thinking_delta` / `text_delta`
- `tool_call_start` / `tool_call_delta` / `tool_result`（**注意**：`pydantic-ai >= 2.x` 中真实工具输出位于 `FunctionToolResultEvent.part.content`，需优先读取该字段并回退 `event.content`）
- `subagent_start` / `subagent_event` / `subagent_end`
- `approval_required`（包含 `diff_preview`、`command` 与 `agent_path`）
- `session_title_updated`（首轮自动总结会话标题后推送）
- `usage_update`（读取 `result.usage` 属性） / `run_end` / `error`

---

## 4. 前端视觉系统与交互设计规范

### 4.1 深色极客艳丽渐变风格
- 暗夜黑曜石基底 `#060812` + 柔和电光青/霓虹紫/品红径向极光环境光 + 玻璃拟态卡片 + 发光细描边。
- 语义色区分：思考块（霓虹紫）、只读工具（电光青）、修改工具与待审批卡片（琥珀金→玫红渐变发光框）、Subagent 卡片与子审批徽标（紫粉霓虹渐变）、全自动模式（翡翠绿→青）。
- 排版：`Inter` 正文 + `JetBrains Mono` 代码/Diff/命令/Token 统计；代码块支持 `max-width: 100%` 横向滚动与头部「复制代码」一键复制反馈。

### 4.2 核心交互要求
1. **顶部单行控制栏**：分段切换「编辑需审批 / 全自动」、分段选择思考强度（关闭/低/中/高）、当前工作区徽标、模型下拉与 API 状态按钮。
2. **左侧工作台导航**：顶部品牌 Logo + 新建会话；主视图切换（「对话工作台」/「Skills」）；历史会话列表（带待审批脉冲提醒与自动总结标题）；下半区支持在 **「工作区（预设下拉切换 + 自定义目录输入 + 一键重置演示区 + 文件树）」** 与 **「Subagents（新建/配置弹窗 + 启停状态 + 一键委派任务）」** 间切换。
3. **对话流体验**：助手消息头显示实际生效的 `resolved_model · 思考档位 · 执行模式`；支持智能吸底滚动（上滑浏览历史时暂停自动滚动并浮现「回到底部」悬浮按钮）；挂起审批时展示红绿行号 Unified Diff 或 Shell 命令、`来自 Subagent @xxx` 徽标、拒绝反馈输入框，并锁定底部输入框直至审批完成。
4. **多文件 Skills 技能包编辑器**：左侧按 Workspace（高优先级）与 Global 分组展示并标注覆盖关系与附属文件数量；右侧顶部展示 `SKILL.md` 与 `scripts/*`、`references/*` 文件切换条，支持双栏/源码/预览三种视图、`Ctrl+S` 保存、新建/删除附属脚本模板，以及「在对话中引用」一键回填对话。

---

## 5. 验收标准

1. **后端**：`pytest -v` 全部通过（覆盖多文件 Skill CRUD 与越界防护、Subagent 配置服务、工作区切换与 Diff 预览、`read-only` 审批批准/拒绝、`full_auto` 自动修改、Subagent 嵌套事件与跨请求转发审批恢复、自动会话标题总结、全 REST 路由），且 `ruff check app tests` 0 警告。
2. **前端**：`pnpm test`（覆盖 SSE 跨分片解析、Diff 解析、Markdown 渲染、事件流状态机含 `resolved_model`、审批卡片含 `agent_path`）、`pnpm type-check` 与 `pnpm build` 全部 0 报错通过。
3. **文档与交付**：`README.md` 简洁准确（含 Windows `py -m venv` 与 macOS/Linux 启动命令、DeepSeek `.env` 配置说明与推荐演示路线），Git 历史按真实开发阶段拆分为清晰中文提交且零密钥泄露。
