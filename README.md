<div align="center">
  <h1><img src="./docs/readme/orion-coder-hero.jpg" alt="ORION Coder · Local AI Coding Workspace" width="100%" /></h1>
  <p><strong>在本地工作区与 AI 一起写代码，先审改动，再执行，最后用 Git 复查。</strong></p>
  <p>
    <a href="https://github.com/nickhuuu/PyHarness-Code-Studio/actions/workflows/ci.yml?query=branch%3Amain"><img src="https://github.com/nickhuuu/PyHarness-Code-Studio/actions/workflows/ci.yml/badge.svg?branch=main" alt="main 分支的 CI 状态" height="22" /></a>
    <a href="./backend/pyproject.toml"><img src="./docs/readme/badge-python.svg" alt="Python 3.11+" height="22" /></a>
    <a href="./frontend/package.json"><img src="./docs/readme/badge-vue.svg" alt="Vue 3" height="22" /></a>
    <a href="./LICENSE"><img src="./docs/readme/badge-license.svg" alt="MIT License" height="22" /></a>
  </p>
  <p>
    <a href="#工作台预览">工作台预览</a> ·
    <a href="#快速启动">快速启动</a> ·
    <a href="#功能演示">功能演示</a> ·
    <a href="#架构与实现">架构与实现</a>
  </p>
</div>

## 工作台预览

**ORION Coder** 是一个在本机运行的 AI 编程工作台，基于 **Vue 3、FastAPI 和 Pydantic AI Harness**。你可以在同一个页面查看 Agent 的流式输出、审阅待执行的操作、跟踪 Subagent，最后检查任务留下的 Git 变更。

![ORION Coder 工作台，左侧是文件树，主区展示流式对话、Subagent 轨迹和待审批的 Unified Diff](./docs/screenshots/workbench-approval-diff.png)

| 阶段 | 你可以做什么 |
| --- | --- |
| **改前审批** | 在「编辑需审批」模式下，先看文件的 Unified Diff 或待执行的 Shell 命令，再批准或附上建议拒绝。待审批时，工作台会锁定工作区切换与重置。 |
| **执行跟踪** | 实时查看流式输出、可折叠的思考过程和 Subagent 执行轨迹。可按任务调整思考强度，或切换到「全自动」模式。 |
| **改后复查** | 在「变更」面板查看文件及增删行数，逐个打开 Diff。使用「回滚 Agent」还原本轮改动并保留任务开始前已有的未提交修改。 |

## 快速启动

准备 **Git、Python 3.11+**（推荐 3.12）、**Node.js 20+、pnpm** 和一个 [DeepSeek API Key](https://platform.deepseek.com/)。

### 1. 下载仓库并配置模型

```shell
git clone https://github.com/nickhuuu/PyHarness-Code-Studio.git
cd PyHarness-Code-Studio
```

复制根目录的 [`.env.example`](./.env.example) 为 `.env`（PowerShell 用 `Copy-Item .env.example .env`，macOS 和 Linux 用 `cp .env.example .env`），填入 `DEEPSEEK_API_KEY`。也可以启动后点击工作台右上角的「配置 Key」，在当前进程中临时使用密钥。

### 2. 启动后端

**Windows PowerShell**

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

> Windows 上请按上面的命令启动。`--reload` 会使异步 Shell 工具遇到 `NotImplementedError`。

<details>
<summary><strong>macOS / Linux 启动命令</strong></summary>

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

</details>

### 3. 启动前端

保留后端终端，在新终端进入仓库根目录后运行以下命令。

```shell
cd frontend
pnpm install
pnpm dev
```

打开 **[http://127.0.0.1:5173](http://127.0.0.1:5173)**。Vite 会把 `/api` 请求转发到本地 `8000` 端口。

## 功能演示

在 `demo-workspace` 选择 **「编辑需审批」**，点击 **「修复演示项目 Bug 并跑测试」**。审批后，打开 **「变更」** 查看 `calculator.py` 的 Diff，再用 **「回滚 Agent」** 撤销本轮修改。切换到 `demo-todo-app`，可对照两个工作区的 Skills 和 Subagents。

<details>
<summary><strong>多文件 Skills</strong> · 管理全局与工作区技能包</summary>

在双栏编辑器中管理 `SKILL.md`、`scripts/` 和 `references/`。工作区同名 Skill 优先于全局版本，`Ctrl+S` 保存后可在下一轮对话中引用。

![Skills 双栏编辑器，左侧按 Global 与 Workspace 分组，右侧展示技能包文件](./docs/screenshots/skills-package-editor.png)

</details>

<details>
<summary><strong>Subagent 协作</strong> · 配置角色、权限与委派</summary>

通过 Markdown 定义全局或工作区 Subagent。在工作台调整提示词、读写权限与启停状态，委派后可在对话中查看嵌套执行轨迹和转发的审批请求。

![Subagent 配置面板，展示提示词、权限和启用选项](./docs/screenshots/subagents-config-studio.png)

</details>

<details>
<summary><strong>Git 变更审查</strong> · 文件级 Diff 与回滚</summary>

「变更」面板汇总修改和新增文件。回滚前可查看影响范围，系统用任务开始前的快照保护已有的未提交修改。

![Git 变更面板，展示文件级 Unified Diff 和回滚确认弹窗](./docs/screenshots/git-changes-diff-rollback.png)

</details>

## 架构与实现

```mermaid
flowchart TD
    UI["Vue 3 · TypeScript · Vite"] <-->|"SSE 事件 / REST"| API["FastAPI"]
    API --> Runner["AgentRunner · 执行与审批"]
    API --> Git["GitChangeService · 快照、Diff 与回滚"]
    Runner --> Harness["Pydantic AI / Harness"]
    Harness --> Model["DeepSeek API"]
    Harness --> Workspace["本地工作区 · Skills · Subagents"]
```

- **流式执行与审批恢复**。`run_stream_events()` 把执行事件推送到前端。审批使用 `DeferredToolRequests` / `DeferredToolResults` 跨 HTTP 请求暂停和恢复，主 Agent 与 Subagent 共享审批状态。
- **工作区资源**。支持 `demo-workspace`、`demo-todo-app` 和自定义目录。执行或等待审批时，后端会拒绝切换或重置工作区，并返回 `409 Conflict`。
- **Git 审查与快照**。在任务开始前记录工作区状态，结合 `git status` 和 `git diff` 展示改动，并为回滚提供基线。

设计取舍、异常场景和验收用例见 [PROMPT.md](./PROMPT.md)。

## 开发与测试

[GitHub Actions CI](./.github/workflows/ci.yml) 在推送到 `main` 或提交面向 `main` 的 Pull Request 时，运行后端测试和 Ruff，以及前端测试、类型检查和生产构建。

在 `backend/` 中激活上面创建的 Python 虚拟环境，然后执行以下命令。

```shell
python -m pytest -v
python -m ruff check app tests
```

在 `frontend/` 中执行以下命令。

```shell
pnpm test
pnpm type-check
pnpm build
```

<details>
<summary><strong>仓库结构</strong></summary>

```text
.
├── backend/           # FastAPI、Agent 执行与 Git 服务
├── frontend/          # Vue 工作台、TypeScript 与 Vitest
├── agents/            # 全局 Subagent 定义
├── skills/global/     # 全局 Skills 技能包
├── demo-workspace/    # Python 计算库演示
├── demo-todo-app/     # 任务管理器演示
├── docs/             # README 素材和产品截图
└── PROMPT.md          # 设计与验收说明
```

</details>

## 开源协议

ORION Coder 采用 [MIT License](./LICENSE)。
