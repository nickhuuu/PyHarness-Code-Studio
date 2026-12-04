import type {
  ChatMessageRecord,
  ExecutionMode,
  GitFileChangeItem,
  GitFileDiffResponse,
  PendingApprovalItem,
  RevertChangeResponse,
  SessionDetail,
  SessionSummary,
  SettingsStatus,
  SkillDetail,
  SkillFileContent,
  SkillItem,
  SkillScope,
  StreamEvent,
  SubagentDescriptor,
  SubagentScope,
  ThinkingEffort,
  WorkspaceFileContent,
  WorkspaceNode,
  WorkspacePreset,
} from '@/types/protocol'

interface DemoWorkspaceData {
  preset: WorkspacePreset
  files: Record<string, { content: string; language: string }>
  changes: Array<{
    item: GitFileChangeItem
    diff: string
  }>
  skills: DemoSkillRecord[]
  subagents: SubagentDescriptor[]
}

interface DemoSkillRecord {
  slug: string
  name: string
  description: string
  scope: SkillScope
  raw_content: string
  extra_files: Record<string, { content: string; language: string }>
  updated_at: string
}

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

function detectLanguage(path: string): string {
  const lower = path.toLowerCase()
  if (lower.endsWith('.py')) return 'python'
  if (lower.endsWith('.md')) return 'markdown'
  if (lower.endsWith('.ts') || lower.endsWith('.tsx')) return 'typescript'
  if (lower.endsWith('.json')) return 'json'
  if (lower.endsWith('.yml') || lower.endsWith('.yaml')) return 'yaml'
  return 'plaintext'
}

function parseSkillBody(raw: string): {
  name?: string
  description?: string
  body: string
  frontmatter: Record<string, unknown>
} {
  const match = raw.match(/^---\s*\r?\n([\s\S]*?)\r?\n---\s*\r?\n?([\s\S]*)$/)
  if (!match) {
    return { body: raw, frontmatter: {} }
  }
  const frontmatter: Record<string, unknown> = {}
  for (const line of match[1].split(/\r?\n/)) {
    const idx = line.indexOf(':')
    if (idx > 0) {
      const k = line.slice(0, idx).trim()
      const v = line.slice(idx + 1).trim()
      if (k) frontmatter[k] = v
    }
  }
  return {
    name: typeof frontmatter.name === 'string' ? frontmatter.name : undefined,
    description: typeof frontmatter.description === 'string' ? frontmatter.description : undefined,
    body: match[2].trim(),
    frontmatter,
  }
}

function buildTreeFromFiles(files: Record<string, { content: string; language: string }>): WorkspaceNode[] {
  const root: WorkspaceNode[] = []

  function ensureDir(nodes: WorkspaceNode[], name: string, path: string): WorkspaceNode {
    let existing = nodes.find((n) => n.kind === 'directory' && n.name === name)
    if (!existing) {
      existing = { name, path, kind: 'directory', size: null, children: [] }
      nodes.push(existing)
    }
    return existing
  }

  for (const [filePath, meta] of Object.entries(files)) {
    const parts = filePath.split('/')
    let current = root
    let acc = ''
    for (let i = 0; i < parts.length; i += 1) {
      const part = parts[i]
      acc = acc ? `${acc}/${part}` : part
      if (i === parts.length - 1) {
        current.push({
          name: part,
          path: filePath,
          kind: 'file',
          size: new TextEncoder().encode(meta.content).length,
          children: [],
        })
      } else {
        const dir = ensureDir(current, part, acc)
        current = dir.children
      }
    }
  }

  function sortNodes(nodes: WorkspaceNode[]) {
    nodes.sort((a, b) => {
      if (a.kind !== b.kind) return a.kind === 'directory' ? -1 : 1
      return a.name.localeCompare(b.name)
    })
    for (const n of nodes) {
      if (n.children.length > 0) sortNodes(n.children)
    }
  }

  sortNodes(root)
  return root
}

const CALCULATOR_DIFF = `--- a/calculator.py
+++ b/calculator.py
@@ -37,7 +37,9 @@
     注意：此处刻意保留了一个演示缺陷——当序列为空时未抛出清晰的 ValueError，
     且求和逻辑可作为 Agent 演示修改与审批的素材。
     """
+    if not numbers:
+        raise ValueError("数值序列不能为空")
     return sum(numbers) / len(numbers)
 
 
@@ -51,5 +53,5 @@
         raise ValueError("原价不能为负数")
     if not 0 <= discount_percent <= 100:
         raise ValueError("折扣百分比必须在 0 到 100 之间")
-    # 演示用小缺陷：此处错写成了 price * (discount_percent / 100)，而非减免后的价格
-    return round(price * (discount_percent / 100), 2)
+    # 按减免百分比计算折后价（例如 100 元减免 20% -> 80.00 元）
+    return round(price * (1 - discount_percent / 100), 2)`

const README_USER_DIFF = `--- a/README.md
+++ b/README.md
@@ -1,4 +1,6 @@
 # Demo Calculator Workspace
 
 用于演示 ORION Coder 的本地代码阅读、Diff 审批与自动化测试工作流。
+
+> 本地用户未提交备注：待补充边界测试说明（安全回滚将保留此修改）。`

const TODO_DIFF = `--- a/todo_store.py
+++ b/todo_store.py
@@ -50,4 +50,4 @@
 
     def list_pending(self) -> list[TodoItem]:
-        """返回所有未完成任务（演示缺陷：尚未按 priority 升序排列）。"""
-        return [item for item in self._items if not item.done]
+        """返回所有未完成任务，按 (priority, id) 升序排列。"""
+        return sorted((item for item in self._items if not item.done), key=lambda x: (x.priority, x.id))`

