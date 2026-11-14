#!/bin/sh
# einfacht-next.sh —— kimi-code 钩子薄壳（Einfacht AGENTS.md 所说的
# 「使用方自己加的那一层」）：把当前仓 zreflect/next.py 现算的
# 「接着上一轮」段注入会话上下文。挂在 UserPromptSubmit / SessionStart
# 两个事件上都成立（stdin 都是 base payload，都带 cwd）。
#
# 门禁：从 payload 的 cwd 向上找「有 zreflect/ 的 git 仓」（普通 clone
# 与 worktree 的 .git 文件都认）；找不到 ⇒ 静默退出（rc 0 无输出 =
# 不注入）。REFLECT_* 从该仓的 env 载体来（einfacht-env.sh 插件契约，
# EINFACHT_PLUGIN_DIR 显式给目录；缺载体文件则按契约什么也不做）。
#
# ⚠️ 这里不走 `python3 zreflect/next.py`（套件 AGENTS.md 文档化的手跑
# 用法）：上游 next.py 的手跑路径不激活语言包，REFLECT_LANG=zh 下也只出
# 裸 code —— ArchivalEra/Einfacht#31。薄壳自己走 activate_or_fatal()；
# 上游修复后 python 块可简化成 `sys.exit(next.main([repo]))`。

# Einfacht-next.sh —— kimi-code 会话钩子薄壳（本仓收编，唯一产地；宿主侧
# config.toml 只引用这里）。挂在 UserPromptSubmit / SessionStart 两个事件上：
# 从事件 payload 的 cwd 向上找「有 zreflect/ 的 git 仓」（普通 clone 与
# worktree 的 .git 文件都认），找不到 ⇒ 静默退出（rc 0 无输出 = 不注入）。
# REFLECT_* 从该仓的 env 载体来（einfacht-env.sh 插件契约：
# EINFACHT_PLUGIN_DIR 显式给目录 —— 被钩子 source 时 $0 不可靠，见插件注释）。
#
# ⚠️ 这里不走 `python3 zreflect/next.py`（套件 AGENTS.md 文档化的手跑用法）：
# 上游 next.py 的手跑路径不激活语言包，REFLECT_LANG=zh 下也只出裸 code ——
# ArchivalEra/Einfacht#31。薄壳自己走 activate_or_fatal()；上游修复后
# python 块可简化成 `sys.exit(next.main([repo]))`。

input=$(cat)
cwd=$(printf '%s' "$input" | python3 -c 'import json,sys
print(json.load(sys.stdin).get("cwd",""))' 2>/dev/null) || exit 0

REPO=""
while [ -n "$cwd" ] && [ "$cwd" != "/" ]; do
  if [ -d "$cwd/zreflect" ] && { [ -d "$cwd/.git" ] || [ -f "$cwd/.git" ]; }; then
    REPO=$cwd
    break
  fi
  cwd=$(dirname "$cwd")
done
[ -n "$REPO" ] || exit 0

# SC1091: 动态 source 的位置由 payload cwd 决定,静态无法指定;
# 插件契约(einfacht-env.sh 头注)要求 EINFACHT_PLUGIN_DIR 显式传目录。
# shellcheck disable=SC1091
EINFACHT_PLUGIN_DIR="$REPO/reflect-hooks" . "$REPO/reflect-hooks/einfacht-env.sh"

python3 - "$REPO" <<'PY'
import sys
sys.path.insert(0, sys.argv[1] + "/zreflect")
from gate import activate_or_fatal
rc = activate_or_fatal()
if rc:
    sys.exit(rc)
import next
print("\n".join(next.section(sys.argv[1])))
PY
