# One-Shot 工程复现提示词（PROMPT.md）

> 本文档是发给另一名 Coding Agent 的**单轮（One-Shot）完整工程指令**。除精确的技术契约外，重点阐明每项架构选择背后的**设计权衡、需求优先级、异常边界与行为验收标准**，确保接收者在单轮输入下做出一致且高水准的工程决策。

---

你是一名资深全栈架构师与前端体验工程师。请在本仓库中从零开始，采用 **TDD（测试驱动开发）** 构建一个可本地运行的 **Vue 3 + FastAPI + Pydantic AI（及 Pydantic AI Harness）Coding Agent Web 应用**，并全程保持中文代码注释与语义化中文 Git 提交历史。

## 1. 需求优先级（严格按序收敛，禁止主次倒置）

- **MUST（核心闭环，必须 100% 稳定交付）**：
  1. 接入 DeepSeek 开放平台（`DeepSeekProvider` + `OpenAIChatModel`）并支持流式对话、思考过程折叠与思考强度切换（关闭 / 低 / 中 / 高）。
  2. 基于 `pydantic-ai-harness` 复用文件读写、搜索与 Shell 工具，实现 **「编辑需审批」**（只读自动放行、写文件与命令挂起审批）与 **「全自动」**（工作区内自动读写）双模式切换。
  3. 审批卡片展示文件 **Unified Diff** 或 Shell 命令，支持批准、批量批准、附带建议拒绝，并在跨 HTTP 请求后准确恢复执行。
  4. 按 **Global / Workspace** 来源管理多文件 Skill 技能包（`SKILL.md` + `scripts/` + `references/`），支持预览、编辑保存与下一轮对话热生效。
  5. 审批挂起或任务流式执行期间，前后端双重锁定工作区切换与重置（后端返回 `409 Conflict`），防止审批恢复落入错误目录。
- **SHOULD（高价值工程闭环，核心通过后立即完成）**：
  6. 复用底层 Git 实现工作区 **变更总览、文件级 Diff 与安全回滚**——回滚时必须保护用户在 Agent 介入前已有的未提交修改。
  7. 基于原生 `SubAgents` 实现可配置 Subagent 协作与嵌套执行轨迹透视（含共享 `DeferredStateStore` 支持子 Agent 审批转发）。
  8. 预置双演示工作区（`demo-workspace` / `demo-todo-app`）支持动态切换、一键重置与首轮自动总结会话标题。
- **OPTIONAL（锦上添花，绝不挤占核心稳定性）**：
  9. 代码块一键复制、智能吸底滚动与回底按钮、运行期临时填写 API Key（内存驻留不落盘）与 OpenAI 兼容端点回退。

---

## 2. 核心架构决策与设计权衡（Why, Not Just What）

在动手写代码前，先对齐以下 8 项不可妥协的设计理由，避免实现过程中偏离架构意图：

| 决策点 | 选择方案 | 为什么这样设计（权衡与依据） |
| --- | --- | --- |
| **流式传输协议** | **SSE**（`POST` 返回 `text/event-stream`）而非 WebSocket | Agent 输出本质是「短指令上行 + 高吞吐单向下行流」；审批决策天然是独立的 `POST /approve` 事务。SSE 复用标准 HTTP 语义、无状态连接管理、穿透本地 Vite 代理与反向代理成本极低，且避免 WebSocket 心跳/断线重连状态机复杂度。 |
| **审批挂起与恢复** | `DeferredToolRequests` + `DeferredToolResults` + 共享 `DeferredStateStore` | 用户审查 Diff 可能耗时数分钟，绝不能靠挂起一个长 HTTP 协程苦等审批。借助 Pydantic AI 原生延迟工具协议，在审批点优雅结束当前 HTTP 流并持久化消息历史，待用户决策后再发新请求续跑；对子 Agent 转发审批必须共享 `InMemoryDeferredStateStore` 并使用 `delegated_requests()`/`delegated_results()`，否则重建 Agent 实例后会丢失子上下文。 |
| **双层消息持久化** | UI 展示记录（`ChatMessageRecord`）与 `ModelMessage` 历史分离存储 | `ModelMessage` 面向 LLM 协议（含工具调用 ID、reasoning_content、instruction delta），直接渲染会造成 UI 耦合与历史回放脆弱；前端需要聚合后的思考耗时、工具状态、审批 Diff 与合并后的 Subagent 嵌套树。双层存储让模型协议演进与界面展示完全解耦。 |
| **Skill 覆盖策略** | **Workspace 优先覆盖 Global**（`duplicate_names='keep_first'`） | 全局 Skill 沉淀个人/团队通用方法论（如代码审查、TDD），而具体项目往往有定制规范。采用「局部覆盖全局 + 显式标注被覆盖状态」，既保留复用效率，又避免同名冲突崩溃。 |
| **单元测试策略** | 使用 `FunctionModel(stream_function=...)` 而非真实 LLM | 真实 LLM 具备非确定性、网络抖动、计费成本与限流风险，无法作为 CI 确定性回归基线。`FunctionModel` 可精确编排「思考 → 只读 → 触发审批 → 批准/拒绝恢复 → 子 Agent 委派」全链路，在毫秒级稳定验证真实 Harness Capabilities。 |
| **SDK 复用 vs 自研边界** | **能力层 100% 复用 SDK；编排/协议/安全层轻量自研** | 文件工具、Shell、仓库上下文、权限拦截、渐进式 Skills、SubAgents 调度与思考参数翻译全部交给 `pydantic-ai` 与 `pydantic-ai-harness`；自研代码严格聚焦于：SSE 事件归一化、审批前 Diff 预计算、路径穿越防御、工作区状态锁与 Git 安全回滚。 |
| **深色极客渐变 UI 语义** | 暗夜低饱和基底（`#060812`）+ 高区分度功能语义色 | Coding Agent 单轮回复同时混杂推理链、多步只读/写工具、嵌套子 Agent 与高危审批，纯单色文本极易产生阅读疲劳。通过固定语义色编码（**霓虹紫=思考、电光青=只读、琥珀玫红=待审批、紫粉=Subagent、翡翠绿=全自动/新增行**），让用户 0.5 秒内即可定位需要人工介入的节点。 |
| **变更审查与安全回滚** | 审批期锁定工作区 + Agent 运行前快照保护用户原改动 | 单次工具 Diff 只覆盖「改前审批」，缺乏「任务完成后的全局复盘」。复用底层 Git 提供任务级变更总览，并在每轮运行前记录用户已有的未提交文件快照——回滚时仅还原至 Agent 介入前状态、严禁触碰仅由用户修改的文件，避免 `git checkout` 误伤用户心血。 |

