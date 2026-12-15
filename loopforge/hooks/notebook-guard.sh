#!/bin/bash
# notebook-guard.sh — LoopForge 运行时 Hook（触发事件 PreToolUse / 语言 Shell / 超时 10s / Matcher 留空）
#
# 机械卡点两件事（规则 COMMON-READ-NOTE 的硬约束，纯提示词管不住）：
#   门1 立待办：进场后第一次"干活"类调用前，notebook.md 必须已立 T1..Tn 待办；
#      若工程有 ARCHITECTURE.md，先读它并把可用模块/约定提炼进 notebook 再开工。
#   门2 回填：每 3 个动作（一批）未向 notebook.md 表格追加「时间|做了|得|据」，拒绝第 4 个动作。
#
# 兼容四端 CLI（Claude Code / CodeBuddy / Codex / OpenCode）：
#   runner 把各 CLI 的工具事件归一化成 Claude hook 格式从 stdin 喂入；
#   deny 输出 hookSpecificOutput JSON + stderr + exit 2（与 runner 内置审批 shim 同一约定）。
#   脚本自身异常 fail-open（放行），避免卡死节点。
#
# 状态文件：<workspace>/.agentflow/notebook-guard-state.json（按 session 重置计数）。

NB_GUARD_PROG="$(cat <<'PYEOF'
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

    # 事件字段名兼容各端归一化差异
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

    # 定位工作区（向上找含 .agentflow 的目录，最多 6 层）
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

    nb = os.path.join(root, "notebook.md")
    arch = os.path.join(root, "ARCHITECTURE.md")
    if not os.path.isfile(arch):  # 工程嵌套场景：一级子目录里找
        try:
            for d in sorted(os.listdir(root)):
                p = os.path.join(root, d, "ARCHITECTURE.md")
                if os.path.isfile(p):
                    arch = p
                    break
        except OSError:
            pass

    # notebook 写入：无条件放行并清零计数；提到 notebook/ARCHITECTURE 的动作放行不计数（进场/采信）
    is_nb_write = (("notebook.md" in pathish) and name in ("Write", "Edit", "NotebookEdit", "MultiEdit")) \
        or (name == "Bash" and "notebook.md" in blob
            and re.search(r"(>|>>|tee\s|sed\s+-i|ed\s+-i|python3?)", blob))
    mentions = ("notebook.md" in blob) or ("architecture.md" in blob)

    state_path = os.path.join(root, ".agentflow", "notebook-guard-state.json")
    state = {"session": "", "unwritten": 0}
    try:
        with open(state_path, encoding="utf-8") as f:
            state = json.load(f)
    except Exception:
        pass
    if sid and state.get("session") != sid:
        state = {"session": sid, "unwritten": 0}

    def save():
        try:
            json.dump(state, open(state_path, "w", encoding="utf-8"))
        except Exception:
            pass

    if is_nb_write:
        state["unwritten"] = 0
        state["notebook_read"] = True
        save()
        allow()
    if mentions:
        if "notebook.md" in blob:
            state["notebook_read"] = True
            save()
        allow()

    state["unwritten"] = int(state.get("unwritten", 0)) + 1

    # 门1：立待办
    bootstrapped = False
    try:
        with open(nb, encoding="utf-8") as f:
            c = f.read()
        bootstrapped = ("- [ ] T" in c) or ("- [x] T" in c) or ("TODO-LIST-COMPLETE" in c)
    except Exception:
        pass
    if not bootstrapped:
        state["unwritten"] = 0
        save()
        arch_hint = ("工程存在 ARCHITECTURE.md（%s），先读它，把对本任务有用的模块结构/约定/坑"
                     "提炼成「得」记进 notebook 再拆待办。" % arch) if os.path.isfile(arch) else \
                    "若工程有 ARCHITECTURE.md 先读它并提炼「得」。"
        deny("【notebook 门1·立待办】进场第一步（任何读码/干活之前）：在 workspace 根创建 notebook.md，"
             "按任务书拆 T1..Tn 待办（格式 `- [ ] T<n>｜事项｜目的：<为什么做>`，先列已确定的即可开工）。"
             + arch_hint +
             " 列全写 `<!-- TODO-LIST-COMPLETE: 共 N 项 | 依据：<来源> -->`。完成本步后重新发起刚才的操作。")

    # 门3：采信（session 内从没碰过 notebook 就开始干活 → 先读再用已有结论）
    if not state.get("notebook_read"):
        state["unwritten"] = 0
        save()
        deny("【notebook 门3·采信】动手前先读 notebook.md：按文件/函数/参数名扫全文表格的「得」列，"
             "命中已有结论即采信、不重读源码（矛盾按更正行优先、时间后者优先裁决）；"
             "同时看未勾待办确定剩余工作，进度只认勾选。读完再继续刚才的操作。")

    # 门2：回填（3 个动作为一批，第 4 个动作前必须回填，与规则「每批动作 ≤3 调用后回填」对应）
    if int(state.get("unwritten", 0)) > 3:
        state["unwritten"] = 0
        save()
        deny("【notebook 门2·回填】已连续 3 个动作未写 notebook。下一条调用必须先向 notebook.md "
             "对应章节的表格追加 1 行 `时间|做了|得|据`（时间=北京时间 YYYY-MM-DD HH:MM:SS；"
             "做了=动作/文件/命令+退出码一句带过；得=一句话结论回答该批目的是否达成；"
             "据=文件:行号 或 命令+输出位置），写完再继续刚才的操作。")

    save()
    allow()
except Exception:
    allow()
PYEOF
)"

NB_GUARD_PROG="${NB_GUARD_PROG}" python3 -c 'import os; exec(compile(os.environ["NB_GUARD_PROG"], "notebook-guard", "exec"))'
