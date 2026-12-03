# ORION Coder · 基于 Pydantic AI 的本地编程代理工作台

一个采用 **Vue 3 + TypeScript + FastAPI + Pydantic AI（及 Pydantic AI Harness）** 构建的本地 Coding Agent Web 应用。后端轻量化复用 SDK 原生能力，前端采用深色极客艳丽渐变视觉语言，围绕人机协同编程提供流畅的流式对话、Diff 级人工审批（含子 Agent 转发审批）、多工作区动态切换、完整多文件 Skill 技能包管理、可配置 Subagent 协作与会话标题自动总结体验。

---

## 核心能力

| 能力 | 实现方式（优先复用 SDK 原生能力） | Web 端交互体验 |
| --- | --- | --- |
| **流式对话、思考强度与自动总结标题** | `OpenAIChatModel` + `DeepSeekProvider` + `Thinking(effort=...)` + `run_stream_events()` + 轻量标题总结 Agent | SSE 实时渲染正文、可折叠思考过程、实际生效模型徽标、代码块一键复制、智能吸底滚动与首轮自动总结会话标题 |
| **工具与命令行审批（含子 Agent 审批转发）** | `Permissions` + `DeferredToolRequests` / `DeferredToolResults` + `delegated_requests()` / `delegated_results()` + 共享 `InMemoryDeferredStateStore` | 高亮展示红绿行号 **Unified Diff** 或 Shell 命令块，支持标注 `来自 Subagent @self`、单项/批量批准与附带建议拒绝恢复 |
| **执行模式与多工作区动态切换** | `Permissions(mode='read-only' \| 'full')` + `WindowsWorkspace`/`LocalWorkspace` + 双演示目录与安全重置 | 顶部一键切换 **「编辑需审批」** / **「全自动」**；左侧一键切换 `demo-workspace` / `demo-todo-app` 或自定义目录，支持一键重置演示区 |
| **Global / Workspace 多文件 Skill 技能包** | `pydantic_ai_harness.Skills([workspace_skills, global_skills], duplicate_names='keep_first', read_files=True)` | 按来源分组管理完整技能包（`SKILL.md` + `scripts/*.py` 可执行脚本 + `references/*.md` 模板），双栏热编辑、新建脚本并一键引用至对话 |
| **可配置 Subagent 协作（加分项）** | `pydantic_ai_harness.SubAgents`（Markdown 资产定义 + `include_self` + `event_stream_handler` 队列桥接） | 侧边栏支持编辑/新建/启停 Subagent（`@explorer`、`@reviewer`、`@test-writer`、`@self` 及工作区专属 Subagent）、一键委派并透视嵌套执行轨迹 |

---

## 系统架构

```mermaid
flowchart LR
    UI["Vue 3 Web App (Vite + TS + Tailwind v4)"] <-->|"SSE 流式事件 + REST JSON"| API["FastAPI 轻量后端"]
    API --> Runner["AgentRunner (事件归一化 / 共享审批存储 / Subagent 队列桥接 / 标题总结)"]
    Runner --> SDK["Pydantic AI + Pydantic AI Harness"]
    SDK --> DeepSeek(("DeepSeek 开放平台 API"))
    SDK --> FS["demo-workspace / demo-todo-app + skills/global + agents/"]
```

---

## 目录结构

