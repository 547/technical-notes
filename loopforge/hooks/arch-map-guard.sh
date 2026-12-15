#!/bin/bash
# arch-map-guard.sh — LoopForge 运行时 Hook（触发事件 PreToolUse / 语言 Shell / 超时 10s / Matcher 留空）
#
# 对应规则 COMMON-ARCH-MAP-MAINTAIN：「进入人工审核前必须更新地图」。
# 配置位置：交付类 workflow 的**最后交付节点**（deliver）——不要配到 clarify 等中间节点，
# 那些节点进场时代码还没改，会被误拦。
#
# 卡点逻辑：session 内第一次"干活"类调用时，检查 docs/ARCHITECTURE.md 是否比
# 最近一次代码提交新；缺失或过期 → deny，理由带规则的提炼判据（扫 notebook「得」、
# 筛跨 run 稳定机制、增量合并、不重扫源码）。agent 更新地图后自动放行。
#
# 兼容四端 CLI：与 notebook-guard.sh 相同约定（stdin 归一化 JSON；
# deny = hookSpecificOutput JSON + stderr + exit 2；异常 fail-open）。
# 状态文件：<workspace>/.agentflow/arch-map-guard-state.json（按 session 重置）。

ARCH_GUARD_PROG="$(cat <<'PYEOF'
import json, os, sys, re

def allow():
    sys.exit(0)

def deny(reason):
    out = {"hookSpecificOutput": {"hookEventName": "PreToolUse",
           "permissionDecision": "deny", "permissionDecisionReason": reason}}
    print(json.dumps(out, ensure_ascii=False))
    print(reason, file=sys.stderr)
    sys.exit(2)

try:
    event = json.load(sys.stdin)
    if not isinstance(event, dict):
        allow()

    name = (event.get("tool_name") or event.get("toolName")
            or event.get("hook_event_name") or "")
    if not name:
        tc = event.get("toolCall")
        if isinstance(tc, dict):
            name = tc.get("name") or ""
        else:
            t = event.get("tool")
            name = (t.get("name") or "") if isinstance(t, dict) else ""
    inp = event.get("tool_input")
    if inp is None: inp = event.get("toolInput")
    if inp is None: inp = event.get("input")
    if inp is None and isinstance(event.get("toolCall"), dict):
        inp = event["toolCall"].get("args")
    if inp is None:
        inp = {}
    sid = event.get("session_id") or event.get("sessionId") or ""

    blob = json.dumps(inp, ensure_ascii=False).lower() if not isinstance(inp, str) else inp.lower()
    pathish = ""
    if isinstance(inp, dict):
        pathish = str(inp.get("file_path") or inp.get("filePath") or inp.get("path") or "").lower()

    # 定位工作区
    root = os.getcwd()
    probe = root
    for _ in range(6):
        if os.path.isdir(os.path.join(probe, ".agentflow")):
            root = probe
            break
        nxt = os.path.dirname(probe)
        if nxt == probe:
            break
        probe = nxt

    state_path = os.path.join(root, ".agentflow", "arch-map-guard-state.json")
    state = {"session": "", "map_ok": False}
    try:
        with open(state_path, encoding="utf-8") as f:
            state = json.load(f)
    except Exception:
        pass
    if sid and state.get("session") != sid:
        state = {"session": sid, "map_ok": False}

    def save():
        try:
            json.dump(state, open(state_path, "w", encoding="utf-8"))
        except Exception:
            pass

    # 地图写入/更新 → 本 session 视为已维护，放行
    is_map_write = (("architecture.md" in pathish) and name in ("Write", "Edit", "MultiEdit")) \
        or (name == "Bash" and "architecture.md" in blob
            and re.search(r"(>|>>|tee\s|sed\s+-i|python3?)", blob))
    if is_map_write:
        state["map_ok"] = True
        save()
        allow()
    # 纯读取（地图/notebook/定向）不拦
    if "architecture.md" in blob or "notebook.md" in blob:
        allow()
    if state.get("map_ok"):
        allow()

    # 找地图：workspace 根 docs/ARCHITECTURE.md，或一级子目录（工程嵌套）
    candidates = [os.path.join(root, "docs", "ARCHITECTURE.md"),
                  os.path.join(root, "ARCHITECTURE.md")]
    try:
        for d in sorted(os.listdir(root)):
            candidates.append(os.path.join(root, d, "docs", "ARCHITECTURE.md"))
            candidates.append(os.path.join(root, d, "ARCHITECTURE.md"))
    except OSError:
        pass
    mp = next((p for p in candidates if os.path.isfile(p)), None)

    # 找工程 git 根（含 .git 的一级子目录，或 workspace 根）
    proj = None
    try:
        for d in sorted(os.listdir(root)):
            if os.path.isdir(os.path.join(root, d, ".git")):
                proj = os.path.join(root, d)
                break
    except OSError:
        pass
    if proj is None and os.path.isdir(os.path.join(root, ".git")):
        proj = root

    stale = True
    if mp and proj:
        try:
            import subprocess
            ts = subprocess.run(["git", "-C", proj, "log", "-1", "--format=%ct"],
                                capture_output=True, text=True, timeout=8)
            if ts.returncode == 0 and ts.stdout.strip():
                last_commit = int(ts.stdout.strip())
                stale = os.path.getmtime(mp) < last_commit
            else:
                allow()  # 无提交历史，无法判定 → fail-open
        except Exception:
            allow()      # 判定失败 → fail-open，不卡节点
    elif mp is None:
        stale = True
    else:
        allow()          # 有地图但找不到 git 根 → fail-open

    if stale:
        save()
        where = mp if mp else "docs/ARCHITECTURE.md（尚不存在）"
        deny("【地图门·进入人工审核前必须更新】当前地图（%s）落后于最近代码提交。"
             "按规则：扫 notebook.md 全文表格的「得」，筛出跨 run 稳定机制"
             "（判据：去掉本次需求后仍成立、能指导下一次开发；一次性需求逻辑不写入），"
             "增量合并回 docs/ARCHITECTURE.md——不存在则建首版（≤300 行），已存在则增量合并，"
             "禁重扫源码。更新地图属文档改动，不算编码。完成后再继续刚才的操作。" % where)

    state["map_ok"] = True
    save()
    allow()
except Exception:
    allow()
PYEOF
)"

ARCH_GUARD_PROG="${ARCH_GUARD_PROG}" python3 -c 'import os; exec(compile(os.environ["ARCH_GUARD_PROG"], "arch-map-guard", "exec"))'