---

## 3. 推荐开发执行顺序

1. **阶段 1 · SDK 契约探针**：创建虚拟环境安装 `pydantic-ai` 与 `pydantic-ai-harness[coder]`，先用最小脚本验证当前版本中 `Coder`、`Permissions`、`Skills`、`SubAgents`、`WindowsWorkspace/LocalWorkspace`、`FunctionToolResultEvent.part.content` 与 `delegated_requests` 的真实签名，消除 API 幻觉。
2. **阶段 2 · 最小核心闭环（TDD）**：按「先写失败测试 → 最小实现 → Ruff/Vitest 绿灯 → 中文提交」节奏，打通 `SkillService` / `WorkspaceService` / `DiffPreview` → `AgentFactory` & `AgentRunner`（流式 + 审批挂起恢复）→ Vue 3 对话与审批卡片。
3. **阶段 3 · 高阶闭环与视觉打磨**：依次补齐 P0 工作区锁定、P1 Git 变更总览与安全回滚、多文件 Skill 技能包（`scripts/*.py` + `references/*.md`）、可配置 Subagent、自动会话标题总结、CI 工作流与 `README.md`。

---

## 4. 关键架构与协议约束

- **目录结构**：`backend/`（FastAPI + `app/{agent,services,routers}` + `tests/`）、`frontend/`（Vue 3 + Vite + TS + Tailwind v4 + Vitest）、`skills/global/`、`agents/`、`demo-workspace/`、`demo-todo-app/`、`.github/workflows/ci.yml`。
- **REST 接口**：
  - `/api/settings`（`GET/PATCH`）、`/api/sessions`（CRUD + `POST /{id}/messages` SSE + `POST /{id}/approve` SSE）；
  - `/api/skills`（列表、`GET/PUT/POST/DELETE /{scope}/{slug}` 及附属文件 `/{scope}/{slug}/files`）；
  - `/api/subagents`（`GET/POST/PATCH/DELETE`）；
  - `/api/workspace`（`/presets`、`/switch`、`/reset`、`/tree`、`/file`、`/changes`、`/changes/diff`、`/changes/revert`）。
- **SSE 事件集**：`run_start`（含 `resolved_model`）、`thinking_delta`、`text_delta`、`tool_call_start`、`tool_result`（优先读取 `FunctionToolResultEvent.part.content`）、`subagent_start`、`subagent_event`（连续 `thinking`/`text` 增量需合并防 JSON 膨胀）、`subagent_end`、`approval_required`（含 `diff_preview` 与 `agent_path`）、`session_title_updated`、`usage_update`（读取 `result.usage` 属性）、`run_end`、`error`。
- **平台兼容硬约束**：
  - Windows 下 `WindowsWorkspace` 需注入当前 `.venv` 目录到 `PATH`，使 `python`/`pytest` 开箱可用；
  - Windows 启动 Uvicorn 禁止加 `--reload`（否则回退 `SelectorEventLoop` 导致异步 Shell 抛出空消息 `NotImplementedError`）；
  - Vite 配置显式绑定 `host: '127.0.0.1', port: 5173`，确保 `127.0.0.1:5173` 在 Windows 稳定可访问。

---

