---
name: tdd-workflow
description: 测试驱动开发（红-绿-重构）完整技能包：提供标准化三步循环指南、自动化 pytest 门禁脚本与边界用例设计模板。
---

# TDD 测试驱动开发技能包（含测试门禁脚本）

在工作区新增功能或修复缺陷时，严格执行 **Red → Green → Refactor** 闭环：

## 步骤 1：红灯（Red）
1. 阅读 `references/pytest_patterns.md`，参考参数化与异常断言模板。
2. 先在 `test_*.py` 中编写能精准复现缺陷或验证新需求的失败用例。
3. 运行本 Skill 的门禁脚本确认测试确实因预期原因失败：
   ```bash
   python <本Skill目录>/scripts/run_tdd_gate.py .
   ```

## 步骤 2：绿灯（Green）
编写最少且清晰的实现代码，再次执行门禁脚本确认全部测试通过（退出码 `0`）。

## 步骤 3：重构（Refactor）
整理函数命名、补充中文文档字符串与类型注解，最后复跑门禁脚本确保零回归。