function createInitialGlobalSkills(): DemoSkillRecord[] {
  return [
    {
      slug: 'code-review',
      name: 'code-review',
      description: '完整的代码审查技能包：结合 AST 静态审计脚本与安全/边界检查清单，对工作区代码执行结构化、可复现的深度审查。',
      scope: 'global',
      updated_at: '2026-12-03T10:30:00Z',
      raw_content: `---
name: code-review
description: 完整的代码审查技能包：结合 AST 静态审计脚本与安全/边界检查清单，对工作区代码执行结构化、可复现的深度审查。
---

# 结构化代码审查技能包（含静态审计脚本）

当用户请求代码审查、缺陷排查或合并前质量评估时，请按以下**四步协议**执行：

## 步骤 1：先运行附属 AST 静态审计脚本
\`\`\`bash
python <本Skill目录>/scripts/static_audit.py .
\`\`\`
脚本会自动检测：裸 \`except:\`、可变默认参数、危险调用（\`eval\`/\`exec\`）、公开函数缺失类型注解或文档字符串等问题，并输出 JSON 报告。

## 步骤 2：按需查阅参考检查清单
阅读 \`references/review_checklist.md\`，结合业务语义人工复核逻辑缺陷（例如折扣公式方向、空集合除零、路径穿越边界等）。

## 步骤 3：核对单元测试覆盖率
阅读配套 \`test_*.py\` 文件，确认关键边界条件与异常分支是否已有自动化测试覆盖。

## 步骤 4：按统一模板输出审查报告
- **🔴 严重缺陷（Blocker）**：逻辑错误、运行时异常或安全漏洞
- **🟡 改进建议（Suggestion）**：边界防护、类型注解、可读性与测试缺口
- **🟢 工程亮点（Highlight）**：值得肯定的设计或实现细节`,
      extra_files: {
        'scripts/static_audit.py': {
          language: 'python',
          content: `"""AST 静态代码审计脚本（演示预览版）。"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path


def audit_file(path: Path) -> list[dict[str, object]]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    findings: list[dict[str, object]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append({"file": str(path), "line": node.lineno, "rule": "bare-except"})
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            if node.returns is None:
                findings.append({"file": str(path), "line": node.lineno, "rule": "missing-return-type"})
    return findings


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    results = [item for p in sorted(root.rglob("*.py")) for item in audit_file(p)]
    print(json.dumps({"scanned": str(root), "findings": results}, ensure_ascii=False, indent=2))
`,
        },
        'references/review_checklist.md': {
          language: 'markdown',
          content: `# 代码审查检查清单

- [ ] **公式与方向性校验**：折扣、汇率、排序升/降序是否与文档契约一致
- [ ] **空输入与零值边界**：空序列求均值、除零、空字符串标题是否显式抛错
- [ ] **异常类型精确性**：避免裸 \`except:\`，优先抛出 \`ValueError\` / \`KeyError\` / \`ZeroDivisionError\`
- [ ] **测试独立性**：每个缺陷至少对应一条可复现的单元测试`,
        },
      },
    },
    {
      slug: 'tdd-workflow',
      name: 'tdd-workflow',
      description: '测试驱动开发（红-绿-重构）完整技能包：提供标准化三步循环指南、自动化 pytest 门禁脚本与边界用例设计模板。',
      scope: 'global',
      updated_at: '2026-12-03T10:25:00Z',
      raw_content: `---
name: tdd-workflow
description: 测试驱动开发（红-绿-重构）完整技能包：提供标准化三步循环指南、自动化 pytest 门禁脚本与边界用例设计模板。
---

# TDD 测试驱动开发技能包（含测试门禁脚本）

在工作区新增功能或修复缺陷时，严格执行 **Red → Green → Refactor** 闭环：

1. **红灯（Red）**：先在 \`test_*.py\` 中编写能精准复现缺陷的失败用例并运行门禁脚本确认失败。
2. **绿灯（Green）**：编写最少且清晰的实现代码，复跑门禁脚本确认全部测试通过。
3. **重构（Refactor）**：整理函数命名、补充中文文档字符串与类型注解，确保零回归。`,
      extra_files: {
        'scripts/run_tdd_gate.py': {
          language: 'python',
          content: `"""自动化 pytest 门禁脚本。"""
import subprocess
import sys

raise SystemExit(subprocess.call([sys.executable, "-m", "pytest", "-v"]))
`,
        },
        'references/pytest_patterns.md': {
          language: 'markdown',
          content: `# Pytest 常用边界用例模板

\`\`\`python
@pytest.mark.parametrize("price,discount,expected", [
    (100.0, 20.0, 80.0),
    (100.0, 0.0, 100.0),
    (100.0, 100.0, 0.0),
])
def test_discount_price(price: float, discount: float, expected: float) -> None:
    assert discount_price(price, discount) == pytest.approx(expected)
\`\`\``,
        },
      },
    },
  ]
}

function createInitialGlobalSubagents(): SubagentDescriptor[] {
  return [
    {
      name: 'explorer',
      title: '代码探索员',
      role: '只读代码库调研',
      description: '专注于快速遍历目录、搜索符号、阅读源码与提炼项目结构，绝不修改文件。',
      readonly: true,
      enabled: true,
      scope: 'global',
      instructions:
        '你是只读代码库探索专家（explorer）。高效检索并阅读工作区文件，梳理目录结构、关键函数签名与潜在缺陷，严禁修改任何文件。',
      file_path: 'agents/explorer.md',
      overridden_by_workspace: false,
    },
    {
      name: 'reviewer',
      title: '代码审查官',
      role: '只读质量与安全审查',
      description: '从边界条件、缺陷风险、安全性与测试覆盖率角度对代码给出结构化审查报告。',
      readonly: true,
      enabled: true,
      scope: 'global',
      instructions:
        '你是严谨的代码审查专家（reviewer）。围绕正确性与边界条件、安全边界、类型注解与测试缺口输出结构化中文审查意见，严禁直接修改文件。',
      file_path: 'agents/reviewer.md',
      overridden_by_workspace: false,
    },
    {
      name: 'test-writer',
      title: '测试工程师',
      role: '单元测试编写与补齐',
      description: '专精于按 TDD 思路为目标模块设计边界用例、编写 pytest 测试并验证通过（遵循审批权限）。',
      readonly: false,
      enabled: true,
      scope: 'global',
      instructions:
        '你是专注于测试驱动开发（TDD）的测试工程师（test-writer）。识别未覆盖的边界条件并补充 pytest 单元测试，所有写操作遵循主会话审批模式。',
      file_path: 'agents/test-writer.md',
      overridden_by_workspace: false,
    },
  ]
}

