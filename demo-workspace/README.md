# Demo Workspace — 计算与统计工具库

这是一个专供 **ORION Coding Agent** 演示与交互测试的小型 Python 项目。

## 文件说明

- `calculator.py`：提供基础四则运算、统计均值与百分比计算（刻意预留了 1 个边界 Bug，方便演示 Agent 定位、审批修复与自动跑测试）。
- `test_calculator.py`：对应的 `pytest` 单元测试文件。
- `.agents/skills/demo-project-conventions/SKILL.md`：工作区级 Skill 示例。

## 快速运行测试

```bash
python -m pytest -v
```
