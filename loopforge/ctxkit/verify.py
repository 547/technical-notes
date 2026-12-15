#!/usr/bin/env python3
"""ctxkit 端到端验证脚本（无需真跑 agent）。"""
import json
import os
import subprocess
import sys
import tempfile

CT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ctxkit.py")
PY = sys.executable
PASS = []
FAIL = []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("PASS", name)
    else:
        FAIL.append(name)
        print("FAIL", name, detail)


def run(args, input=None, env=None, cwd=None):
    e = os.environ.copy()
    if env:
        e.update(env)
    return subprocess.run([PY, CT] + args, input=input, capture_output=True, text=True, env=e, cwd=cwd)


def main():
    tmp = tempfile.mkdtemp(prefix="ctxkit-verify-")
    cfg_path = os.path.join(tmp, "config.json")
    store = os.path.join(tmp, "obs")
    ledger = os.path.join(tmp, "ledger.json")
    flagdir = os.path.join(tmp, "flags")
    cfg = {
        "enabled": True,
        "scope": ".agentflow-runner/runs",
        "features": {"handle": True, "dedup": True, "note": True, "budget": True},
        "limits": {"observationMaxChars": 500, "peekMaxChars": 200, "previewLines": 2,
                   "previewChars": 200, "budgetBytes": 1000},
        "store": store, "ledger": ledger, "flagDir": flagdir, "notebook": "notebook.md",
    }
    with open(cfg_path, "w") as f:
        json.dump(cfg, f)

    # 1) syntax
    r = subprocess.run([PY, "-m", "py_compile", CT], capture_output=True, text=True)
    check("py_compile", r.returncode == 0, r.stderr)

    # 2) status 读配置
    r = run(["--config", cfg_path, "status"])
    check("status loads config", "20000" not in r.stdout and "500" in r.stdout or "0.5KB" in r.stdout,
          r.stdout)

    # 3) wrap 小输出原样透传
    r = run(["--config", cfg_path, "wrap", "--", "printf", "hello"])
    check("wrap small passthrough", r.stdout.strip() == "hello", repr(r.stdout))

    # 4) wrap 大输出 → 句柄
    big = "line-%03d-abcdefghijklmnop\n" % 0
    data = "".join("line-%03d-abcdefghijklmnop\n" % i for i in range(60))
    script = os.path.join(tmp, "emit.py")
    with open(script, "w") as f:
        f.write("import sys;sys.stdout.write(%r)" % data)
    r = run(["--config", cfg_path, "wrap", "--", PY, script])
    check("wrap large -> handle", "[CTXKIT]" in r.stdout and "obs-" in r.stdout, r.stdout[:200])
    handle = None
    for tok in r.stdout.split():
        if tok.startswith("obs-") and tok.endswith("。"):
            handle = tok[:-1]
        elif tok.startswith("obs-"):
            handle = tok.rstrip("。")
    check("handle extracted", bool(handle), repr(r.stdout[:300]))

    # 5) wrap 重复 → unchanged（同一内容再跑一次）
    r2 = run(["--config", cfg_path, "wrap", "--", PY, script])
    check("wrap dedup -> unchanged", "[CTXKIT/unchanged]" in r2.stdout, r2.stdout[:200])

    # 6) peek 按行段
    r = run(["--config", cfg_path, "peek", handle, "--lines", "1:5"])
    check("peek lines", "[CTXKIT/peek]" in r.stdout and "line-000" in r.stdout, r.stdout[:200])

    # 7) peek 同片段重复 → unchanged
    r = run(["--config", cfg_path, "peek", handle, "--lines", "1:5"])
    check("peek dedup -> unchanged", "[CTXKIT/unchanged]" in r.stdout, r.stdout[:200])

    # 8) peek grep
    r = run(["--config", cfg_path, "peek", handle, "--grep", "line-042"])
    check("peek grep", "L43:" in r.stdout or "line-042" in r.stdout, r.stdout[:200])

    # 9) note 追加 + 幂等
    cwd = tmp
    nb = os.path.join(cwd, "notebook.md")
    r = run(["--config", cfg_path, "note", "--section", "implement", "--add", "路由|lib/a.dart|42|统一入口"], cwd=tmp)
    check("note create section", os.path.isfile(nb) and "## implement" in open(nb).read(), r.stdout)
    run(["--config", cfg_path, "note", "--section", "implement", "--add", "路由|lib/a.dart|42|统一入口"], cwd=tmp)
    content = open(nb).read()
    check("note idempotent", content.count("统一入口") == 1, content)
    r = run(["--config", cfg_path, "note", "--section", "implement", "--add", "状态|lib/b.dart|7|改为Provider"], cwd=tmp)
    check("note append same section", "## implement" in open(nb).read() and "状态|lib/b.dart" in open(nb).read())
    r = run(["--config", cfg_path, "note", "--section", "test", "--add", "用例|t_test.dart|1|新增边界"], cwd=tmp)
    check("note new section", "## test" in open(nb).read())

    # 9b) note 查/清
    r = run(["--config", cfg_path, "note", "--list"], cwd=tmp)
    check("note list sections", "## implement" in r.stdout and "## test" in r.stdout, r.stdout)
    r = run(["--config", cfg_path, "note", "--show", "implement"], cwd=tmp)
    check("note show section", "路由|lib/a.dart" in r.stdout and "## test" not in r.stdout, r.stdout)
    r = run(["--config", cfg_path, "note", "--clear-section", "implement"], cwd=tmp)
    check("note clear-section keeps title", "## implement" in open(nb).read() and
          "统一入口" not in open(nb).read() and "## test" in open(nb).read(), open(nb).read())
    check("note clear-section backup", os.path.isdir(os.path.join(store, "notebook-backups")), r.stdout)
    r = run(["--config", cfg_path, "note", "--clear"], cwd=tmp)
    check("note clear all", open(nb).read() == "", open(nb).read())
    # 清空后重建（需求 B 场景）
    r = run(["--config", cfg_path, "note", "--section", "reqB", "--add", "接口|api.dart|9|新契约"], cwd=tmp)
    check("note rebuild after clear", "## reqB" in open(nb).read() and "统一入口" not in open(nb).read(), open(nb).read())

    # 10) hook 三 profile 预算契约
    tp = os.path.join(tmp, "transcript.jsonl")
    with open(tp, "w") as f:
        f.write("x" * 2000)
    def hook_in(sid):
        return json.dumps({"cwd": "/x/.agentflow-runner/runs/run-1/workspace",
                           "transcript_path": tp, "session_id": sid,
                           "hook_event_name": "PostToolUse"})
    r = run(["--config", cfg_path, "hook", "--profile", "claude"], input=hook_in("s-claude"))
    out = json.loads(r.stdout) if r.stdout.strip() else {}
    check("hook claude decision", out.get("decision") == "block" and "reason" in out, r.stdout)
    r = run(["--config", cfg_path, "hook", "--profile", "codebuddy"], input=hook_in("s-cb"))
    out = json.loads(r.stdout) if r.stdout.strip() else {}
    check("hook codebuddy additionalContext",
          "additionalContext" in out.get("hookSpecificOutput", {}), r.stdout)
    r = run(["--config", cfg_path, "hook", "--profile", "codex"], input=hook_in("s-codex"))
    out = json.loads(r.stdout) if r.stdout.strip() else {}
    check("hook codex systemMessage", "systemMessage" in out and out["systemMessage"], r.stdout)

    # 11) 每会话一次 flag 去重
    r = run(["--config", cfg_path, "hook", "--profile", "claude"], input=hook_in("s-claude"))
    check("hook flag dedup", r.stdout.strip() == "", repr(r.stdout))

    # 12) scope 外放行
    outside = json.dumps({"cwd": "/home/user/project", "transcript_path": tp,
                          "session_id": "s-out", "hook_event_name": "PostToolUse"})
    r = run(["--config", cfg_path, "hook", "--profile", "claude"], input=outside)
    check("scope outside pass", r.stdout.strip() == "", repr(r.stdout))

    # 13) null transcript 放行
    nulltp = json.dumps({"cwd": "/x/.agentflow-runner/runs/r", "transcript_path": None,
                         "session_id": "s-null", "hook_event_name": "PostToolUse"})
    r = run(["--config", cfg_path, "hook", "--profile", "codex"], input=nulltp)
    check("null transcript pass", r.stdout.strip() == "", repr(r.stdout))

    # 14) codebuddy 输出替换（超大 tool_response）
    tr = json.dumps({"cwd": "/x/.agentflow-runner/runs/r", "transcript_path": None,
                     "session_id": "s-replace", "hook_event_name": "PostToolUse",
                     "tool_name": "Bash", "tool_response": {"stdout": "Z" * 3000}})
    r = run(["--config", cfg_path, "hook", "--profile", "codebuddy"], input=tr)
    out = json.loads(r.stdout) if r.stdout.strip() else {}
    check("codebuddy updatedToolOutput",
          "updatedToolOutput" in out.get("hookSpecificOutput", {}), r.stdout[:200])

    # 15) stash 桥接
    r = run(["--config", cfg_path, "stash"], input="Q" * 3000)
    check("stash handle", "[CTXKIT]" in r.stdout and "obs-" in r.stdout, r.stdout[:120])

    # 15b) notebook 读写全自动（thread 定位 + 自动记 + 自动注入增量）
    acfg = dict(cfg)
    acfg["scope"] = ""  # 本地场景：所有目录生效
    acfg["features"] = {"handle": True, "dedup": True, "note": True, "budget": False, "autoNote": True}
    acfg["limits"] = dict(cfg["limits"]); acfg["limits"]["injectMaxEntries"] = 3; acfg["limits"]["injectMaxChars"] = 4000
    acfg_path = os.path.join(tmp, "auto-config.json")
    with open(acfg_path, "w") as f:
        json.dump(acfg, f)
    proj = os.path.join(tmp, "project")
    os.makedirs(proj, exist_ok=True)
    workdir = os.path.join(proj, "subdir")
    os.makedirs(workdir, exist_ok=True)
    # thread 来自 .ctxkit-thread（项目根）
    with open(os.path.join(proj, ".ctxkit-thread"), "w") as f:
        f.write("req-A\n")
    def ahook(event, extra=None, sid="auto-s1"):
        d = {"cwd": workdir, "session_id": sid, "hook_event_name": event}
        if extra:
            d.update(extra)
        return json.dumps(d)
    # PostToolUse 自动记：cwd 是子目录，thread 文件在项目根（验证 find upward）
    r = run(["--config", acfg_path, "hook", "--profile", "claude"], cwd=proj,
            input=ahook("PostToolUse", {"tool_name": "Read",
                        "tool_input": {"file_path": os.path.join(proj, "main.dart"), "offset": 42, "limit": 20},
                        "tool_response": {"content": "x" * 100}}))
    nb = os.path.join(proj, "notebook.md")
    check("auto-record writes thread section",
          os.path.isfile(nb) and "## req-A" in open(nb).read() and "读|main.dart|42|" in open(nb).read(),
          open(nb).read() if os.path.isfile(nb) else "no notebook")
    # 同一动作再触发 → 不重复写
    run(["--config", acfg_path, "hook", "--profile", "claude"], cwd=proj,
        input=ahook("PostToolUse", {"tool_name": "Read",
                    "tool_input": {"file_path": os.path.join(proj, "main.dart"), "offset": 42, "limit": 20},
                    "tool_response": {"content": "x" * 100}}))
    check("auto-record dedup", open(nb).read().count("读|main.dart|42|") == 1, open(nb).read())
    # 换需求：改 thread → 新章节
    with open(os.path.join(proj, ".ctxkit-thread"), "w") as f:
        f.write("req-B\n")
    run(["--config", acfg_path, "hook", "--profile", "claude"], cwd=proj,
        input=ahook("PostToolUse", {"tool_name": "Bash",
                    "tool_input": {"command": "grep TODO lib/"}, "tool_response": {"stdout": "a"}}))
    check("auto-record new thread section",
          "## req-B" in open(nb).read() and "查|-|-|Bash: grep TODO" in open(nb).read(), open(nb).read())
    # SessionStart 注入最近 N 条（req-B 章节）
    r = run(["--config", acfg_path, "hook", "--profile", "claude"], cwd=proj,
            input=ahook("SessionStart"))
    out = json.loads(r.stdout) if r.stdout.strip() else {}
    inject = out.get("hookSpecificOutput", {}).get("additionalContext", "")
    check("SessionStart injects thread history", "[CTXKIT/note]" in inject and "req-B" in inject, inject[:200])
    # UserPromptSubmit 注入增量（首轮应注入 2 条 req-B 事实）
    r = run(["--config", acfg_path, "hook", "--profile", "claude"], cwd=proj,
            input=ahook("UserPromptSubmit", sid="auto-s2"))
    out = json.loads(r.stdout) if r.stdout.strip() else {}
    inject1 = out.get("hookSpecificOutput", {}).get("additionalContext", "")
    check("UserPromptSubmit injects delta", "[CTXKIT/note]" in inject1 and "事实" in inject1, inject1[:200])
    # 同 sid 第二轮 → 已投递，不再注入（去重）
    r = run(["--config", acfg_path, "hook", "--profile", "claude"], cwd=proj,
            input=ahook("UserPromptSubmit", sid="auto-s2"))
    check("UserPromptSubmit delta dedup", r.stdout.strip() == "", r.stdout[:200])
    # thread 命令
    r = run(["--config", acfg_path, "thread"], cwd=proj)
    check("thread show", "req-B" in r.stdout, r.stdout)
    r = run(["--config", acfg_path, "thread", "req-C"], cwd=proj)
    check("thread set", open(os.path.join(proj, ".ctxkit-thread")).read().strip() == "req-C", r.stdout)

    # 15c) thread --new 自动生成 + 覆盖保护 + 新会话同 ID 续接（断点续做核心）
    proj2 = os.path.join(tmp, "proj-new")
    os.makedirs(os.path.join(proj2, "lib"), exist_ok=True)
    r = run(["--config", acfg_path, "thread", "--new", "--prefix", "req"], cwd=proj2)
    tid = open(os.path.join(proj2, ".ctxkit-thread")).read().strip()
    check("thread --new generates", tid.startswith("req-") and len(tid) > 12 and "已写入" in r.stdout, r.stdout)
    # 再 --new 不覆盖（保护旧分区）
    r2 = run(["--config", acfg_path, "thread", "--new"], cwd=proj2)
    check("thread --new no overwrite", open(os.path.join(proj2, ".ctxkit-thread")).read().strip() == tid, r2.stdout)
    # --force 才覆盖
    run(["--config", acfg_path, "thread", "--new", "--prefix", "req", "--force"], cwd=proj2)
    tid2 = open(os.path.join(proj2, ".ctxkit-thread")).read().strip()
    check("thread --new force", tid2 != tid and tid2.startswith("req-"), tid2)
    # 会话1（session-A）用 thread --new 生成的 ID 记一条事实
    def h2(event, sid, extra=None):
        d = {"cwd": os.path.join(proj2, "lib"), "session_id": sid, "hook_event_name": event}
        if extra: d.update(extra)
        return json.dumps(d)
    run(["--config", acfg_path, "hook", "--profile", "claude"], cwd=proj2,
        input=h2("PostToolUse", "sess-A", {"tool_name": "Read",
                 "tool_input": {"file_path": os.path.join(proj2, "lib", "x.dart"), "offset": 7, "limit": 10},
                 "tool_response": {"content": "y"}}))
    nb2 = os.path.join(proj2, "notebook.md")
    check("new-thread recorded under generated section",
          "## " + tid2 in open(nb2).read() and "读|x.dart|7|" in open(nb2).read(), open(nb2).read())
    # 会话2：完全不同的 session_id（模拟上下文到顶后重开会话）→ SessionStart 应注入同一 thread 章节
    r = run(["--config", acfg_path, "hook", "--profile", "claude"], cwd=proj2,
            input=h2("SessionStart", "sess-B-DIFFERENT"))
    out = json.loads(r.stdout) if r.stdout.strip() else {}
    inj = out.get("hookSpecificOutput", {}).get("additionalContext", "")
    check("new session same ID continues (breakpoint resume)",
          "[CTXKIT/note]" in inj and "x.dart" in inj and tid2 in inj, inj[:300])

    # 15d) config 子命令：四开关独立 + 上限 KB 换算 + 别名 + --last
    ccfg = os.path.join(tmp, "cmd-config.json")
    with open(ccfg, "w") as f:
        json.dump({}, f)
    r = run(["--config", ccfg, "config"])
    check("config list four features",
          all(k in r.stdout for k in ("handle", "dedup", "budget", "note")), r.stdout[:200])
    run(["--config", ccfg, "config", "set", "handle", "off"])
    d = json.load(open(ccfg))
    check("config set handle off", d["features"]["handle"] is False, str(d))
    run(["--config", ccfg, "config", "set", "dedup", "off"])
    d = json.load(open(ccfg))
    rn = run(["--config", ccfg, "config", "get", "note"])
    check("config independent switches", d["features"]["dedup"] is False and "= True" in rn.stdout,
          str(d) + rn.stdout)
    run(["--config", ccfg, "config", "set", "budgetbytes", "600"])
    d = json.load(open(ccfg))
    check("config budgetBytes KB->B", d["limits"]["budgetBytes"] == 600 * 1024, str(d["limits"]))
    r = run(["--config", ccfg, "config", "get", "上限"])
    check("config alias get", "features.budget" in r.stdout, r.stdout)
    run(["--config", ccfg, "config", "toggle", "note"])
    d = json.load(open(ccfg))
    check("config toggle note", d["features"]["note"] is False, str(d))
    r = run(["--config", ccfg, "config", "set", "budgetbytes", ""])
    check("config empty value no write", "跟上 VALUE" in r.stdout, r.stdout)
    # note --show --last（防整章读爆）
    p3 = os.path.join(tmp, "proj-last"); os.makedirs(p3, exist_ok=True)
    for n in range(5):
        run(["--config", acfg_path, "note", "--section", "S", "--add", "条目{}".format(n)], cwd=p3)
    r = run(["--config", acfg_path, "note", "--show", "S", "--last", "2"], cwd=p3)
    check("note --show --last", "条目3" in r.stdout and "条目4" in r.stdout and "条目0" not in r.stdout, r.stdout)

    # 15e) 项目地图：首建 / Stop 提炼拦截 / 去重 / merged / 公共章节双向同步 / SessionStart 注入
    mcfg = dict(acfg)
    mcfg["features"] = dict(acfg["features"]); mcfg["features"]["map"] = True
    mcfg["limits"] = dict(acfg["limits"]); mcfg["limits"]["mapMaxChars"] = 8000
    mpath_cfg = os.path.join(tmp, "map-config.json")
    with open(mpath_cfg, "w") as f:
        json.dump(mcfg, f)
    proj_m = os.path.join(tmp, "proj-map"); os.makedirs(os.path.join(proj_m, "lib"), exist_ok=True)
    with open(os.path.join(proj_m, ".ctxkit-thread"), "w") as f:
        f.write("req-M\n")
    def mhook(event, sid="ms1", extra=None):
        d = {"cwd": os.path.join(proj_m, "lib"), "session_id": sid, "hook_event_name": event}
        if extra: d.update(extra)
        return json.dumps(d)
    # notebook 先有事实（通过自动记）
    run(["--config", mpath_cfg, "hook", "--profile", "claude"], cwd=proj_m,
        input=mhook("PostToolUse", extra={"tool_name": "Read",
             "tool_input": {"file_path": os.path.join(proj_m, "lib", "router.dart"), "offset": 12, "limit": 20},
             "tool_response": {"content": "z"}}))
    nb_m = os.path.join(proj_m, "notebook.md")
    mapfile = os.path.join(proj_m, "docs", "PROJECT-MAP.md")
    # Stop → block 一次，要求提炼；并首次建地图
    r = run(["--config", mpath_cfg, "hook", "--profile", "claude"], cwd=proj_m,
            input=mhook("Stop", extra={"stop_hook_active": False, "last_assistant_message": "done"}))
    out = json.loads(r.stdout) if r.stdout.strip() else {}
    check("map Stop blocks with digest", out.get("decision") == "block" and "router.dart" in out.get("reason", "")
          and "PROJECT-MAP.md" in out.get("reason", ""), r.stdout[:300])
    check("map first-create on Stop", os.path.isfile(mapfile), mapfile)
    seed = open(mapfile).read()
    check("map seed from notebook", "待提炼" in seed and "router.dart" in seed, seed[:200])
    # 被 block 后的再次 Stop（stop_hook_active=true）→ 不再拦
    r2 = run(["--config", mpath_cfg, "hook", "--profile", "claude"], cwd=proj_m,
             input=mhook("Stop", extra={"stop_hook_active": True}))
    check("map no repeat block", r2.stdout.strip() == "", r2.stdout[:200])
    # merged 标记本批为已沉淀 → 再主动 Stop 也不拦（模拟模型已提炼完）
    run(["--config", mpath_cfg, "map", "merged", "--thread", "req-M"], cwd=proj_m)
    r3 = run(["--config", mpath_cfg, "hook", "--profile", "claude"], cwd=proj_m,
             input=mhook("Stop", sid="ms2", extra={"stop_hook_active": False}))
    check("map merged stops prompting", r3.stdout.strip() == "", r3.stdout[:200])
    # sync 已移除：不再往 notebook 写公共块
    rs = run(["--config", mpath_cfg, "map", "sync"], cwd=proj_m)
    check("map sync deprecated notice", "已移除" in rs.stdout, rs.stdout)
    check("no public block in notebook", "CTXKIT:PUBLIC" not in open(nb_m).read()
          and "## COMMON" not in open(nb_m).read(), open(nb_m).read()[-300:])
    # SessionStart 直接注入地图文件全文
    r4 = run(["--config", mpath_cfg, "hook", "--profile", "claude"], cwd=proj_m,
             input=mhook("SessionStart", sid="ms3"))
    out4 = json.loads(r4.stdout) if r4.stdout.strip() else {}
    inj = out4.get("hookSpecificOutput", {}).get("additionalContext", "")
    check("map file injected at SessionStart", "项目地图" in inj and "router.dart" in inj, inj[:300])
    # map off 时 Stop 不拦
    offcfg = dict(mcfg); offcfg["features"] = dict(mcfg["features"]); offcfg["features"]["map"] = False
    offp = os.path.join(tmp, "map-off.json")
    with open(offp, "w") as f: json.dump(offcfg, f)
    r5 = run(["--config", offp, "hook", "--profile", "claude"], cwd=proj_m,
             input=mhook("Stop", sid="ms4", extra={"stop_hook_active": False}))
    check("map off no block", r5.stdout.strip() == "", r5.stdout[:200])

    # 15f) 直接读地图：改地图后开会话即时生效（无副本陈旧）、不写 notebook、跨 thread 共享、上限、路径可配
    mapdoc = ("# 项目地图\n\n顶层说明。\n\n## 稳定机制\n\n- 路由统一走 RouteUtil.build\n"
              "- 状态用 Provider\n\n## 目录结构\n\n- lib/router.dart 统一入口\n")
    with open(mapfile, "w") as f:
        f.write(mapdoc)
    r6 = run(["--config", mpath_cfg, "hook", "--profile", "claude"], cwd=proj_m,
             input=mhook("SessionStart", sid="ms5"))
    out6 = json.loads(r6.stdout) if r6.stdout.strip() else {}
    inj6 = out6.get("hookSpecificOutput", {}).get("additionalContext", "")
    check("map full text injected directly", all(x in inj6 for x in
          ("顶层说明", "## 稳定机制", "路由统一走 RouteUtil.build", "## 目录结构", "lib/router.dart")), inj6[:400])
    check("map injection does not touch notebook", "CTXKIT:PUBLIC" not in open(nb_m).read()
          and "顶层说明" not in open(nb_m).read(), open(nb_m).read()[:200])
    # 关键：会话中途改地图（模拟 Stop 提炼写回），下次开会话立即读到新内容，无副本陈旧
    with open(mapfile, "a") as f:
        f.write("\n## 中途新增机制\n\n- 新提炼的事件总线约定\n")
    r6b = run(["--config", mpath_cfg, "hook", "--profile", "claude"], cwd=proj_m,
              input=mhook("SessionStart", sid="ms5b"))
    inj6b = json.loads(r6b.stdout)["hookSpecificOutput"]["additionalContext"]
    check("map edit visible next session (no stale copy)", "新提炼的事件总线约定" in inj6b, inj6b[-300:])
    with open(os.path.join(proj_m, ".ctxkit-thread"), "w") as f:
        f.write("req-OTHER\n")  # 换 thread，地图仍应可见（不按 ID）
    r7 = run(["--config", mpath_cfg, "hook", "--profile", "claude"], cwd=proj_m,
             input=mhook("SessionStart", sid="ms6"))
    inj7 = json.loads(r7.stdout)["hookSpecificOutput"]["additionalContext"] if r7.stdout.strip() else ""
    check("map shared across threads", "路由统一走 RouteUtil.build" in inj7, inj7[:200])
    with open(os.path.join(proj_m, ".ctxkit-thread"), "w") as f:
        f.write("req-M\n")  # 还原
    # 注入上限：地图超 injectMaxChars 时截断且提示路径
    small = dict(mcfg); small["limits"] = dict(mcfg["limits"]); small["limits"]["injectMaxChars"] = 60
    sp = os.path.join(tmp, "map-smallcap.json")
    with open(sp, "w") as f:
        json.dump(small, f)
    r8 = run(["--config", sp, "hook", "--profile", "claude"], cwd=proj_m,
             input=mhook("SessionStart", sid="ms7"))
    inj8 = json.loads(r8.stdout)["hookSpecificOutput"]["additionalContext"] if r8.stdout.strip() else ""
    check("map inject capped", "已截断" in inj8 and "PROJECT-MAP.md" in inj8, inj8[:200])
    # 地图路径可配：项目已有地图文件（绝对路径）→ 指过去即读它，不读默认路径
    altmap = os.path.join(tmp, "ALT-MAP.md")
    with open(altmap, "w") as f:
        f.write("# 备用地图\n\n## 专属机制\n\n- 用 GetX 路由\n")
    pcfg = dict(mcfg); pcfg["mapFile"] = altmap
    pp = os.path.join(tmp, "map-path.json")
    with open(pp, "w") as f:
        json.dump(pcfg, f)
    st = run(["--config", pp, "map", "status"], cwd=proj_m)
    check("map absolute path configured", altmap in st.stdout, st.stdout)
    r9 = run(["--config", pp, "hook", "--profile", "claude"], cwd=proj_m,
             input=mhook("SessionStart", sid="ms8"))
    inj9 = json.loads(r9.stdout)["hookSpecificOutput"]["additionalContext"] if r9.stdout.strip() else ""
    check("map from custom path injected", "备用地图" in inj9 and "用 GetX 路由" in inj9, inj9[:200])

    # 15f) 语义提炼：raw 带前缀 → 攒够 N 条 Stop 拦一次 → 模型改写语义行 → 注入/地图只吃语义
    rcfg = dict(acfg)
    rcfg["ledger"] = os.path.join(tmp, "refine-ledger.json")
    rcfg["features"] = dict(acfg["features"]); rcfg["features"].pop("map", None)
    rcfg["features"]["refine"] = True
    rcfg["limits"] = dict(acfg["limits"]); rcfg["limits"]["refineEvery"] = 2
    rp = os.path.join(tmp, "refine-config.json")
    with open(rp, "w") as f:
        json.dump(rcfg, f)
    proj_r = os.path.join(tmp, "proj-refine"); os.makedirs(proj_r, exist_ok=True)
    with open(os.path.join(proj_r, ".ctxkit-thread"), "w") as f:
        f.write("req-R\n")
    def rhook(event, sid="rs1", extra=None):
        d = {"cwd": proj_r, "session_id": sid, "hook_event_name": event}
        if extra: d.update(extra)
        return json.dumps(d)
    def raw_action(n):
        return rhook("PostToolUse", extra={"tool_name": "Read",
            "tool_input": {"file_path": os.path.join(proj_r, "f{}.dart".format(n)), "offset": n * 10},
            "tool_response": {"content": "z"}})
    run(["--config", rp, "hook", "--profile", "claude"], cwd=proj_r, input=raw_action(1))
    nb_r = os.path.join(proj_r, "notebook.md")
    check("refine raw prefixed", "[CTXKIT-raw] 读|f1.dart|" in open(nb_r).read(), open(nb_r).read())
    # 只有 1 条（<2）→ 不拦
    r = run(["--config", rp, "hook", "--profile", "claude"], cwd=proj_r,
            input=rhook("Stop", extra={"stop_hook_active": False}))
    check("refine waits for threshold", r.stdout.strip() == "", r.stdout[:200])
    run(["--config", rp, "hook", "--profile", "claude"], cwd=proj_r, input=raw_action(2))
    # 攒够 2 条 → block，reason 带素材与指令
    r = run(["--config", rp, "hook", "--profile", "claude"], cwd=proj_r,
            input=rhook("Stop", extra={"stop_hook_active": False}))
    out = json.loads(r.stdout) if r.stdout.strip() else {}
    reason = out.get("reason", "")
    check("refine Stop blocks with raw digest",
          out.get("decision") == "block" and "2 条动作流水账" in reason and "f1.dart" in reason
          and "主题" in reason, r.stdout[:400])
    # 同批再 Stop → hash 去重不重复拦
    r = run(["--config", rp, "hook", "--profile", "claude"], cwd=proj_r,
            input=rhook("Stop", sid="rs2", extra={"stop_hook_active": False}))
    check("refine same batch no repeat block", r.stdout.strip() == "", r.stdout[:200])
    # 模型改写：用 note 命令写入语义行（不带 raw 前缀）
    run(["--config", rp, "note", "--section", "req-R",
         "--add", "路由方案|router.dart|12|FlutterBoost 在 init 阶段拦截，GetX 只管页面内跳转"], cwd=proj_r)
    # SessionStart：语义优先，raw 不注入
    r = run(["--config", rp, "hook", "--profile", "claude"], cwd=proj_r, input=rhook("SessionStart"))
    inj = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else ""
    check("refine semantic injected, raw filtered",
          "FlutterBoost" in inj and "[CTXKIT-raw]" not in inj, inj[:400])
    # 模型写笔记/改地图本身不产生新 raw（否则提炼动作自己又攒出待提炼，永远清不完）
    before = open(nb_r).read().count("[CTXKIT-raw]")
    run(["--config", rp, "hook", "--profile", "claude"], cwd=proj_r,
        input=rhook("PostToolUse", extra={"tool_name": "Edit",
            "tool_input": {"file_path": nb_r}, "tool_response": {}}))
    check("refine ignores notebook self-write",
          open(nb_r).read().count("[CTXKIT-raw]") == before, open(nb_r).read()[-200:])
    # 关掉 refine → 不拦（其他功能不受影响）
    off = dict(rcfg); off["features"] = dict(rcfg["features"]); off["features"]["refine"] = False
    op = os.path.join(tmp, "refine-off.json")
    with open(op, "w") as f:
        json.dump(off, f)
    r = run(["--config", op, "hook", "--profile", "claude"], cwd=proj_r,
            input=rhook("Stop", sid="rs3", extra={"stop_hook_active": False}))
    check("refine off no block", r.stdout.strip() == "", r.stdout[:200])
    # 16) 总开关关闭 → 透传
    cfg["enabled"] = False
    with open(cfg_path, "w") as f:
        json.dump(cfg, f)
    r = run(["--config", cfg_path, "wrap", "--", "printf", "raw"])
    check("master off passthrough", r.stdout.strip() == "raw", repr(r.stdout))

    print("\n=== {} passed, {} failed ===".format(len(PASS), len(FAIL)))
    if FAIL:
        print("FAILED:", FAIL)
        sys.exit(1)


if __name__ == "__main__":
    main()