function createInitialWorkspaces(): Record<string, DemoWorkspaceData> {
  return {
    'demo-workspace': {
      preset: {
        id: 'demo-workspace',
        name: 'demo-workspace',
        path: './demo-workspace',
        description: 'Python 计算工具演示库（含折扣公式缺陷与专属规范 Skill）',
        resettable: true,
        active: true,
      },
      files: {
        'README.md': {
          language: 'markdown',
          content: `# Demo Calculator Workspace

用于演示 ORION Coder 的本地代码阅读、Diff 审批与自动化测试工作流。

> 本地用户未提交备注：待补充边界测试说明（安全回滚将保留此修改）。`,
        },
        'calculator.py': {
          language: 'python',
          content: `"""演示工作区计算工具模块。"""

from __future__ import annotations

from collections.abc import Sequence


def add(a: float, b: float) -> float:
    """计算两数之和。"""
    return a + b


def subtract(a: float, b: float) -> float:
    """计算两数之差。"""
    return a - b


def multiply(a: float, b: float) -> float:
    """计算两数之积。"""
    return a * b


def divide(a: float, b: float) -> float:
    """计算两数之商，除数为 0 时抛出 ZeroDivisionError。"""
    if b == 0:
        raise ZeroDivisionError("除数不能为 0")
    return a / b


def average(numbers: Sequence[float]) -> float:
    """计算数值序列的算术平均值。"""
    if not numbers:
        raise ValueError("数值序列不能为空")
    return sum(numbers) / len(numbers)


def discount_price(price: float, discount_percent: float) -> float:
    """根据折扣百分比计算折后价格。"""
    if price < 0:
        raise ValueError("原价不能为负数")
    if not 0 <= discount_percent <= 100:
        raise ValueError("折扣百分比必须在 0 到 100 之间")
    # 按减免百分比计算折后价（例如 100 元减免 20% -> 80.00 元）
    return round(price * (1 - discount_percent / 100), 2)
`,
        },
        'test_calculator.py': {
          language: 'python',
          content: `"""calculator 模块的单元测试。"""

import pytest

from calculator import add, average, discount_price, divide, multiply, subtract


def test_basic_arithmetic() -> None:
    assert add(2, 3) == 5
    assert subtract(10, 4) == 6
    assert multiply(3, 7) == 21
    assert divide(9, 2) == pytest.approx(4.5)


def test_divide_by_zero() -> None:
    with pytest.raises(ZeroDivisionError):
        divide(10, 0)


def test_average_normal() -> None:
    assert average([10, 20, 30]) == pytest.approx(20.0)


def test_discount_price_expected() -> None:
    assert discount_price(100.0, 20.0) == pytest.approx(80.0)
`,
        },
        '.agents/skills/demo-project-conventions/SKILL.md': {
          language: 'markdown',
          content: `---
name: demo-project-conventions
description: demo-workspace 计算库的专属编码规范技能包：包含类型注解/中文注释校验脚本与项目约定说明。
---

# Demo Workspace（计算库）专属规范技能包

1. 所有公开函数必须提供完整 PEP 484 参数与返回类型注解。
2. \`average([])\` 遇到空序列应抛出 \`ValueError("数值序列不能为空")\`。
3. 修改完成后执行校验脚本与 \`python -m pytest -v\`。`,
        },
      },
      changes: [
        {
          item: {
            path: 'calculator.py',
            status: 'modified',
            additions: 4,
            deletions: 2,
            agent_modified: true,
            had_user_edits_before_agent: false,
            safe_to_revert: true,
          },
          diff: CALCULATOR_DIFF,
        },
        {
          item: {
            path: 'README.md',
            status: 'modified',
            additions: 2,
            deletions: 0,
            agent_modified: false,
            had_user_edits_before_agent: true,
            safe_to_revert: false,
          },
          diff: README_USER_DIFF,
        },
      ],
      skills: [
        {
          slug: 'demo-project-conventions',
          name: 'demo-project-conventions',
          description: 'demo-workspace 计算库的专属编码规范技能包：包含类型注解/中文注释校验脚本与项目约定说明。',
          scope: 'workspace',
          updated_at: '2026-12-03T11:00:00Z',
          raw_content: `---
name: demo-project-conventions
description: demo-workspace 计算库的专属编码规范技能包：包含类型注解/中文注释校验脚本与项目约定说明。
---

# Demo Workspace（计算库）专属规范技能包

在修改 \`demo-workspace\` 内的任何 Python 代码时，必须遵循以下规范：

1. **类型注解与中文注释**：所有公开函数必须提供完整 PEP 484 参数与返回类型注解，并附带简洁的中文文档字符串。
2. **异常规范**：
   - 除法遇到 \`0\` 抛出 \`ZeroDivisionError("除数不能为 0")\`；
   - \`average([])\` 遇到空序列应抛出 \`ValueError("数值序列不能为空")\`。
3. **强制运行项目规范脚本与测试**：
   \`\`\`bash
   python .agents/skills/demo-project-conventions/scripts/verify_conventions.py
   python -m pytest -v
   \`\`\``,
          extra_files: {
            'scripts/verify_conventions.py': {
              language: 'python',
              content: `"""校验 demo-workspace 的类型注解与中文文档字符串规范。"""
import ast
from pathlib import Path

tree = ast.parse(Path("calculator.py").read_text(encoding="utf-8"))
for node in tree.body:
    if isinstance(node, ast.FunctionDef):
        assert node.returns is not None, f"{node.name} 缺少返回类型注解"
        assert ast.get_docstring(node), f"{node.name} 缺少文档字符串"
print("OK: calculator.py 符合项目编码规范")
`,
            },
          },
        },
      ],
      subagents: [],
    },
    'demo-todo-app': {
      preset: {
        id: 'demo-todo-app',
        name: 'demo-todo-app',
        path: './demo-todo-app',
        description: '任务管理器演示库（含独立领域 Skill 与专属 @domain-architect 子 Agent）',
        resettable: true,
        active: false,
      },
      files: {
        'README.md': {
          language: 'markdown',
          content: `# Demo Todo App

第二个演示工作区，用于展示多工作区切换时 Workspace Skills 与 Workspace Subagents 的实时热切换。`,
        },
        'todo_store.py': {
          language: 'python',
          content: `"""轻量任务管理模块（第二演示工作区）。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class TodoItem:
    id: int
    title: str
    priority: int = 2
    done: bool = False
    tags: list[str] = field(default_factory=list)


class TodoStore:
    def __init__(self) -> None:
        self._items: list[TodoItem] = []
        self._next_id = 1

    def add(self, title: str, priority: int = 2, tags: list[str] | None = None) -> TodoItem:
        cleaned = title.strip()
        if not cleaned:
            raise ValueError("任务标题不能为空")
        if priority not in (1, 2, 3):
            raise ValueError("优先级仅支持 1（高）、2（中）、3（低）")
        item = TodoItem(id=self._next_id, title=cleaned, priority=priority, tags=list(tags or []))
        self._next_id += 1
        self._items.append(item)
        return item

    def complete(self, item_id: int) -> TodoItem:
        for item in self._items:
            if item.id == item_id:
                item.done = True
                return item
        raise KeyError(f"未找到任务 ID：{item_id}")

    def list_pending(self) -> list[TodoItem]:
        """返回所有未完成任务（演示缺陷：尚未按 priority 升序排列）。"""
        return [item for item in self._items if not item.done]
`,
        },
        'test_todo_store.py': {
          language: 'python',
          content: `"""todo_store 单元测试。"""

import pytest
from todo_store import TodoStore


def test_add_and_complete_todo() -> None:
    store = TodoStore()
    task = store.add("完善 Skill 技能包", priority=1)
    assert task.id == 1
    assert store.complete(task.id).done is True
    assert store.list_pending() == []


def test_pending_sorted_by_priority() -> None:
    store = TodoStore()
    store.add("低优先级杂项", priority=3)
    store.add("高优先级修复", priority=1)
    store.add("中优先级评审", priority=2)
    assert [item.priority for item in store.list_pending()] == [1, 2, 3]
`,
        },
      },
      changes: [
        {
          item: {
            path: 'todo_store.py',
            status: 'modified',
            additions: 2,
            deletions: 2,
            agent_modified: true,
            had_user_edits_before_agent: false,
            safe_to_revert: true,
          },
          diff: TODO_DIFF,
        },
      ],
      skills: [
        {
          slug: 'todo-domain-rules',
          name: 'todo-domain-rules',
          description: 'demo-todo-app 工作区专属领域规范技能包：约束 TodoItem 优先级定义、状态转换规则与结构检查脚本。',
          scope: 'workspace',
          updated_at: '2026-12-03T11:10:00Z',
          raw_content: `---
name: todo-domain-rules
description: demo-todo-app 工作区专属领域规范技能包：约束 TodoItem 优先级定义、状态转换规则与结构检查脚本。
---

# Todo 应用领域规范（Workspace 专属 Skill）

1. **优先级定义**：\`1 = 高优先级\`、\`2 = 中优先级\`、\`3 = 低优先级\`，列表输出默认按 \`(priority, id)\` 升序排列。
2. **不可变外部引用**：对外返回任务列表或标签时避免暴露内部可变容器引用。
3. **验证命令**：\`python -m pytest -v\``,
          extra_files: {
            'scripts/check_todo_schema.py': {
              language: 'python',
              content: `"""验证 TodoItem 字段定义与优先级约束。"""
from todo_store import TodoStore

store = TodoStore()
item = store.add("Schema Check", priority=1)
assert item.priority in (1, 2, 3)
print("OK: todo schema check passed")
`,
            },
          },
        },
      ],
      subagents: [
        {
          name: 'domain-architect',
          title: '领域架构师',
          role: 'Todo 工作区专属架构顾问',
          description: '仅在 demo-todo-app 工作区生效的专属子 Agent，负责评估任务领域模型设计与接口扩展性。',
          readonly: true,
          enabled: true,
          scope: 'workspace',
          instructions:
            '你是 demo-todo-app 的专属领域架构师（domain-architect）。结合 todo-domain-rules 领域规范，审查任务数据结构、状态流转与扩展接口设计，不要直接修改代码。',
          file_path: 'demo-todo-app/.agents/agents/domain-architect.md',
          overridden_by_workspace: false,
        },
      ],
    },
  }
}

