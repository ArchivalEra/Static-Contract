#!/usr/bin/env python3
"""Site build selftest gate: run `scripts/build-site.py --selftest` at commit phase."""
from __future__ import annotations

import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "zreflect"))
from gate import meta, module_meta, repo  # noqa: E402

GATE = meta(
    "站点构建自证",
    "build-site.py 自证 14 条（catalogue 校验 + 0 字节闸门 + 确定性）",
    runs_at="commit",
)

MODULE = module_meta(
    "站点构建自证闸门",
    "把 scripts/build-site.py --selftest 挂进 commit 相位",
    selftest=False,
)


def main():
    """Execute `scripts/build-site.py --selftest` and fail on non-zero exit."""
    root = repo("")
    cmd = [sys.executable, os.path.join("scripts", "build-site.py"), "--selftest"]
    p = subprocess.run(cmd, cwd=root, capture_output=True, text=True, encoding="utf-8")
    sys.stdout.write(p.stdout)
    sys.stderr.write(p.stderr)
    if p.returncode != 0:
        print(f"FATAL: build-site.py --selftest failed (rc={p.returncode})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    from gate import activate_or_fatal

    _rc = activate_or_fatal()
    sys.exit(_rc or main())
