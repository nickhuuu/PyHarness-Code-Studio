---
name: todo-domain-rules
description: demo-todo-app 工作区专属领域规范技能包：约束 TodoItem 优先级定义、状态转换规则与结构检查脚本。
---

# Todo 应用领域规范（Workspace 专属 Skill）

仅在 `demo-todo-app` 工作区生效的领域规则：

1. **优先级定义**：`1 = 高优先级`、`2 = 中优先级`、`3 = 低优先级`，任何列表输出默认按 `(priority, id)` 升序排列。
2. **不可变外部引用**：对外返回任务标签或列表时避免暴露内部可变容器引用。
3. **验证命令**：
   ```bash
   python .agents/skills/todo-domain-rules/scripts/check_todo_schema.py
   python -m pytest -v
   ```