function createInitialSessions(): SessionDetail[] {
  return [
    {
      id: 'demo-session-showcase',
      title: '修复 calculator 折扣缺陷与多 Agent 协作',
      execution_mode: 'approve_edits',
      thinking_effort: 'medium',
      model: 'deepseek-chat',
      has_pending_approval: false,
      message_count: 2,
      created_at: '2026-12-03T12:00:00Z',
      updated_at: '2026-12-03T12:01:40Z',
      pending_approvals: [],
      messages: [
        {
          id: 'demo-msg-u1',
          role: 'user',
          content: '请先委派 @explorer 调研演示工作区，找出 calculator.py 中的 Bug 并修复，然后运行 pytest 验证全部测试通过。',
          thinking: '',
          thinking_ms: 0,
          tool_calls: [],
          subagents: [],
          pending_approvals: [],
          usage: null,
          created_at: '2026-12-03T12:00:00Z',
        },
        {
          id: 'demo-msg-a1',
          role: 'assistant',
          content: `已完成缺陷定位、人工 Diff 审批修复与单元测试验证：

### 修复摘要
1. **\`calculator.py:55\`（折扣公式缺陷）**：原实现 \`price * (discount_percent / 100)\` 计算的是减免额而非折后价，已更正为 \`round(price * (1 - discount_percent / 100), 2)\`。
2. **\`calculator.py:39\`（空序列边界防护）**：在 \`average()\` 开头补充空序列校验，抛出 \`ValueError("数值序列不能为空")\`，符合 \`demo-project-conventions\` 规范。

### 测试验证
- 执行 \`python -m pytest -v\`：**4 passed in 0.04s**（含 \`test_discount_price_expected\`）。
- 你可以在左侧 **「变更」** 标签页查看 \`calculator.py\` 的文件级 Unified Diff，或体验一键安全回滚（会保留 \`README.md\` 的用户未提交备注）。

> 💡 **预览模式提示**：你也可以切换到左侧 **「待审批演示」** 会话直接体验挂起审批卡，或在下方输入任意指令体验流式思考与交互审批。`,
          thinking:
            '用户要求先委派只读子 Agent @explorer 调研 demo-workspace 结构，再定位 calculator.py 中的缺陷并修复后跑 pytest。\n1. 先调用 delegate_task(@explorer) 读取目录和关键源码，避免污染主上下文。\n2. 发现两处问题：discount_price 漏写了 (1 - discount_percent / 100)，average 未对空序列做 ValueError 防护。\n3. 当前处于「编辑需审批」模式，调用 edit_file 提交 Unified Diff 等待人工确认，批准后运行 pytest 验证。',
          thinking_ms: 1480,
          resolved_model: 'deepseek-reasoner (simulated)',
          execution_mode: 'approve_edits',
          thinking_effort: 'medium',
          tool_calls: [
            {
              tool_call_id: 'tc-edit-calc-1',
              tool_name: 'edit_file',
              args: {
                path: 'calculator.py',
                old_string: 'return round(price * (discount_percent / 100), 2)',
                new_string: 'return round(price * (1 - discount_percent / 100), 2)',
              },
              status: 'approved',
              output: 'Successfully edited calculator.py (+4 / -2 lines)',
              duration_ms: 38,
              decision_message: null,
            },
            {
              tool_call_id: 'tc-pytest-1',
              tool_name: 'run_command',
              args: { command: 'python -m pytest -v' },
              status: 'completed',
              output: `collected 4 items

test_calculator.py::test_basic_arithmetic PASSED       [ 25%]
test_calculator.py::test_divide_by_zero PASSED         [ 50%]
test_calculator.py::test_average_normal PASSED         [ 75%]
test_calculator.py::test_discount_price_expected PASSED [100%]

====================== 4 passed in 0.04s ======================`,
              duration_ms: 312,
              decision_message: null,
            },
          ],
          subagents: [
            {
              tool_call_id: 'sub-explorer-1',
              agent_name: 'explorer',
              task: '扫描 demo-workspace 目录结构并排查 calculator.py 与 test_calculator.py 中的潜在缺陷',
              status: 'completed',
              duration_ms: 640,
              summary: '已定位 2 处问题：calculator.py:55 折扣公式少写 (1 - ratio)；calculator.py:40 average([]) 缺少空序列防护。',
              events: [
                {
                  type: 'subagent_event',
                  parent_call_id: 'sub-explorer-1',
                  agent_name: 'explorer',
                  kind: 'tool_call',
                  tool_call_id: 'sub-tc-1',
                  tool_name: 'list_directory',
                  args: { path: '.' },
                },
                {
                  type: 'subagent_event',
                  parent_call_id: 'sub-explorer-1',
                  agent_name: 'explorer',
                  kind: 'tool_result',
                  tool_call_id: 'sub-tc-1',
                  tool_name: 'list_directory',
                  output: 'README.md, calculator.py, test_calculator.py, .agents/',
                },
                {
                  type: 'subagent_event',
                  parent_call_id: 'sub-explorer-1',
                  agent_name: 'explorer',
                  kind: 'tool_call',
                  tool_call_id: 'sub-tc-2',
                  tool_name: 'read_file',
                  args: { path: 'calculator.py' },
                },
                {
                  type: 'subagent_event',
                  parent_call_id: 'sub-explorer-1',
                  agent_name: 'explorer',
                  kind: 'text',
                  content: '已确认 calculator.py:55 的 discount_price 公式方向错误，且 average() 缺少空序列异常检查。',
                },
              ],
            },
          ],
          pending_approvals: [],
          usage: {
            requests: 3,
            input_tokens: 2480,
            output_tokens: 790,
            total_tokens: 3270,
          },
          created_at: '2026-12-03T12:00:04Z',
        },
      ],
    },
    {
      id: 'demo-session-approval',
      title: '待审批演示：子 Agent Diff 审批与工作区锁',
      execution_mode: 'approve_edits',
      thinking_effort: 'high',
      model: 'deepseek-chat',
      has_pending_approval: true,
      message_count: 2,
      created_at: '2026-12-03T11:45:00Z',
      updated_at: '2026-12-03T11:46:10Z',
      pending_approvals: [
        {
          tool_call_id: 'demo-pending-edit-1',
          tool_name: 'edit_file',
          args: { path: 'calculator.py' },
          reason: '修改演示工作区源码文件（编辑需审批模式）',
          category: 'file_edit',
          diff_preview: CALCULATOR_DIFF,
          target_path: 'calculator.py',
          command: null,
          agent_path: ['self', 'test-writer'],
        },
      ],
      messages: [
        {
          id: 'demo-msg-u2',
          role: 'user',
          content: '请委派 @test-writer 修复 calculator.py 缺陷并准备提交变更（审批前请展示 Unified Diff）。',
          thinking: '',
          thinking_ms: 0,
          tool_calls: [],
          subagents: [],
          pending_approvals: [],
          usage: null,
          created_at: '2026-12-03T11:45:00Z',
        },
        {
          id: 'demo-msg-a2',
          role: 'assistant',
          content: '子 Agent `@test-writer` 已生成修复补丁并提交审批请求，请在下方琥珀色审批卡片中审查 Unified Diff 后选择 **「批准执行」** 或 **「拒绝并附建议」**。注意此时左侧工作区切换已自动锁定以保证状态一致性。',
          thinking:
            '当前会话处于 approve_edits 模式，子 Agent @test-writer 发起的 edit_file 请求将通过共享 InMemoryDeferredStateStore 转发至主会话人工审批。',
          thinking_ms: 920,
          resolved_model: 'deepseek-reasoner (simulated)',
          execution_mode: 'approve_edits',
          thinking_effort: 'high',
          tool_calls: [
            {
              tool_call_id: 'demo-pending-edit-1',
              tool_name: 'edit_file',
              args: { path: 'calculator.py' },
              status: 'awaiting_approval',
              output: '',
              duration_ms: 0,
            },
          ],
          subagents: [
            {
              tool_call_id: 'sub-tw-1',
              agent_name: 'test-writer',
              task: '生成 calculator.py 缺陷修复补丁并提交审批',
              status: 'running',
              duration_ms: 410,
              summary: '',
              events: [
                {
                  type: 'subagent_event',
                  parent_call_id: 'sub-tw-1',
                  agent_name: 'test-writer',
                  kind: 'thinking',
                  content: '对照 test_discount_price_expected 与 demo-project-conventions 规范，准备生成最小化修复 Diff。',
                },
              ],
            },
          ],
          pending_approvals: [
            {
              tool_call_id: 'demo-pending-edit-1',
              tool_name: 'edit_file',
              args: { path: 'calculator.py' },
              reason: '修改演示工作区源码文件（编辑需审批模式）',
              category: 'file_edit',
              diff_preview: CALCULATOR_DIFF,
              target_path: 'calculator.py',
              command: null,
              agent_path: ['self', 'test-writer'],
            },
          ],
          usage: null,
          created_at: '2026-12-03T11:45:05Z',
        },
      ],
    },
  ]
}

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException('Aborted', 'AbortError'))
      return
    }
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort)
      resolve()
    }, ms)
    function onAbort() {
      clearTimeout(timer)
      reject(new DOMException('Aborted', 'AbortError'))
    }
    signal?.addEventListener('abort', onAbort, { once: true })
  })
}