```text
.
├── .env.example              # 环境变量模板（配置 DeepSeek API Key）
├── README.md                 # 项目说明与启动指南
├── PROMPT.md                 # 第二部分：One-Shot 复现工程提示词
├── agents/                   # 预置全局可配置 Subagent（explorer / reviewer / test-writer）
├── skills/global/            # 预置全局多文件 Skill 技能包（含可执行 Python 审计/TDD 脚本与参考清单）
├── demo-workspace/           # 演示工作区 1：Python 计算库（含专属 Skill 与规范校验脚本）
├── demo-todo-app/            # 演示工作区 2：任务管理器（含独立 Workspace Skill 与专属 Subagent）
├── backend/                  # FastAPI + Pydantic AI Harness 后端
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py           # 应用工厂、工作区预设与路由装配
│   │   ├── config.py         # 配置加载（DeepSeek 优先 + OpenAI 兼容）
│   │   ├── schemas.py        # REST 与 SSE 数据契约
│   │   ├── agent/            # factory.py / runner.py / diff_preview.py
│   │   ├── services/         # session_store / skill_service / subagent_service / workspace_service
│   │   └── routers/          # chat / skills / subagents / workspace / settings
│   └── tests/                # 16 项 pytest 单元测试与集成测试
└── frontend/                 # Vue 3 + TypeScript 深色极客渐变工作台
    ├── package.json
    └── src/
        ├── api/              # REST 与 Fetch SSE 流式客户端
        ├── composables/      # 对话状态机 / 多文件 Skills / Workspace 组合式函数
        ├── components/       # 思考块 / 工具卡 / 审批 Diff 卡 / Subagent 卡片与配置弹窗 / 多文件 Skills 编辑器
        ├── styles/           # 深色极客艳丽渐变设计系统
        └── utils/            # SSE 分块解析、Diff 解析与 Markdown 高亮复制（含 Vitest 测试）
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

> 提示：也可以直接启动服务后点击网页右上角 **「配置 Key」** 在运行期临时填写（仅驻留内存，不写入代码库）。如需测试其他 OpenAI 兼容端点，可配置 `OPENAI_API_KEY`、`OPENAI_API_BASE`、`OPENAI_API_MODEL`。

### 3. 启动后端（端口 `8000`）

**Windows (PowerShell)：**

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

> 提示：Windows 环境下请**不要添加 `--reload`**（Uvicorn 在 Windows 开启 `--reload` 会强制切换为 `SelectorEventLoop`，导致异步子进程 `shell` 工具触发 `NotImplementedError`）；请保持该终端窗口运行。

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

打开浏览器访问 **`http://127.0.0.1:5173/`** 即可使用（Vite 已绑定 `127.0.0.1:5173` 并代理 `/api` 至 `127.0.0.1:8000`）。

---

## 推荐演示体验路线

1. **「编辑需审批」与 Diff 审查**：在 `demo-workspace` 下点击 **「修复演示项目 Bug 并跑测试」**，观察只读自动放行、文件修改与 `pytest` 命令触发红绿 Diff / 终端审批卡片；批准或带理由拒绝后无缝恢复，首轮结束自动总结会话标题。体验完可点击左侧 **重置按钮（↺）** 一键还原演示目录。
2. **多工作区切换对比 Global vs Workspace Skills**：在左侧工作区下拉框切换至 `demo-todo-app`，打开 **Skills** 面板即可看到 Workspace 专属 Skill 实时切换为 `todo-domain-rules`（且侧边栏 Subagents 自动多出 `@domain-architect`），而 Global 技能包保持共享。
3. **多文件 Skill 技能包与脚本执行**：在 **Skills** 中查看 `code-review` 附带的 `scripts/static_audit.py` 与 `references/review_checklist.md`，点击 **「在对话中引用」** 体验 Agent 加载规范并调用脚本完成静态代码审计。
4. **可配置 Subagent 协作与转发审批**：在左侧 **Subagents** 标签页可编辑任意子 Agent 的 Prompt/权限或新建自定义 Subagent，点击 **「委派任务」** 在对话中透视子 Agent 的嵌套执行时间线。

---

## 运行自动化测试

```bash
# 后端 16 项单元测试/集成测试与 Ruff 检查
cd backend
.venv/bin/pytest -v        # Windows: .\.venv\Scripts\pytest.exe -v
.venv/bin/ruff check app tests

# 前端单元测试、TypeScript 类型检查与生产构建
cd frontend
pnpm test
pnpm type-check
pnpm build
```

---

## 开源协议（License）

本项目采用 [**PolyForm Noncommercial License 1.0.0**](./LICENSE)（`PolyForm-Noncommercial-1.0.0`）协议开源：

- **允许**：个人学习、技术研究、代码评审及任何**非商业用途**的使用、修改与分发（需保留版权与协议声明）。
- **禁止**：未经作者书面授权的任何商业用途。

