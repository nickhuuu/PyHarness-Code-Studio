---
name: demo-project-conventions
description: demo-workspace 计算库的专属编码规范技能包：包含类型注解/中文注释校验脚本与项目约定说明。
---

# Demo Workspace（计算库）专属规范技能包

在修改 `demo-workspace` 内的任何 Python 代码时，必须遵循以下规范：

1. **类型注解与中文注释**：所有公开函数必须提供完整 PEP 484 参数与返回类型注解，并附带简洁的中文文档字符串。
2. **异常规范**：
   - 除法遇到 `0` 抛出 `ZeroDivisionError("除数不能为 0")`；
   - `average([])` 遇到空序列应抛出 `ValueError("数值序列不能为空")`。
3. **强制运行项目规范脚本与测试**：
   修改完成后执行：
   ```bash
   python .agents/skills/demo-project-conventions/scripts/verify_conventions.py
   python -m pytest -v
   ```