class DemoMockBackend {
  private activeWorkspaceId = 'demo-workspace'
  private apiKeyMasked = 'sk-demo-****-orion'
  private baseUrl = 'https://api.deepseek.com'
  private defaultModel = 'deepseek-chat'
  private workspaces = createInitialWorkspaces()
  private globalSkills = createInitialGlobalSkills()
  private globalSubagents = createInitialGlobalSubagents()
  private sessions = createInitialSessions()

  private get currentWorkspace(): DemoWorkspaceData {
    return this.workspaces[this.activeWorkspaceId] ?? this.workspaces['demo-workspace']
  }

  private getMergedSubagents(): SubagentDescriptor[] {
    const wsAgents = this.currentWorkspace.subagents
    const wsNames = new Set(wsAgents.map((a) => a.name))
    const globals = this.globalSubagents.map((g) => ({
      ...clone(g),
      overridden_by_workspace: wsNames.has(g.name),
    }))
    return [...clone(wsAgents), ...globals]
  }

  getSettings(): SettingsStatus {
    const presets: WorkspacePreset[] = Object.values(this.workspaces).map((ws) => ({
      ...clone(ws.preset),
      active: ws.preset.id === this.activeWorkspaceId,
    }))
    return {
      api_key_configured: true,
      api_key_masked: this.apiKeyMasked,
      base_url: this.baseUrl,
      default_model: this.defaultModel,
      available_models: ['deepseek-chat', 'deepseek-reasoner'],
      workspace_dir: this.currentWorkspace.preset.path,
      workspace_name: this.currentWorkspace.preset.name,
      workspace_resettable: this.currentWorkspace.preset.resettable,
      workspace_presets: presets,
      global_skills_dir: './skills/global',
      workspace_skills_dir: `${this.currentWorkspace.preset.path}/.agents/skills`,
      subagents: this.getMergedSubagents(),
    }
  }

  updateSettings(payload: {
    deepseek_api_key?: string
    deepseek_base_url?: string
    default_model?: string
  }): SettingsStatus {
    if (payload.deepseek_api_key) {
      const k = payload.deepseek_api_key.trim()
      this.apiKeyMasked = k.length > 8 ? `${k.slice(0, 4)}****${k.slice(-4)}` : 'sk-demo-****'
    }
    if (payload.deepseek_base_url) this.baseUrl = payload.deepseek_base_url
    if (payload.default_model) this.defaultModel = payload.default_model
    return this.getSettings()
  }

  getWorkspaceTree(): WorkspaceNode[] {
    return buildTreeFromFiles(this.currentWorkspace.files)
  }

  getWorkspaceFile(path: string): WorkspaceFileContent {
    const file = this.currentWorkspace.files[path]
    if (!file) {
      throw new Error(`演示工作区中未找到文件：${path}`)
    }
    const name = path.split('/').pop() ?? path
    return {
      path,
      name,
      content: file.content,
      size: new TextEncoder().encode(file.content).length,
      language: file.language,
    }
  }

  switchWorkspace(payload: { preset_id?: string; custom_path?: string }): SettingsStatus {
    if (payload.preset_id && this.workspaces[payload.preset_id]) {
      this.activeWorkspaceId = payload.preset_id
      return this.getSettings()
    }
    if (payload.custom_path) {
      throw new Error('纯前端预览模式仅支持内置演示工作区切换，自定义本地目录请部署完整后端后使用。')
    }
    return this.getSettings()
  }

  resetWorkspace(): WorkspaceNode[] {
    const fresh = createInitialWorkspaces()[this.activeWorkspaceId]
    if (fresh) {
      this.workspaces[this.activeWorkspaceId] = fresh
    }
    return this.getWorkspaceTree()
  }

  listWorkspaceChanges(): GitFileChangeItem[] {
    return clone(this.currentWorkspace.changes.map((c) => c.item))
  }

  getWorkspaceChangeDiff(path: string): GitFileDiffResponse {
    const found = this.currentWorkspace.changes.find((c) => c.item.path === path)
    if (!found) {
      throw new Error(`未找到 ${path} 的变更记录`)
    }
    return {
      path: found.item.path,
      status: found.item.status,
      diff: found.diff,
      agent_modified: found.item.agent_modified,
      had_user_edits_before_agent: found.item.had_user_edits_before_agent,
      safe_to_revert: found.item.safe_to_revert,
    }
  }

  revertWorkspaceChanges(payload: { path?: string; scope: 'file' | 'agent_only' }): RevertChangeResponse {
    const ws = this.currentWorkspace
    const reverted: string[] = []
    if (payload.scope === 'file' && payload.path) {
      const target = ws.changes.find((c) => c.item.path === payload.path)
      if (!target) {
        return { reverted_files: [], remaining_changes: this.listWorkspaceChanges() }
      }
      if (!target.item.safe_to_revert) {
        throw new Error(`安全回滚保护：${payload.path} 包含用户原有未提交修改，已阻止自动回滚`)
      }
      ws.changes = ws.changes.filter((c) => c.item.path !== payload.path)
      reverted.push(payload.path)
    } else {
      const remaining = []
      for (const c of ws.changes) {
        if (c.item.agent_modified && c.item.safe_to_revert) {
          reverted.push(c.item.path)
        } else {
          remaining.push(c)
        }
      }
      ws.changes = remaining
    }
    return {
      reverted_files: reverted,
      remaining_changes: this.listWorkspaceChanges(),
    }
  }

