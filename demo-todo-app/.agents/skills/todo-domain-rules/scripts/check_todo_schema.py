"""demo-todo-app 工作区 Skill 附属脚本：检查 todo_store.py 领域接口完整性。"""

from __future__ import annotations

import ast
from pathlib import Path


def main() -> int:
    target = Path("todo_store.py")
    if not target.is_file():
        print("未找到 todo_store.py")
        return 1
    tree = ast.parse(target.read_text(encoding="utf-8"))
    class_names = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    required = {"TodoItem", "TodoStore"}
    missing = required - class_names
    if missing:
        print(f"缺少必需领域类型：{sorted(missing)}")
        return 1
    print("Todo 领域模型结构检查通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
