# One-Shot 工程复现提示词（PROMPT.md）

> 以下内容为面向另一个 Coding Agent 的单轮（One-Shot）完整工程规范提示词，旨在仅通过这一轮消息即可高质量复现本仓库中的 **ORION Coder** 全栈应用。

---

你是一名资深全栈架构师与前端视觉工程师。请在本仓库中从零开始，严格采用 **TDD（测试驱动开发）** 与清晰的模块化结构，构建一个可在本地运行的 **Vue 3 + Pydantic AI（含 Pydantic AI Harness）Coding Agent Web 应用**，并保持完整的中文代码注释与语义化中文 Git 提交历史。

## 1. 核心目标与架构铁律

1. **后端轻量化，严格优先复用 SDK 原生能力**：
   - 使用 Python `>=3.11`、FastAPI、`pydantic-ai`、`pydantic-ai-harness[coder]`。
   - **禁止手写**文件读写工具、Shell 执行器、Skill 加载器、权限拦截器或 Subagent 调度框架；必须直接组合使用 SDK 原生组件：
     - 模型接入：`OpenAIChatModel` + `DeepSeekProvider`（主推荐，面向 DeepSeek 开放平台）；同时支持在未配置 `DEEPSEEK_API_KEY` 时回退至 `OpenAIProvider` 以兼容其他 OpenAI 协议端点。
     - 工作区：`WindowsWorkspace(workspace_dir)`（Windows）与 `LocalWorkspace(workspace_dir)`（POSIX），严格限定在独立演示目录 `./demo-workspace/`。
     - 编程工具集：`Coder(sub_agents=False, repo_context=True, caching=False)`（内置 `read_file`、`write_file`、`edit_file`、`list_directory`、`search_files`、`find_files`、`create_directory`、`run_command` 等）。
     - 权限与模式：`Permissions(mode='read-only')` 对应「编辑需审批」，`Permissions(mode='full')` 对应「全自动」。
     - 人工审批流：`Agent(..., output_type=[str, DeferredToolRequests])` 配合 `DeferredToolResults(approvals={call_id: ToolApproved() | ToolDenied(message=...)})` 恢复执行，借助 `ModelMessagesTypeAdapter` 持久化 `all_messages()` 实现跨 HTTP 请求无状态恢复。
     - 思考强度：`Thinking(effort=False | 'low' | 'medium' | 'high', summary=True)`；对接 DeepSeek 官方端点时，关闭思考自动路由 `deepseek-chat`，开启思考自动路由 `deepseek-reasoner` 以输出原生 `ThinkingPartDelta`。
     - 双源 Skills：`Skills([workspace_skills_dir, global_skills_dir], duplicate_names='keep_first', missing_directories='skip', read_files=True)`；每次运行动态构造轻量化 Agent，确保网页修改 `SKILL.md` 后下一轮对话零重启生效。
     - Subagent 协作：`SubAgents(agents=[explorer, reviewer], include_self=True, shared_capabilities=[permissions], event_stream_handler=..., forward_deferred_calls=True, contain_errors=True)`，其中 `explorer`（只读代码探索）与 `reviewer`（只读代码审查）均挂载 `FileSystem(read_only=True)`。
2. **安全边界与配置卫生**：
   - 严禁在任何提交到 Git 的文件中硬编码 API 密钥；提供 `.env.example`（留空 `DEEPSEEK_API_KEY=`）并将 `.env`、虚拟环境、构建缓存与运行期会话目录加入 `.gitignore`。
   - 所有工作区只读预览与 Skill 文件操作必须对路径做 `resolve()` + `relative_to(root)` 校验，彻底拦截目录穿越（`../`）。
3. **开发流程与工程规范**：
   - 按模块划分阶段，每阶段先写自动化测试（后端 `pytest` + Pydantic AI `FunctionModel(stream_function=...)`；前端 `Vitest` + `@vue/test-utils`），测试绿灯且通过静态检查（`ruff check` / `vue-tsc --noEmit` / `vite build`）后再提交一笔语义化中文 Git Commit。

---

## 2. 仓库目录规划

