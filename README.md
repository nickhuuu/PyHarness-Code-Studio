# ORION Coder · 基于 Pydantic AI 的本地编程代理工作台

一个采用 **Vue 3 + TypeScript + FastAPI + Pydantic AI（及 Pydantic AI Harness）** 构建的本地 Coding Agent Web 应用。后端轻量化复用 SDK 原生能力，前端采用深色极客艳丽渐变视觉语言，围绕人机协同编程提供流畅的流式对话、Diff 级工具审批、执行模式切换、双源 Skill 管理与 Subagent 协作透视体验。

---

## 核心能力

| 能力 | 实现方式（优先复用 SDK 原生能力） | Web 端交互体验 |
| --- | --- | --- |
| **流式对话与思考强度** | `OpenAIChatModel` + `DeepSeekProvider` + `Thinking(effort=...)` + `run_stream_events()` | SSE 实时渲染正文、可折叠思考过程（含耗时）、Markdown 代码高亮与 Token 统计 |
| **工具与命令行审批** | `Permissions` 触发 `ApprovalRequired` → `DeferredToolRequests` / `DeferredToolResults` | 挂起后高亮展示 **Unified Diff 对比视图** 或 Shell 命令块，支持批准、批量批准或附带建议拒绝并恢复执行 |
| **执行模式切换** | `Permissions(mode='read-only')` vs `Permissions(mode='full')` + `LocalWorkspace`/`WindowsWorkspace` | 顶部一键切换 **「编辑需审批」**（读取自动放行、修改与命令需审批）与 **「全自动」**（演示目录内自动读写） |
| **Global / Workspace Skill 管理** | `pydantic_ai_harness.Skills([workspace_skills, global_skills], duplicate_names='keep_first')` | 按来源分组预览全部 Skills、标注工作区覆盖关系，内置双栏源码编辑与 Markdown 预览，保存后下一轮对话即时生效 |
| **Subagent 协作展示（加分项）** | `pydantic_ai_harness.SubAgents`（`@explorer`、`@reviewer`、`@self`）+ `event_stream_handler` 队列桥接 | 侧边栏展示 Subagent 名册，对话中以嵌套卡片实时呈现子 Agent 的任务、内部推理、工具轨迹与最终汇报 |

---

## 系统架构

```mermaid
flowchart LR
    UI["Vue 3 Web App (Vite + TS + Tailwind v4)"] <-->|"SSE 流式事件 + REST JSON"| API["FastAPI 轻量后端"]
    API --> Runner["AgentRunner (事件归一化 / 审批恢复 / Subagent 队列桥接)"]
    Runner --> SDK["Pydantic AI + Pydantic AI Harness"]
    SDK --> DeepSeek(("DeepSeek 开放平台 API"))
    SDK --> Workspace["demo-workspace/ + skills/global/"]
```

---

## 目录结构

```text
.
├── .env.example              # 环境变量模板（配置 DeepSeek API Key）
├── README.md                 # 项目说明与启动指南
├── PROMPT.md                 # 第二部分：One-Shot 复现工程提示词
├── backend/                  # FastAPI + Pydantic AI Harness 后端
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py           # 应用装配入口
│   │   ├── config.py         # 配置加载（DeepSeek 优先 + OpenAI 兼容）
│   │   ├── schemas.py        # REST 与 SSE 数据契约
│   │   ├── agent/            # factory.py / runner.py / diff_preview.py
│   │   ├── services/         # session_store.py / skill_service.py / workspace_service.py
│   │   └── routers/          # chat.py / skills.py / workspace.py / settings.py
│   └── tests/                # pytest 单元测试与路由集成测试
├── frontend/                 # Vue 3 + TypeScript 前端工作台
│   ├── package.json
│   └── src/
│       ├── api/              # Fetch + SSE 客户端
│       ├── composables/      # 对话状态机 / Skills / Workspace 组合式函数
│       ├── components/       # 思考块 / 工具卡 / 审批 Diff 卡 / Subagent 嵌套卡 / Skills 编辑器
│       ├── styles/           # 深色极客艳丽渐变设计系统
│       └── utils/            # SSE 分块解析、Diff 解析与 Markdown 高亮（含 Vitest 测试）
├── skills/global/            # 预置全局 Skills（可通过 GLOBAL_SKILLS_DIR 自定义）
└── demo-workspace/           # 预置演示编程项目（含故意保留的边界 Bug 供演示修复）
```

---

## 快速开始

### 1. 环境要求

- **Python** `>= 3.11`（推荐 `3.12`）
- **Node.js** `>= 20` 与 **pnpm**（或 `npm`）
- 一个可用的 [DeepSeek 开放平台](https://platform.deepseek.com/) API Key

### 2. 配置 DeepSeek API Key

在项目根目录复制模板并填入密钥：

```bash
cp .env.example .env
```

编辑 `.env`，填写 `DEEPSEEK_API_KEY`：

```dotenv
DEEPSEEK_API_KEY=sk-your-deepseek-api-key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_DEFAULT_MODEL=deepseek-chat
WORKSPACE_DIR=./demo-workspace
GLOBAL_SKILLS_DIR=./skills/global
```

> 提示：你也可以先启动前后端，然后点击网页右上角 **「配置 API Key」** 在运行期临时填写密钥（仅驻留内存，不写入仓库）。若需接入其他 OpenAI 兼容端点，可配置 `OPENAI_API_KEY`、`OPENAI_API_BASE`、`OPENAI_API_MODEL`。

### 3. 启动后端（端口 `8000`）

**Windows (PowerShell)：**

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

> 提示：若已直接配置了 `python` 命令，也可使用 `python -m venv .venv`；请保持该终端窗口运行，不要关闭。

**macOS / Linux：**

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 4. 启动前端（端口 `5173`）

另开一个终端窗口：

```bash
cd frontend
pnpm install
pnpm dev
```

打开浏览器访问 **`http://127.0.0.1:5173/`** 即可开始使用（Vite 已配置 `/api` 代理至 `127.0.0.1:8000`）。

---

## 推荐演示体验路线

1. **体验「编辑需审批」与 Diff 审查**：确认顶部为 `编辑需审批`，点击输入框上方的快捷芯片 **「修复演示项目 Bug 并跑测试」**。观察 Agent 自动调用 `read_file` 阅读 `calculator.py`，在准备修改文件与执行 `pytest` 前自动挂起并弹出带红绿 Diff 预览的审批卡片；点击 **「批准执行」** 或填写建议后 **「拒绝」** 观察恢复流程。
2. **体验「全自动」模式**：将顶部执行模式切换为 `全自动`，让 Agent 在 `demo-workspace/` 内新增功能并运行测试，全程自动完成并实时刷新左侧文件树。
3. **体验 Global / Workspace Skills 热管理**：点击左侧 **Skills** 进入双栏管理视图，查看 Workspace 专属与 Global 全局 Skills，编辑 `SKILL.md` 并按 `Ctrl+S` 保存，返回对话即可立即生效。
4. **体验 Subagent 协作透视**：点击 **「委派 Subagent 调研与审查」**，观察主 Agent 调用 `delegate_task` 委派 `@explorer` 与 `@reviewer` 并在对话流中展开子 Agent 的嵌套执行卡片。

---

## 运行自动化测试

```bash
# 后端单元测试、审批流/Subagent 链路测试与 Ruff 静态检查
cd backend
.venv/bin/pytest -v        # Windows: .\.venv\Scripts\pytest.exe -v
.venv/bin/ruff check app tests

# 前端单元测试、TypeScript 类型检查与生产构建
cd frontend
pnpm test
pnpm type-check
pnpm build
```
