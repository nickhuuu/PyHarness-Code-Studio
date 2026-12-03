"""代码审查 Skill 附属可执行脚本：基于 Python AST 的零依赖静态质量审计工具。

用法：
    python static_audit.py [目标目录，默认当前目录]
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

IGNORED_DIRS = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", "node_modules"}


def audit_python_file(file_path: Path, root: Path) -> list[dict[str, object]]:
    """对单个 Python 源文件执行 AST 静态检查。"""
    findings: list[dict[str, object]] = []
    rel = str(file_path.relative_to(root)).replace("\\", "/")
    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=rel)
    except (OSError, SyntaxError) as exc:
        findings.append(
            {"file": rel, "line": 1, "severity": "blocker", "message": f"无法解析源码：{exc}"}
        )
        return findings

    for node in ast.walk(tree):
        # 1. 裸 except 检查
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(
                {
                    "file": rel,
                    "line": node.lineno,
                    "severity": "warning",
                    "message": "检测到裸 `except:`，建议捕获明确异常类型避免吞掉系统异常",
                }
            )
        # 2. 危险 eval/exec 调用检查
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in {"eval", "exec"}:
                findings.append(
                    {
                        "file": rel,
                        "line": node.lineno,
                        "severity": "blocker",
                        "message": f"检测到高危动态执行调用 `{node.func.id}()`",
                    }
                )
        # 3. 函数定义检查（可变默认参数、缺少文档字符串、缺少返回类型注解）
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in node.args.defaults + [d for d in node.args.kw_defaults if d is not None]:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    findings.append(
                        {
                            "file": rel,
                            "line": node.lineno,
                            "severity": "blocker",
                            "message": f"函数 `{node.name}` 存在可变默认参数，易引发跨调用状态污染",
                        }
                    )
            if not node.name.startswith("_") and not file_path.name.startswith("test_"):
                if ast.get_docstring(node) is None:
                    findings.append(
                        {
                            "file": rel,
                            "line": node.lineno,
                            "severity": "info",
                            "message": f"公开函数 `{node.name}` 缺少文档字符串（Docstring）",
                        }
                    )
                if node.returns is None:
                    findings.append(
                        {
                            "file": rel,
                            "line": node.lineno,
                            "severity": "info",
                            "message": f"公开函数 `{node.name}` 缺少返回类型注解",
                        }
                    )
    return findings


def main() -> int:
    target = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    all_findings: list[dict[str, object]] = []
    scanned_files = 0

    for py_file in sorted(target.rglob("*.py")):
        if any(part in IGNORED_DIRS or part.startswith(".") for part in py_file.relative_to(target).parts):
            continue
        scanned_files += 1
        all_findings.extend(audit_python_file(py_file, target))

    report = {
        "target": str(target),
        "scanned_files": scanned_files,
        "total_findings": len(all_findings),
        "findings": all_findings,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