```text
.
├── .gitignore
├── .env.example
├── README.md
├── skills/global/                         # 预置全局 Skills（code-review, tdd-workflow）
├── demo-workspace/                        # 预置演示 Python 项目（含故意保留的 Bug + .agents/skills/demo-project-conventions/SKILL.md）
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py                        # create_app(app_settings) 工厂，支持测试配置隔离
│   │   ├── config.py                      # AppSettings（DeepSeek 主配置 + OpenAI 兼容回退 + 路径解析）
│   │   ├── schemas.py                     # 完整 REST 与审批/Skill/Workspace Pydantic 模型
│   │   ├── agent/
│   │   │   ├── factory.py                 # 模型路由、Thinking/Coder/Permissions/Skills/SubAgents 组装
│   │   │   ├── runner.py                  # AgentRunner：run_stream_events + asyncio.Queue 桥接 Subagent 事件
│   │   │   └── diff_preview.py            # 审批前为 edit_file（兼容 old_text/new_text 与 replacements 列表）和 write_file 生成 Unified Diff
│   │   ├── services/
│   │   │   ├── session_store.py           # 本地 JSON 持久化展示消息与 Pydantic AI ModelMessages
│   │   │   ├── skill_service.py           # Global/Workspace SKILL.md 扫描、YAML Frontmatter 校验、覆盖检测与 CRUD
│   │   │   └── workspace_service.py       # 演示目录文件树扫描与 UTF-8 安全只读预览
│   │   └── routers/
│   │       ├── settings.py                # GET / PATCH /api/settings
│   │       ├── workspace.py               # GET /api/workspace/tree, /api/workspace/file
│   │       ├── skills.py                  # GET/POST/PUT/DELETE /api/skills...
│   │       └── chat.py                    # 会话 CRUD + SSE 流式对话与审批恢复接口
│   └── tests/
│       ├── test_skill_service.py
│       ├── test_workspace.py
│       ├── test_agent_flow.py             # 覆盖 read-only 审批批准/拒绝、full_auto 自动修改、Subagent 嵌套事件
│       └── test_api_routes.py             # httpx ASGITransport 全路由集成测试（使用独立临时目录）
└── frontend/
    ├── package.json                       # Vue 3, Vite, TypeScript, Tailwind CSS v4, lucide-vue-next, markdown-it, highlight.js, vitest
    └── src/
        ├── types/protocol.ts              # 与后端严格 1:1 对应的 TS 契约
        ├── utils/                         # sseParser.ts / diffParser.ts / markdown.ts 及单元测试
        ├── api/client.ts                  # REST 封装 + Fetch ReadableStream SSE 客户端（支持 AbortController）
        ├── composables/                   # useChatSession.ts（导出纯函数 applyStreamEvent）/ useSkills.ts / useWorkspace.ts
        ├── styles/main.css                # 深色极客艳丽渐变设计系统与 Highlight.js 暗色霓虹配色
        └── components/                    # SidebarNav / TopControlBar / MessageTimeline / ThinkingBlock / ToolCallCard / ApprovalCard / SubagentCard / ChatComposer / SkillsManager / FileViewerModal / SettingsModal
```

---

## 3. 后端接口与 SSE 流式事件契约

### 3.1 REST 接口清单
- `GET /api/health` → 健康检查。
- `GET /api/settings` / `PATCH /api/settings` → 返回脱敏密钥状态、Base URL、可选模型、工作区与 Skill 路径、内置 Subagent 名册；`PATCH` 支持运行期内存更新（不写磁盘）。
- `GET /api/workspace/tree` / `GET /api/workspace/file?path=...` → 浏览 `demo-workspace/` 目录树与只读源码。
- `GET /api/skills` → 合并列出 `workspace` 与 `global` Skills，并为与 workspace 同名的 global 项标注 `overridden_by_workspace: true`。
- `GET / PUT / DELETE /api/skills/{scope}/{slug}` 与 `POST /api/skills/{scope}` → 读写 `SKILL.md`；写入前强制校验标准 `--- ... ---` YAML Frontmatter 且 `name`、`description` 非空。
- `GET / POST /api/sessions`、`GET / PATCH / DELETE /api/sessions/{id}` → 管理会话、执行模式、思考强度与模型。
- `POST /api/sessions/{id}/messages` → 返回 `text/event-stream` SSE 流。
- `POST /api/sessions/{id}/approve` → 请求体 `{ decisions: [{ tool_call_id, approved, message? }] }`，通过 `DeferredToolResults` 恢复运行并继续返回 `text/event-stream` SSE 流。

### 3.2 SSE 事件模型（`event: <type>\ndata: <JSON>\n\n`）
| 事件 `type` | 关键载荷 | 触发时机与注意事项 |
| --- | --- | --- |
| `run_start` | `session_id, message_id, execution_mode, thinking_effort, model, is_resume` | 对话或审批恢复开始 |
| `thinking_delta` | `delta` | 来自 `PartStartEvent(ThinkingPart)` / `PartDeltaEvent(ThinkingPartDelta)` |
| `text_delta` | `delta` | 来自 `PartStartEvent(TextPart)` / `PartDeltaEvent(TextPartDelta)` |
| `tool_call_start` | `tool_call_id, tool_name, args` | 工具调用开始 |
| `tool_result` | `tool_call_id, tool_name, output, duration_ms` | **注意**：在 `pydantic-ai >= 2.x` 中，真实工具返回值位于 `FunctionToolResultEvent.part.content`（回退 `event.content`），不可仅读外层 `event.content` |
| `subagent_start` | `tool_call_id, agent_name, task` | 主 Agent 调用 `delegate_task` 时触发 |
| `subagent_event` | `parent_call_id, agent_name, kind, content/tool_name/args/output` | 由 `SubAgents.event_stream_handler` 并发写入共享 `asyncio.Queue` 实时透传 |
| `subagent_end` | `tool_call_id, agent_name, summary, duration_ms` | `delegate_task` 返回时关闭嵌套卡片 |
| `approval_required` | `approvals: PendingApprovalItem[]` | `AgentRunResultEvent.result.output` 为 `DeferredToolRequests` 时触发；需为 `edit_file` / `write_file` 预计算 `diff_preview` |
| `usage_update` | `usage` | 读取 `result.usage` 属性（非方法） |
| `run_end` | `status: "completed" | "awaiting_approval"` | 单轮流结束并持久化会话 |
| `error` | `message` | 捕获运行期异常，保证 SSE 优雅收尾 |

