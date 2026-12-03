<div align="center">

# ORION Coder

**A Local, Skill-Driven Coding Agent Workspace**

[![CI](https://github.com/nickhuuu/PyHarness-Code-Studio/actions/workflows/ci.yml/badge.svg)](https://github.com/nickhuuu/PyHarness-Code-Studio/actions/workflows/ci.yml)
![Vue 3](https://img.shields.io/badge/Vue-3.5-42b883?style=flat-square&logo=vue.js&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178c6?style=flat-square&logo=typescript&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.12-009688?style=flat-square&logo=fastapi&logoColor=white)
![Pydantic AI](https://img.shields.io/badge/Pydantic%20AI-Harness%200.78-e92063?style=flat-square)
![License: MIT](https://img.shields.io/badge/License-MIT-a855f7?style=flat-square)

<br />

<img src="./docs/screenshots/workbench-approval-diff.png" alt="ORION Coder 主工作台：流式思考、Subagent 协作与 Unified Diff 人工审批" width="100%" />

</div>

---

## 🧭 Overview · 项目简介

**ORION Coder**（仓库名 `PyHarness-Code-Studio`）是一个基于 **Vue 3 + FastAPI + Pydantic AI（及 Pydantic AI Harness）** 构建的本地 AI 编程工作台。后端轻量化复用 SDK 原生能力，前端采用**深色极客艳丽渐变**视觉体系，通过清晰的语义色彩编码降低复杂工具链的阅读与决策负担，形成从 **「改前 Diff 审批 → 多 Agent 协作执行 → 改后 Git 变更审查与安全回滚」** 的完整工程闭环。

| 核心能力 | SDK 原生机制复用 | Web 工作台体验 |
| --- | --- | --- |
| **流式对话与思考强度** | `DeepSeekProvider` + `OpenAIChatModel` + `Thinking(effort=...)` + `run_stream_events()` | SSE 实时流、可折叠思考链、实际生效模型徽标、代码块一键复制、智能吸底滚动与首轮自动总结会话标题 |
| **工具与命令行审批（含子 Agent 转发）** | `Permissions` + `DeferredToolRequests` / `DeferredToolResults` + 共享 `InMemoryDeferredStateStore` | 琥珀霓虹审批卡展示红绿行号 **Unified Diff** 或 Shell 命令，标注 `来自 Subagent @self`，支持附带建议拒绝与审批期工作区锁定（`409 Conflict`） |
| **双执行模式与多工作区** | `Permissions(mode='read-only' \| 'full')` + `WindowsWorkspace`/`LocalWorkspace` | 顶部一键切换 **「编辑需审批」** / **「全自动」**；左侧支持 `demo-workspace` / `demo-todo-app` / 自定义目录热切换与一键重置 |
| **Git 变更总览与安全回滚** | 底层复用 `git status` / `git diff` + Agent 运行前用户未提交修改快照 | 左侧「变更」总览列出修改/新增文件与 `+/-` 行数，点击查看文件级 Diff；安全回滚**绝不覆盖用户原有未提交修改** |
| **Global / Workspace 多文件 Skill 技能包** | `pydantic_ai_harness.Skills([workspace, global], duplicate_names='keep_first', read_files=True)` | 按来源分组管理完整技能包（`SKILL.md` + `scripts/*.py` 可执行脚本 + `references/*.md` 模板），双栏热编辑并一键引用至对话 |
| **可配置 Subagent 协作（加分项）** | `pydantic_ai_harness.SubAgents` + `event_stream_handler` 共享队列桥接 | 侧边栏支持编辑 Prompt / 权限 / 启停与新建自定义子 Agent，一键委派并在对话中透视嵌套执行轨迹 |

---

## 🚀 Quick Start · 快速启动

### 1. 环境要求
- **Python** `>= 3.11`（推荐 `3.12`）
- **Node.js** `>= 20` 与 **pnpm**
- 一个可用的 [DeepSeek 开放平台](https://platform.deepseek.com/) API Key

### 2. 配置 DeepSeek API Key
```bash
cp .env.example .env
```
编辑根目录 `.env` 并填入密钥（也可直接启动后点击页面右上角 **「配置 Key」** 在内存中临时填写）：
```dotenv
DEEPSEEK_API_KEY=sk-your-deepseek-api-key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_DEFAULT_MODEL=deepseek-chat
WORKSPACE_DIR=./demo-workspace
GLOBAL_SKILLS_DIR=./skills/global
```

### 3. 启动后端（端口 `8000`）

**Windows (PowerShell)：**
```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```
> 提示：Windows 环境下请**不要添加 `--reload`**（Uvicorn 在 Windows 开启 `--reload` 会回退为 `SelectorEventLoop`，导致异步子进程 `shell` 工具触发 `NotImplementedError`）；请保持该终端运行。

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
访问 **`http://127.0.0.1:5173/`** 即可使用（Vite 已绑定 `127.0.0.1:5173` 并代理 `/api` 至 `127.0.0.1:8000`）。

---

## 🎬 Demo · 核心功能演示

### 多文件 Skill 技能包双栏编辑器（Global / Workspace 分组 + 可执行脚本）
支持按 Workspace（高优先级覆盖）与 Global 分组浏览，自由切换编辑 `SKILL.md`、`scripts/*.py`（如 AST 静态审计脚本 `static_audit.py`）与 `references/*.md`，`Ctrl+S` 保存后下一轮对话即时生效：

<img src="./docs/screenshots/skills-package-editor.png" alt="多文件 Skill 技能包双栏编辑器" width="100%" />

### Git 变更总览与安全回滚（保护用户原有未提交修改）
任务执行结束后，可在左侧 **「变更」** 标签页总览所有变动文件并审查文件级 Unified Diff；安全回滚仅还原 Agent 触碰的部分，对用户本地未提交修改自动锁定保护：

<img src="./docs/screenshots/git-changes-diff-rollback.png" alt="Git 文件级 Diff 审查与安全回滚保护弹窗" width="100%" />

### 可配置 Subagent 编排工作台
支持以标准 Markdown 资产文件维护全局与工作区专属子 Agent，在线调整 System Prompt、只读/可读写权限与启停开关，并支持一键委派：

<img src="./docs/screenshots/subagents-config-studio.png" alt="可配置 Subagent 编排与权限弹窗" width="100%" />

### 推荐体验路线
1. **审批流 + 工作区一致性锁**：在 `demo-workspace` 下选择「编辑需审批」，点击 **「修复演示项目 Bug 并跑测试」**。挂起审批时可观察左侧工作区切换自动锁定；点击批准或带建议拒绝观察恢复闭环。
2. **改后审查与安全回滚**：切至左侧 **「变更」** 标签页预览 `calculator.py` 的 Unified Diff，点击 **「回滚 Agent」** 验证一键安全撤销。
3. **多工作区对比 Global vs Workspace Skills**：切换工作区至 `demo-todo-app`，打开 **Skills** 面板与 **Subagents** 标签页观察工作区专属资产实时联动切换。

---

## 🧩 Architecture · 系统架构

```mermaid
flowchart LR
    UI["Vue 3 Web App (Vite + TS + Tailwind v4)"] <-->|"SSE 流式事件 + REST JSON"| API["FastAPI 轻量后端"]
    API --> Runner["AgentRunner (事件归一化 / 共享审批状态 / Subagent 队列桥接 / 标题总结)"]
    API --> GitSvc["GitChangeService (运行前快照 / 文件级 Diff / 安全回滚)"]
    Runner --> SDK["Pydantic AI + Pydantic AI Harness"]
    SDK --> DeepSeek(("DeepSeek 开放平台 API"))
    SDK --> FS["demo-workspace / demo-todo-app + skills/global + agents/"]
```

- **单向 SSE + 独立审批事务**：利用 Pydantic AI 原生 `DeferredToolRequests` / `DeferredToolResults` 实现跨 HTTP 请求无状态恢复；结合共享 `InMemoryDeferredStateStore` 与 `delegated_requests()`/`delegated_results()` 完整支持子 Agent 审批转发。
- **状态一致性保护**：在执行流活跃或任意会话存在待审批项时，前后端同步锁定工作区切换与重置（后端返回 `409 Conflict`）。
- **设计思考沉淀**：完整架构权衡、异常处理矩阵与 Given-When-Then 验收场景详见 [PROMPT.md](./PROMPT.md)。

---

## ✅ Testing · 测试与质量保障

本项目配置了 [GitHub Actions CI](./.github/workflows/ci.yml)，每次 `push` 与 `PR` 自动运行全量后端测试、静态规范检查与前端测试构建：

```bash
# 后端 19 项单元测试/集成测试（基于 Pydantic AI FunctionModel 确定性验证）+ Ruff 检查
cd backend
.venv/bin/pytest -v        # Windows: .\.venv\Scripts\pytest.exe -v
.venv/bin/ruff check app tests

# 前端 8 项 Vitest 单元测试 + TypeScript 类型检查 + Vite 生产构建
cd frontend
pnpm test
pnpm type-check
pnpm build
```

---

## Project Structure · 目录结构

```text
.
├── .github/workflows/ci.yml  # GitHub Actions 自动化测试与构建流水线
├── .env.example              # 环境变量配置模板（DeepSeek API Key）
├── LICENSE                   # MIT 开源协议
├── PROMPT.md                 # 第二部分：高思维密度 One-Shot 工程提示词
├── README.md                 # 项目展示文档与启动指南
├── docs/screenshots/         # 产品运行静态截图
├── agents/                   # 全局可配置 Subagent 定义（explorer / reviewer / test-writer）
├── skills/global/            # 全局多文件 Skill 技能包（含可执行审计/TDD 脚本与检查清单）
├── demo-workspace/           # 演示工作区 1：Python 计算库（含专属 Skill 与校验脚本）
├── demo-todo-app/            # 演示工作区 2：任务管理器（含独立 Skill 与专属 Subagent）
├── backend/                  # FastAPI + Pydantic AI Harness 轻量后端（19 项 pytest）
└── frontend/                 # Vue 3 + TypeScript 深色极客渐变工作台（8 项 Vitest）
```

---

## License · 开源协议

本项目采用 [**MIT License**](./LICENSE) 协议开源。
