"""TDD Skill 附属可执行脚本：运行 pytest 并输出结构化门禁结果。"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def main() -> int:
    target = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    cmd = [sys.executable, "-m", "pytest", "-v"]
    proc = subprocess.run(cmd, cwd=str(target), capture_output=True, text=True)
    summary = {
        "workspace": str(target),
        "command": " ".join(cmd),
        "exit_code": proc.returncode,
        "passed": proc.returncode == 0,
        "stdout": proc.stdout[-3000:],
        "stderr": proc.stderr[-1000:],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())