## 5. 异常处理矩阵（必须全部显式兜底）

| 异常场景 | 预期后端行为 | 预期前端行为 |
| --- | --- | --- |
| **API Key 未配置或无效** | 拦截或捕获模型认证错误，返回带明确类型与中文提示的 `error` SSE 事件（严禁输出空白 `Agent 执行出错：`） | 顶部状态标橙色脉冲 + 输入区引导横幅，点击可打开设置弹窗临时填入 |
| **网络异常 / 上游超时** | 捕获异常并记录日志栈，通过 `error` 事件优雅关闭 SSE 流且持久化已生成部分 | 解除流式锁定态，在对话底部展示清晰红色错误条，允许用户重试 |
| **用户拒绝工具审批** | 通过 `ToolDenied(message=用户建议)` 恢复运行，将拒绝理由喂回模型，不修改目标文件 | 审批卡片原地转为「已拒绝」，Agent 根据建议调整后续方案 |
| **用户主动中断 SSE** | 后端感知连接关闭并取消生产者协程，保存当前已落盘状态 | 点击「停止生成」触发 `AbortController.abort()`，立即释放输入区 |
| **文件不存在 / 路径穿越** | 所有路径操作统一 `resolve()` + `relative_to(root)` 校验，越界或不存在返回 `400/404` 中文提示 | 友好提示错误，绝不泄露宿主机工作区外路径或敏感文件 |
| **审批期或执行期切换/重置工作区** | 检测到活跃运行或任意会话存在 `pending_approvals`，直接返回 `409 Conflict` | 工作区下拉框与重置按钮置灰锁定，显示「执行中或待审批，已锁定工作区切换」 |

---

## 6. 行为验收场景（Given-When-Then）

1. **审批流与 Diff 闭环**：
   - **Given** 会话处于「编辑需审批」模式，活跃工作区为 `demo-workspace`；
   - **When** 用户要求修复 `calculator.py` 中的折扣计算缺陷；
   - **Then** Agent 自动完成 `read_file`，在调用 `edit_file` 时暂停并推送含红绿 Unified Diff 的审批卡片（磁盘文件尚未改动）；用户点击「批准执行」后文件成功更新并返回最终总结。
2. **拒绝审批与状态一致锁定**：
   - **Given** 上述 `edit_file` 正处于待审批挂起状态；
   - **When** 用户尝试调用 `/api/workspace/switch` 切换至 `demo-todo-app`；
   - **Then** 后端拒绝并返回 `409 Conflict`；随后用户在审批卡填写拒绝建议并点击「拒绝」，原文件保持不变，工作区切换锁自动解除。
3. **Git 变更总览与用户原修改保护回滚**：
   - **Given** 用户在 Agent 运行前已对 `calculator.py` 做了未提交注释修改，并对 `notes.txt` 写了本地草稿；
   - **When** Agent 在 `calculator.py` 上新增修复后，用户点击「安全回滚本次 Agent 变更」；
   - **Then** `calculator.py` 精准恢复为含用户原注释的运行前快照，且 `notes.txt` 完全不受影响；尝试单独回滚 `notes.txt` 会被后端安全拦截。
4. **多工作区与双源 Skill 热更新**：
   - **Given** 用户在 Skills 面板编辑 `code-review/SKILL.md` 或 `scripts/static_audit.py` 并保存；
   - **When** 切换工作区 `demo-workspace` ↔ `demo-todo-app`；
   - **Then** Workspace 专属 Skill 随目录动态切换，Global Skill 保持共享且标注覆盖状态，编辑内容在下一轮对话零重启生效。
5. **Subagent 协作与转发审批**：
   - **Given** 已启用 `@explorer`、`@reviewer` 与 `@self`；
   - **When** 主 Agent 调用 `delegate_task` 委派 `@self` 在审批模式下修改文件；
   - **Then** 对话流实时渲染嵌套 Subagent 卡片与内部工具轨迹，并弹出标注 `来自 Subagent @self` 的审批卡，批准后跨请求恢复子 Agent 完成落盘。

---

## 7. 交付前自检清单

- [ ] **启动验证**：按 `README.md` 独立启动后端（`8000`）与前端（`5173`），确认 `/api/health` 返回 `200 OK`，控制台 0 报错。
- [ ] **自动化测试与 CI**：后端 `pytest -v` 与 `ruff check app tests` 全部通过；前端 `pnpm test`、`pnpm type-check`、`pnpm build` 全部通过；GitHub Actions CI 配置有效。
- [ ] **演示环境洁净**：清理运行期 `backend/data/sessions/`、`.pydantic-ai-harness/` 与缓存文件，确保演示目录处于初始待修复状态。
- [ ] **文档一致性**：`README.md` 包含真实产品静态截图、CI Badge、精准架构图与跨平台启动指令。
- [ ] **密钥零泄露**：扫描全量 Git 历史确认无任何真实 API Key，`.env` 在 `.gitignore` 中被严格忽略。
