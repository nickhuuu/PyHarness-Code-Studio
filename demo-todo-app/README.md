# Demo Todo App — 轻量任务管理演示工作区

这是第二个预置演示工作区，用于直观验证 **切换 Workspace 时文件树、Workspace 专属 Skill 与工作区 Subagent 同步切换，同时 Global Skills 保持共享** 的多工作区隔离机制。

## 文件说明
- `todo_store.py`：内存任务存储（刻意预留了按优先级排序与重复标题校验的扩展点）。
- `test_todo_store.py`：对应的 `pytest` 单元测试。
- `.agents/skills/todo-domain-rules/`：本工作区专属业务规范 Skill（含校验脚本）。
- `.agents/agents/domain-architect.md`：本工作区专属 Subagent 示例。