  private findSkillList(scope: SkillScope): DemoSkillRecord[] {
    return scope === 'workspace' ? this.currentWorkspace.skills : this.globalSkills
  }

  private toSkillItem(rec: DemoSkillRecord, overridden: boolean): SkillItem {
    const parsed = parseSkillBody(rec.raw_content)
    const dirPrefix =
      rec.scope === 'workspace'
        ? `${this.currentWorkspace.preset.path}/.agents/skills/${rec.slug}`
        : `./skills/global/${rec.slug}`
    return {
      slug: rec.slug,
      name: parsed.name || rec.name,
      description: parsed.description || rec.description,
      scope: rec.scope,
      file_path: `${dirPrefix}/SKILL.md`,
      relative_path: `${rec.slug}/SKILL.md`,
      overridden_by_workspace: overridden,
      preview: parsed.body.slice(0, 120),
      extra_files_count: Object.keys(rec.extra_files).length,
      updated_at: rec.updated_at,
    }
  }

  private toSkillDetail(rec: DemoSkillRecord, overridden: boolean): SkillDetail {
    const item = this.toSkillItem(rec, overridden)
    const parsed = parseSkillBody(rec.raw_content)
    return {
      ...item,
      raw_content: rec.raw_content,
      body: parsed.body,
      frontmatter: parsed.frontmatter,
      extra_files: Object.keys(rec.extra_files).sort(),
    }
  }

  listSkills(): SkillItem[] {
    const wsSlugs = new Set(this.currentWorkspace.skills.map((s) => s.slug))
    const wsItems = this.currentWorkspace.skills.map((s) => this.toSkillItem(s, false))
    const globalItems = this.globalSkills.map((s) => this.toSkillItem(s, wsSlugs.has(s.slug)))
    return [...wsItems, ...globalItems]
  }

  getSkill(scope: SkillScope, slug: string): SkillDetail {
    const list = this.findSkillList(scope)
    const found = list.find((s) => s.slug === slug)
    if (!found) throw new Error(`未找到 Skill：${scope}/${slug}`)
    const wsSlugs = new Set(this.currentWorkspace.skills.map((s) => s.slug))
    return this.toSkillDetail(found, scope === 'global' && wsSlugs.has(slug))
  }

  createSkill(
    scope: SkillScope,
    payload: { slug: string; name: string; description: string; body: string },
  ): SkillDetail {
    const list = this.findSkillList(scope)
    if (list.some((s) => s.slug === payload.slug)) {
      throw new Error(`Skill "${payload.slug}" 已存在`)
    }
    const raw = `---\nname: ${payload.name}\ndescription: ${payload.description}\n---\n\n${payload.body}`
    const rec: DemoSkillRecord = {
      slug: payload.slug,
      name: payload.name,
      description: payload.description,
      scope,
      raw_content: raw,
      extra_files: {},
      updated_at: new Date().toISOString(),
    }
    list.unshift(rec)
    return this.getSkill(scope, payload.slug)
  }

  updateSkill(scope: SkillScope, slug: string, rawContent: string): SkillDetail {
    const list = this.findSkillList(scope)
    const found = list.find((s) => s.slug === slug)
    if (!found) throw new Error(`未找到 Skill：${scope}/${slug}`)
    found.raw_content = rawContent
    found.updated_at = new Date().toISOString()
    return this.getSkill(scope, slug)
  }

  deleteSkill(scope: SkillScope, slug: string): void {
    if (scope === 'workspace') {
      this.currentWorkspace.skills = this.currentWorkspace.skills.filter((s) => s.slug !== slug)
    } else {
      this.globalSkills = this.globalSkills.filter((s) => s.slug !== slug)
    }
  }

  readSkillFile(scope: SkillScope, slug: string, path: string): SkillFileContent {
    const list = this.findSkillList(scope)
    const found = list.find((s) => s.slug === slug)
    if (!found) throw new Error(`未找到 Skill：${scope}/${slug}`)
    const extra = found.extra_files[path]
    if (!extra) throw new Error(`未找到 Skill 附属文件：${path}`)
    return {
      relative_path: path,
      content: extra.content,
      language: extra.language,
      size: new TextEncoder().encode(extra.content).length,
    }
  }

  saveSkillFile(
    scope: SkillScope,
    slug: string,
    relativePath: string,
    content: string,
  ): SkillFileContent {
    const list = this.findSkillList(scope)
    const found = list.find((s) => s.slug === slug)
    if (!found) throw new Error(`未找到 Skill：${scope}/${slug}`)
    const language = detectLanguage(relativePath)
    found.extra_files[relativePath] = { content, language }
    found.updated_at = new Date().toISOString()
    return {
      relative_path: relativePath,
      content,
      language,
      size: new TextEncoder().encode(content).length,
    }
  }

  deleteSkillFile(scope: SkillScope, slug: string, path: string): void {
    const list = this.findSkillList(scope)
    const found = list.find((s) => s.slug === slug)
    if (found) {
      delete found.extra_files[path]
      found.updated_at = new Date().toISOString()
    }
  }

  listSubagents(): SubagentDescriptor[] {
    return this.getMergedSubagents()
  }

  createSubagent(
    scope: 'global' | 'workspace',
    payload: {
      name: string
      title: string
      role: string
      description: string
      readonly: boolean
      enabled: boolean
      instructions: string
    },
  ): SubagentDescriptor {
    const list = scope === 'workspace' ? this.currentWorkspace.subagents : this.globalSubagents
    if (list.some((a) => a.name === payload.name)) {
      throw new Error(`Subagent @${payload.name} 已存在`)
    }
    const item: SubagentDescriptor = {
      ...payload,
      scope,
      file_path:
        scope === 'workspace'
          ? `${this.currentWorkspace.preset.path}/.agents/agents/${payload.name}.md`
          : `agents/${payload.name}.md`,
      overridden_by_workspace: false,
    }
    list.push(item)
    return clone(item)
  }

  updateSubagent(
    scope: SubagentScope,
    name: string,
    payload: {
      title?: string
      role?: string
      description?: string
      readonly?: boolean
      enabled?: boolean
      instructions?: string
    },
  ): SubagentDescriptor {
    const list = scope === 'workspace' ? this.currentWorkspace.subagents : this.globalSubagents
    const found = list.find((a) => a.name === name)
    if (!found) throw new Error(`未找到 Subagent @${name}`)
    Object.assign(found, payload)
    return clone(found)
  }

  deleteSubagent(scope: 'global' | 'workspace', name: string): void {
    if (scope === 'workspace') {
      this.currentWorkspace.subagents = this.currentWorkspace.subagents.filter((a) => a.name !== name)
    } else {
      this.globalSubagents = this.globalSubagents.filter((a) => a.name !== name)
    }
  }

  listSessions(): SessionSummary[] {
    return this.sessions.map((s) => ({
      id: s.id,
      title: s.title,
      execution_mode: s.execution_mode,
      thinking_effort: s.thinking_effort,
      model: s.model,
      has_pending_approval: s.has_pending_approval,
      message_count: s.messages.length,
      created_at: s.created_at,
      updated_at: s.updated_at,
    }))
  }

