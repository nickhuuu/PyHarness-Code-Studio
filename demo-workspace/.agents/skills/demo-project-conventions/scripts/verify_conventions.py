"""demo-workspace 专属规范检查脚本：验证 calculator.py 的类型注解与中文文档字符串。"""

from __future__ import annotations

import ast
import sys
from pathlib import Path


def main() -> int:
    calc_file = Path("calculator.py")
    if not calc_file.is_file():
        print("未找到 calculator.py，请在 demo-workspace 目录执行。")
        return 1

    tree = ast.parse(calc_file.read_text(encoding="utf-8"))
    issues: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            if ast.get_docstring(node) is None:
                issues.append(f"函数 {node.name}（行 {node.lineno}）缺少文档字符串")
            if node.returns is None:
                issues.append(f"函数 {node.name}（行 {node.lineno}）缺少返回类型注解")
            for arg in node.args.args:
                if arg.annotation is None:
                    issues.append(f"函数 {node.name} 参数 {arg.arg} 缺少类型注解")

    if issues:
        print("规范检查未通过：")
        for item in issues:
            print(f" - {item}")
        return 1

    print("规范检查通过：calculator.py 全部公开函数均符合类型注解与文档规范。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
