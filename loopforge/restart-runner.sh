#!/bin/bash
# 在系统 Terminal（WorkBuddy 之外）执行：
#   bash ~/Documents/work/codes/technical-notes/loopforge/restart-runner.sh
# 用途：bootout 后重新用 launchd 拉起 Runner；WorkBuddy 沙箱内 bootstrap 必报 5: I/O error。
set -u
UID_NUM=$(id -u)
PLIST="$HOME/Library/LaunchAgents/com.agentflow.runner.plist"

echo "=== 0. 防重复进程 ==="
if pgrep -fl "agentflow-runner -server" | grep -v grep; then
  echo "!! 已有 Runner 进程在跑，先停掉再执行本脚本："
  echo "   launchctl bootout gui/$UID_NUM/com.agentflow.runner"
  exit 1
fi

echo "=== 1. bootstrap ==="
launchctl bootstrap "gui/$UID_NUM" "$PLIST" || {
  echo "!! bootstrap 失败。若在 WorkBuddy 内执行，请换系统 Terminal。"
  exit 1
}
sleep 2

echo "=== 2. launchd 状态 ==="
launchctl print "gui/$UID_NUM/com.agentflow.runner" 2>&1 | grep -E "state =|pid =|program =" | head -5
echo "=== 3. 进程 ==="
pgrep -fl "agentflow-runner -server" || echo "!! 无进程，检查 runner.log"
echo "=== 4. 日志尾 ==="
tail -10 "$HOME/.agentflow-runner/runner.log"