  createSession(payload: {
    title?: string
    execution_mode: ExecutionMode
    thinking_effort: ThinkingEffort
    model?: string
  }): SessionDetail {
    const now = new Date().toISOString()
    const created: SessionDetail = {
      id: `demo-session-${Date.now()}`,
      title: payload.title || '新预览会话',
      execution_mode: payload.execution_mode,
      thinking_effort: payload.thinking_effort,
      model: payload.model || this.defaultModel,
      has_pending_approval: false,
      message_count: 0,
      created_at: now,
      updated_at: now,
      messages: [],
      pending_approvals: [],
    }
    this.sessions.unshift(created)
    return clone(created)
  }

  getSession(sessionId: string): SessionDetail {
    const found = this.sessions.find((s) => s.id === sessionId)
    if (!found) throw new Error(`未找到会话：${sessionId}`)
    return clone(found)
  }

  updateSession(
    sessionId: string,
    payload: {
      title?: string
      execution_mode?: ExecutionMode
      thinking_effort?: ThinkingEffort
      model?: string
    },
  ): SessionDetail {
    const found = this.sessions.find((s) => s.id === sessionId)
    if (!found) throw new Error(`未找到会话：${sessionId}`)
    if (payload.title !== undefined) found.title = payload.title
    if (payload.execution_mode !== undefined) found.execution_mode = payload.execution_mode
    if (payload.thinking_effort !== undefined) found.thinking_effort = payload.thinking_effort
    if (payload.model !== undefined) found.model = payload.model
    found.updated_at = new Date().toISOString()
    return clone(found)
  }

  deleteSession(sessionId: string): void {
    this.sessions = this.sessions.filter((s) => s.id !== sessionId)
  }

  async streamMessage(
    sessionId: string,
    payload: {
      content: string
      execution_mode: ExecutionMode
      thinking_effort: ThinkingEffort
      model: string
    },
    onEvent: (event: StreamEvent) => void,
    signal?: AbortSignal,
  ): Promise<void> {
    const session = this.sessions.find((s) => s.id === sessionId)
    if (!session) throw new Error(`未找到会话：${sessionId}`)

    const now = new Date().toISOString()
    const isFirstTurn = session.messages.length === 0
    const userMsg: ChatMessageRecord = {
      id: `demo-u-${Date.now()}`,
      role: 'user',
      content: payload.content,
      thinking: '',
      thinking_ms: 0,
      tool_calls: [],
      subagents: [],
      pending_approvals: [],
      usage: null,
      created_at: now,
    }
    const asstId = `demo-a-${Date.now() + 1}`
    const asstMsg: ChatMessageRecord = {
      id: asstId,
      role: 'assistant',
      content: '',
      thinking: '',
      thinking_ms: 680,
      resolved_model: `${payload.model} (preview mock)`,
      execution_mode: payload.execution_mode,
      thinking_effort: payload.thinking_effort,
      tool_calls: [],
      subagents: [],
      pending_approvals: [],
      usage: null,
      created_at: now,
    }

    session.messages.push(userMsg, asstMsg)
    session.message_count = session.messages.length
    session.updated_at = now

    const emit = (evt: StreamEvent) => {
      onEvent(evt)
    }

    emit({
      type: 'run_start',
      session_id: sessionId,
      message_id: asstId,
      execution_mode: payload.execution_mode,
      thinking_effort: payload.thinking_effort,
      model: payload.model,
      resolved_model: `${payload.model} (preview mock)`,
      is_resume: false,
    })

    if (isFirstTurn) {
      const autoTitle = payload.content.slice(0, 18) + (payload.content.length > 18 ? '…' : '')
      session.title = autoTitle
      emit({ type: 'session_title_updated', session_id: sessionId, title: autoTitle })
    }

    const isTodo = this.activeWorkspaceId === 'demo-todo-app'
    const targetFile = isTodo ? 'todo_store.py' : 'calculator.py'
    const targetDiff = isTodo ? TODO_DIFF : CALCULATOR_DIFF

    if (payload.thinking_effort !== 'off') {
      const thinkChunks = [
        `正在预览模式下解析指令：「${payload.content.slice(0, 36)}」\n`,
        `当前工作区为 ${this.currentWorkspace.preset.name}，先读取 ${targetFile} 并评估修改方案。`,
      ]
      for (const chunk of thinkChunks) {
        await sleep(160, signal)
        asstMsg.thinking += chunk
        emit({ type: 'thinking_delta', delta: chunk })
      }
    }

    const readId = `tc-read-${Date.now()}`
    await sleep(180, signal)
    asstMsg.tool_calls.push({
      tool_call_id: readId,
      tool_name: 'read_file',
      args: { path: targetFile },
      status: 'running',
      output: '',
      duration_ms: 0,
    })
    emit({ type: 'tool_call_start', tool_call_id: readId, tool_name: 'read_file', args: { path: targetFile } })

    await sleep(220, signal)
    const filePreview = `Read ${targetFile} (${this.currentWorkspace.files[targetFile]?.content.split('\n').length ?? 40} lines)`
    const readRec = asstMsg.tool_calls.find((t) => t.tool_call_id === readId)
    if (readRec) {
      readRec.status = 'completed'
      readRec.output = filePreview
      readRec.duration_ms = 24
    }
    emit({ type: 'tool_result', tool_call_id: readId, tool_name: 'read_file', output: filePreview, duration_ms: 24 })

    // 编辑需审批模式下触发交互式 Unified Diff 审批卡
    if (payload.execution_mode === 'approve_edits') {
      const editId = `tc-edit-${Date.now()}`
      const approval: PendingApprovalItem = {
        tool_call_id: editId,
        tool_name: 'edit_file',
        args: { path: targetFile },
        reason: '当前处于「编辑需审批」模式，写文件前需人工确认 Diff',
        category: 'file_edit',
        diff_preview: targetDiff,
        target_path: targetFile,
        command: null,
        agent_path: ['self'],
      }
      asstMsg.tool_calls.push({
        tool_call_id: editId,
        tool_name: 'edit_file',
        args: { path: targetFile },
        status: 'awaiting_approval',
        output: '',
        duration_ms: 0,
      })
      emit({ type: 'tool_call_start', tool_call_id: editId, tool_name: 'edit_file', args: { path: targetFile } })

      await sleep(180, signal)
      const waitText = `已生成 \`${targetFile}\` 的模拟修改补丁。请审查下方审批卡片中的 Unified Diff，点击 **「批准执行」** 或 **「拒绝」** 继续模拟流程。`
      asstMsg.content = waitText
      emit({ type: 'text_delta', delta: waitText })

      asstMsg.pending_approvals = [approval]
      session.pending_approvals = [approval]
      session.has_pending_approval = true
      emit({ type: 'approval_required', approvals: [approval] })
      emit({ type: 'run_end', status: 'awaiting_approval', session_id: sessionId, message_id: asstId })
      return
    }

    // 全自动模式下直接完成流式输出
    const replyChunks = [
      `已在 **全自动（预览模拟）** 模式下完成 \`${targetFile}\` 的检查与分析。\n\n`,
      `> 当前站点为 GitHub Pages 纯前端交互演示，未连接真实 DeepSeek API 与本地 Python 沙箱。`,
      `按 README「Quick Start」在本地启动 FastAPI 后端后，即可运行真实的文件修改、AST 审计脚本与 \`pytest\` 验证闭环。`,
    ]
    for (const chunk of replyChunks) {
      await sleep(180, signal)
      asstMsg.content += chunk
      emit({ type: 'text_delta', delta: chunk })
    }

    const usage = { requests: 1, input_tokens: 920, output_tokens: 260, total_tokens: 1180 }
    asstMsg.usage = usage
    emit({ type: 'usage_update', usage })
    emit({ type: 'run_end', status: 'completed', session_id: sessionId, message_id: asstId })
  }

