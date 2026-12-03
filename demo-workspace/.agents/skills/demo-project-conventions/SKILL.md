---
name: demo-project-conventions
description: 演示工作区项目的专属编码规范与测试约定，在修改 demo-workspace 代码时优先遵循。
---

# Demo Workspace 项目约定

1. **语言与注解**：Python 代码需保留完整的类型注解（PEP 484）和简洁的中文函数文档字符串。
2. **数值精度**：`calculator.py` 中的浮点比较测试应使用 `pytest.approx`，除法遇到 0 时必须抛出 `ZeroDivisionError` 并附带清晰中文错误提示。
3. **修改后验证**：每次编辑完源代码后，执行 `python -m pytest -v`（或 `pytest -v`）确认所有单元测试通过。
