#!/bin/sh
# selftest.sh —— .kimi-code/hooks/einfacht-next.sh 的自证（CI 跑，进 gates）。
#
# 四个用例，判据写死在期望值里（「expected 字符串 == 实际输出」或 rc），
# 不读夹具动态生成的东西来断言自己：
#   ① 接线仓注入：payload cwd 在 Static-Contract 里 ⇒ stdout 含两段标题
#      （zh 载体 REFLECT_LANG=zh 的实测渲染文本；若上游修 #31 改了措辞，
#      这里会红 —— 那正是想要的重算时机）；
#   ② 未接线仓静默：cwd 无 zreflect/ ⇒ 无输出 rc 0（不注入，也不报错）；
#   ③ 垃圾 stdin 静默：非 JSON ⇒ 无输出 rc 0（fail-open，不挡用户消息）；
#   ④ 空 stdin 静默：钩子意外被无 payload 调用 ⇒ 同上。
# 两段期望文本刻意逐字写死：它们是本仓唯一对「注入形状」的正面断言。

set -u
HERE=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
SHELL_SCRIPT="$HERE/einfacht-next.sh"
SC=$([ -d /mnt/hdd/zcode-projects/Static-Contract ] && echo /mnt/hdd/zcode-projects/Static-Contract || echo "$HERE/../..")

bad=0
chk() {
  if [ "$2" = "$3" ]; then
    echo "PASS | $1"
  else
    echo "fail | $1 (expected=$2 actual=$3)"
    bad=$((bad + 1))
  fi
}

# ① 接线仓注入（真仓：本仓自己的状态注入 —— 判据是「两段标题在场」，rc=0）
out=$(printf '{"hook_event_name":"UserPromptSubmit","cwd":"%s/mail"}' "$SC" | sh "$SHELL_SCRIPT")
rc=$?
chk "injects_into_wired_repo(rc)" "0" "$rc"
case "$out" in
  *"接着上一轮（每次会话现算，不落盘）："*"**下一步**："*) chk "injects_into_wired_repo(blocks)" "both-headers" "both-headers" ;;
  *) chk "injects_into_wired_repo(blocks)" "both-headers" "missing" ;;
esac

# ② 未接线仓静默（/tmp 没有 zreflect/）
out=$(printf '{"cwd":"/tmp"}' | sh "$SHELL_SCRIPT"); rc=$?
chk "unwired_repo_silent(rc)" "0" "$rc"
chk "unwired_repo_silent(empty)" "" "$out"

# ③ 垃圾 stdin 静默
out=$(printf 'garbage' | sh "$SHELL_SCRIPT"); rc=$?
chk "garbage_stdin_silent(rc)" "0" "$rc"
chk "garbage_stdin_silent(empty)" "" "$out"

# ④ 空 stdin 静默
out=$(printf '' | sh "$SHELL_SCRIPT"); rc=$?
chk "empty_stdin_silent(rc)" "0" "$rc"
chk "empty_stdin_silent(empty)" "" "$out"

echo "=== $((4 * 2 - bad)) PASS / $bad FAIL ==="
[ "$bad" -eq 0 ]