  async streamApproval(
    sessionId: string,
    decisions: Array<{ tool_call_id: string; approved: boolean; message?: string }>,
    onEvent: (event: StreamEvent) => void,
    signal?: AbortSignal,
  ): Promise<void> {
    const session = this.sessions.find((s) => s.id === sessionId)
    if (!session) throw new Error(`未找到会话：${sessionId}`)
    const lastMsg = session.messages[session.messages.length - 1]
    if (!lastMsg || lastMsg.role !== 'assistant') return

    session.pending_approvals = []
    session.has_pending_approval = false
    lastMsg.pending_approvals = []

    const anyApproved = decisions.some((d) => d.approved)
    const denyFeedback = decisions.find((d) => !d.approved)?.message

    for (const dec of decisions) {
      const tc = lastMsg.tool_calls.find((t) => t.tool_call_id === dec.tool_call_id)
      if (tc) {
        tc.status = dec.approved ? 'approved' : 'denied'
        tc.decision_message = dec.message ?? null
        tc.output = dec.approved
          ? 'Approved and applied in preview workspace'
          : `Denied by user${dec.message ? `: ${dec.message}` : ''}`
        tc.duration_ms = 28
      }
      await sleep(160, signal)
      onEvent({
        type: 'tool_result',
        tool_call_id: dec.tool_call_id,
        tool_name: tc?.tool_name ?? 'edit_file',
        output: tc?.output ?? 'done',
        duration_ms: 28,
      })
    }

    for (const sub of lastMsg.subagents) {
      if (sub.status === 'running') {
        sub.status = 'completed'
        sub.summary = anyApproved ? '审批通过，补丁已应用并通过模拟测试。' : '用户已拒绝本次修改建议。'
        onEvent({
          type: 'subagent_end',
          tool_call_id: sub.tool_call_id,
          agent_name: sub.agent_name,
          summary: sub.summary,
          duration_ms: 520,
        })
      }
    }

    const tailText = anyApproved
      ? '\n\n✅ **审批已通过（前端演示模拟）**：补丁已应用至虚拟工作区，左侧工作区切换已解锁，你可以在「变更」面板审查 Diff 或执行安全回滚。'
      : `\n\n⛔ **审批已拒绝（前端演示模拟）**：已取消文件写入并解锁工作区。${denyFeedback ? `已收到你的修改建议：「${denyFeedback}」。` : ''}`

    await sleep(180, signal)
    lastMsg.content += tailText
    onEvent({ type: 'text_delta', delta: tailText })

    const usage = { requests: 2, input_tokens: 1640, output_tokens: 410, total_tokens: 2050 }
    lastMsg.usage = usage
    onEvent({ type: 'usage_update', usage })
    onEvent({ type: 'run_end', status: 'completed', session_id: sessionId, message_id: lastMsg.id })
  }
}

const demoBackend = new DemoMockBackend()

export const demoApiClient = {
  getSettings: async () => demoBackend.getSettings(),
  updateSettings: async (payload: {
    deepseek_api_key?: string
    deepseek_base_url?: string
    default_model?: string
  }) => demoBackend.updateSettings(payload),

  getWorkspaceTree: async () => demoBackend.getWorkspaceTree(),
  getWorkspaceFile: async (path: string) => demoBackend.getWorkspaceFile(path),
  switchWorkspace: async (payload: { preset_id?: string; custom_path?: string }) =>
    demoBackend.switchWorkspace(payload),
  resetWorkspace: async () => demoBackend.resetWorkspace(),
  listWorkspaceChanges: async () => demoBackend.listWorkspaceChanges(),
  getWorkspaceChangeDiff: async (path: string) => demoBackend.getWorkspaceChangeDiff(path),
  revertWorkspaceChanges: async (payload: { path?: string; scope: 'file' | 'agent_only' }) =>
    demoBackend.revertWorkspaceChanges(payload),

  listSkills: async () => demoBackend.listSkills(),
  getSkill: async (scope: SkillScope, slug: string) => demoBackend.getSkill(scope, slug),
  createSkill: async (
    scope: SkillScope,
    payload: { slug: string; name: string; description: string; body: string },
  ) => demoBackend.createSkill(scope, payload),
  updateSkill: async (scope: SkillScope, slug: string, raw_content: string) =>
    demoBackend.updateSkill(scope, slug, raw_content),
  deleteSkill: async (scope: SkillScope, slug: string) => demoBackend.deleteSkill(scope, slug),
  readSkillFile: async (scope: SkillScope, slug: string, path: string) =>
    demoBackend.readSkillFile(scope, slug, path),
  saveSkillFile: async (scope: SkillScope, slug: string, relative_path: string, content: string) =>
    demoBackend.saveSkillFile(scope, slug, relative_path, content),
  deleteSkillFile: async (scope: SkillScope, slug: string, path: string) =>
    demoBackend.deleteSkillFile(scope, slug, path),

  listSubagents: async () => demoBackend.listSubagents(),
  createSubagent: async (
    scope: 'global' | 'workspace',
    payload: {
      name: string
      title: string
      role: string
      description: string
      readonly: boolean
      enabled: boolean
      instructions: string
    },
  ) => demoBackend.createSubagent(scope, payload),
  updateSubagent: async (
    scope: SubagentScope,
    name: string,
    payload: {
      title?: string
      role?: string
      description?: string
      readonly?: boolean
      enabled?: boolean
      instructions?: string
    },
  ) => demoBackend.updateSubagent(scope, name, payload),
  deleteSubagent: async (scope: 'global' | 'workspace', name: string) =>
    demoBackend.deleteSubagent(scope, name),

  listSessions: async () => demoBackend.listSessions(),
  createSession: async (payload: {
    title?: string
    execution_mode: ExecutionMode
    thinking_effort: ThinkingEffort
    model?: string
  }) => demoBackend.createSession(payload),
  getSession: async (sessionId: string) => demoBackend.getSession(sessionId),
  updateSession: async (
    sessionId: string,
    payload: {
      title?: string
      execution_mode?: ExecutionMode
      thinking_effort?: ThinkingEffort
      model?: string
    },
  ) => demoBackend.updateSession(sessionId, payload),
  deleteSession: async (sessionId: string) => demoBackend.deleteSession(sessionId),

  streamMessage: (
    sessionId: string,
    payload: {
      content: string
      execution_mode: ExecutionMode
      thinking_effort: ThinkingEffort
      model: string
    },
    onEvent: (event: StreamEvent) => void,
    signal?: AbortSignal,
  ) => demoBackend.streamMessage(sessionId, payload, onEvent, signal),

  streamApproval: (
    sessionId: string,
    decisions: Array<{ tool_call_id: string; approved: boolean; message?: string }>,
    onEvent: (event: StreamEvent) => void,
    signal?: AbortSignal,
  ) => demoBackend.streamApproval(sessionId, decisions, onEvent, signal),
}