### 3.3 并发流驱动模式
- 使用 `async with agent.run_stream_events(...) as event_stream:` 消费主事件流；同时将 `SubAgents(event_stream_handler=...)` 的子事件实时写入同一个 `asyncio.Queue`，外层生成器统一消费队列直至哨兵结束，确保主 Agent 与子 Agent 事件零阻塞交错推送。

---

## 4. 前端视觉系统与交互设计规范

### 4.1 视觉美学：深色极客艳丽渐变工作台
- **基底与层次**：暗夜黑曜石底色 `#060812` + 顶部/角落柔和极光径向环境光（电光青 `#22d3ee`、霓虹紫 `#a855f7`、品红 `#ec4899`），面板采用半透明玻璃拟态与细描边，保持高文本可读性。
- **语义色彩编码**：
  - 思考过程：霓虹紫可折叠卡片（流式脉动 + 耗时徽章）。
  - 工具调用：只读工具电光青、修改工具琥珀金、命令工具品红、Skill 加载翡翠绿；支持折叠展开参数与完整 stdout/输出。
  - 待审批卡片：琥珀金→玫红发光边框；文件修改渲染带旧/新行号的红绿 **Unified Diff 表格**，Shell 命令渲染暗黑终端框；提供单项/批量「批准执行」「拒绝」以及可选「拒绝理由输入框」（直接反馈给 Agent 调整方案）。
  - Subagent 嵌套卡片：紫粉渐变边框，展示 `@agent_name`、委派任务、子工具调用计数、可展开的内部推理/工具轨迹与最终汇报摘要；普通工具列表中隐藏原始 `delegate_task` 避免重复。
  - 排版：正文字体 `Inter`，代码/Diff/路径/Token 统一 `JetBrains Mono`，超长代码块容器强制 `max-width: 100%` + `overflow-x: auto` 防止裁剪。

### 4.2 布局与关键交互
- **左侧导航栏**：品牌 Logo + 新建会话按钮、主视图切换（「对话工作台」/「Skills 资产库」）、历史会话列表（带待审批闪烁提醒）、下方「工作区文件树（点击弹窗只读高亮预览）/ Subagents 名册」切换。
- **顶部控制栏**：分段切换 **「编辑需审批」 vs 「全自动」**、分段选择 **思考强度（关闭 / 低 / 中 / 高）**、模型下拉框、API 配置状态按钮（点击打开运行期配置弹窗）。
- **Skills 管理视图**：左侧按 **Workspace 专属（高优先级）** 与 **Global 全局共享** 分组展示并标注覆盖状态；右侧提供双栏/源码/预览三种视图、脏状态提示、`Ctrl+S` 保存、新建 Skill 弹窗与删除操作。
- **底部输入区**：内置 3 个一键填充演示场景芯片（修 Bug 触发审批、委派 Subagent 调研审查、按 Workspace Skill 扩展代码）；当存在挂起审批时锁定输入框并清晰提示用户先完成审批。

---

## 5. 预置演示工作区与验收标准

1. **演示工作区（`demo-workspace/`）**：
   - 包含 `calculator.py`（故意保留 `discount_price` 公式错误与 `average` 空序列边界问题）、`test_calculator.py`、`README.md` 与工作区级 Skill `.agents/skills/demo-project-conventions/SKILL.md`，让评审者克隆后立即可测。
2. **自动化测试验收**：
   - 后端 `pytest -v` 全部通过（覆盖 Skill CRUD 与越界防护、工作区浏览与 Diff 预览、审批批准/拒绝恢复、全自动模式、Subagent 嵌套事件、全 REST 路由），且 `ruff check app tests` 0 警告。
   - 前端 `pnpm test`（覆盖 SSE 跨分片解析、Diff 解析、Markdown 渲染、事件流状态机、审批卡片交互）、`pnpm type-check` 与 `pnpm build` 全部 0 报错通过。
3. **文档与 Git 验收**：
   - 编写简洁、准确、易读的中文 `README.md`（含架构图、环境配置、一键启动与推荐体验路线）。
   - `git log` 呈现按真实开发节奏拆分的清晰中文提交记录，工作区干净无临时测试残留或敏感密钥。
