#!/usr/bin/env python3
"""ctxkit —— 上下文治理工具包（零依赖，Python 3.7+）。

把四个机制做成一套可开关、可设上限的工具：
  wrap   观测句柄化 + 单次观察上限 + 内容去重（三合一）
  peek   按行段/关键词取回句柄内容，重复取回标记 [unchanged]
  note   notebook.md 增/查/清：追加(幂等)、--list/--show、--clear/--clear-section(自动备份)
  thread 显示/生成/设置会话链 ID（--new 自动生成，决定 notebook 读写哪个章节）
  hook   上下文预算闸 + notebook 自动读写 + Stop 语义提炼（SessionStart/UserPromptSubmit/PostToolUse/Stop）
  config 查看/设置功能开关与上限（handle/dedup/budget/note/refine/map + budgetBytes 等）
  map    项目地图维护：init 首建 / facts 提炼素材 / merged 标记已沉淀 / status（会话开启自动读地图注入）
  status 查看生效配置与状态
  init   生成默认配置文件

用法：
  ctxkit wrap -- <command>            # 包装命令：大输出落盘回句柄，重复输出回 unchanged
  ctxkit peek <handle> [--lines A:B] [--grep PAT]
  ctxkit note --section NAME --add "主题|文件|行号|一句话"
  ctxkit thread                       # 显示当前 thread（含来源：env/文件/session_id）
  ctxkit thread --new [--prefix P]    # 自动生成 ID 并写入项目根 .ctxkit-thread
  ctxkit thread <ID>                  # 手动设置 ID
  ctxkit hook --profile claude|codebuddy|codex   # 读 stdin JSON，输出 hook 契约
  ctxkit config                       # 列出所有开关与上限
  ctxkit config set handle off        # 关观测句柄化；别名 dedup/budget/note/预算...
  ctxkit config set budgetbytes 600   # 上下文上限按 KB 解释 → 600KB
  ctxkit config toggle note           # 翻转某开关
  ctxkit status
  ctxkit init [--force]

notebook 自动化（本地 CLI 核心）：
  thread ID = env CTXKIT_THREAD > cwd/.ctxkit-thread > session_id
  PostToolUse    ：把工具动作机械记成一条 [CTXKIT-raw] 流水账到 ## <thread>（hash 去重）
  Stop（refine） ：攒够 refineEvery（3）条 raw 才 block 一次，让模型改写成语义事实
                   （主题|文件|行号|一句话事实，对标 LoopForge READ-NOTE；raw 自动过滤不注入）
  SessionStart   ：开工自动注入语义事实的最后 N 条（默认 12）；无语义时才退化注入 raw
  UserPromptSubmit：每轮注入 ledger 中未投递过的增量（语义优先），有上限
  这样读写全自动，模型无需知道"当前是哪个需求"，hook 按 thread 自己定位。

配置查找顺序：--config > CTXKIT_CONFIG > ~/.ctxkit/config.json > 内置默认。
任一异常一律 fail-open（不阻塞工作）；wrap/peek/note 出错返回原始结果。

能力边界（实测 2026-12-12）：
  Claude Code / Codex 的 PostToolUse 不能替换工具输出，只能追加上下文/收尾指令，
  因此大输出的真正“句柄化”靠模型主动 ctxkit wrap；hook 层只做预算闸与提示。
  CodeBuddy / opencode 支持替换输出，hook/插件层可自动句柄化超大 tool_response。
"""
import argparse
import datetime
import hashlib
import json
import os
import random
import subprocess
import sys

HOME = os.path.expanduser("~")
DEFAULT_CONFIG_PATH = os.path.join(HOME, ".ctxkit", "config.json")

DEFAULTS = {
    "enabled": True,
    "scope": "",  # 空=所有目录生效；LoopForge runner 填 ".agentflow-runner/runs"
    "excludeScope": "",  # cwd 含此串则跳过（本地配置填 ".agentflow-runner/runs" 避免干扰 runner）
    "features": {"handle": True, "dedup": True, "note": True, "budget": True,
                 "autoNote": True, "refine": True, "map": False},
    # refine: 语义提炼（依赖 note+autoNote，默认开）——Stop 时让模型把 [CTXKIT-raw] 流水账改写成语义事实
    # map: 项目地图（依赖 note，默认关，按需开）
    "limits": {
        "observationMaxChars": 20000,  # wrap：超过则落盘回句柄
        "peekMaxChars": 12000,         # peek：单次取回上限
        "previewLines": 8,             # 句柄预览头/尾各取几行
        "previewChars": 3000,          # 预览总字符上限
        "budgetBytes": 614400,         # hook：会话 transcript 预算（600KB）
        "injectMaxEntries": 12,        # SessionStart 注入最近 N 条
        "injectMaxChars": 4000,        # 每轮注入字符上限
        "refineEvery": 3,              # 攒够 N 条 raw 流水账才 Stop 拦一次（省 token）
        "refineMaxChars": 3000,        # Stop 提示里附带的 raw 素材上限
        "mapMaxChars": 8000,           # Stop 注入给模型的地图提炼素材上限
    },
    "store": "~/.ctxkit/obs",          # 观测原文落盘目录
    "ledger": "~/.ctxkit/ledger.json", # 去重账本
    "flagDir": "~/.ctxkit/flags",      # 预算一次性 flag
    "notebook": "notebook.md",         # 笔记文件名（相对 cwd）
    "threadFile": ".ctxkit-thread",    # 会话链 ID 文件（项目根，一行 ID）
    "mapFile": "docs/PROJECT-MAP.md",  # 项目地图文件（相对项目根，可绝对路径）
    "mapMessage": (
        "【CTXKIT/map】本轮 notebook 有 {n} 条新事实尚未沉淀进项目地图。"
        "请在收尾前打开 {mapfile}：不存在则按当前主题建首版（机制名→关键路径→一句话，≤300 行），"
        "已存在则只从 notebook 的 ## {thread} 章节提炼跨会话稳定机制增量合并（一次性需求流水账不写入）。"
        "新会话开启时会自动读取该地图文件注入，无需写入 notebook 公共章节。"
        "完成后本次不再提示；这是会话内维护，不阻塞提交。"
    ),
    "refineMessage": (
        "【CTXKIT/note】本轮有 {n} 条动作流水账尚未提炼成语义事实（攒够 {every} 条才提示一次，省 token）。"
        "请把下面这些 raw 逐条改写成「主题|文件|行号|一句话事实」——主题是下游引用键（如 路由方案/状态边界/验证结论），"
        "事实写你刚才真正看到或改掉的东西（线索、改动、命令+退出码、关键发现），不是工具名。"
        "直接用 note 命令把改写后的语义行追加进 ## {thread} 章节即可；raw 行会被自动过滤，不必删除。"
        "已完成本批不再提示。"
    ),
    "budgetMessage": (
        "上下文预算已到上限（会话记录 {kb}KB > 预算 {budget_kb}KB）：立即停止常规工作并收尾，"
        "不要再开始新的任务步骤。执行：1) 把当前批次的事实与进度以「主题|文件|行号|一句话」"
        "追加进 notebook.md 自己章节；2) 任务未完成——不提交门禁结果，直接结束会话"
        "（门禁缺失会触发平台重试，下一会话按续作规则从 notebook.md 最后一条记录接上，不会重做）；"
        "3) 任务确已完成——正常提交收尾。"
    ),
    "wrapHint": (
        "[CTXKIT] 输出 {chars} 字符，超过上限 {limit}，已落盘为句柄 {handle}。"
        "预览：\n--- preview ---\n{preview}\n--- end preview ---\n"
        "按需取回：ctxkit peek {handle} --lines 1-{n} ；定位用 ctxkit peek {handle} --grep '关键词'。"
        "不要重跑原命令，也不要整份取回。"
    ),
}


def expand(p):
    return os.path.expanduser(p) if isinstance(p, str) else p


def deep_merge(base, over):
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(explicit=None):
    path = explicit or os.environ.get("CTXKIT_CONFIG") or DEFAULT_CONFIG_PATH
    cfg = dict(DEFAULTS)
    try:
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                cfg = deep_merge(cfg, json.load(f))
    except Exception:
        pass
    # 允许 LT 环境变量覆盖单个上限：CTXKIT_OBSERVATION_MAX_CHARS 等
    for key in cfg.get("limits", {}):
        env = "CTXKIT_" + key.upper()
        if env in os.environ:
            try:
                cfg["limits"][key] = int(os.environ[env])
            except ValueError:
                pass
    cfg["_path"] = path
    return cfg


def ensure_dir(p):
    os.makedirs(p, exist_ok=True)


def load_ledger(cfg):
    p = expand(cfg["ledger"])
    try:
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
                d.setdefault("observations", {})
                d.setdefault("peeked", {})
                d.setdefault("delivered", {})   # notebook 条目 hash → 已注入的 thread 列表
                d.setdefault("autoRecorded", {}) # 工具动作 hash → 已写入标记（避免重复记）
                d.setdefault("mapMerged", {})     # thread → 已沉淀进地图的 notebook 内容 hash
                d.setdefault("mapPrompted", {})   # thread → 已提示过的 hash（避免重复 block）
                d.setdefault("refinePrompted", {})  # thread → 已提示过的 raw 批次 hash
                return d
    except Exception:
        pass
    return {"observations": {}, "peeked": {}, "delivered": {}, "autoRecorded": {},
            "mapMerged": {}, "mapPrompted": {}, "refinePrompted": {}}


def save_ledger(cfg, ledger):
    p = expand(cfg["ledger"])
    ensure_dir(os.path.dirname(p) or ".")
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(ledger, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def new_handle():
    ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    return "obs-{}-{:04x}".format(ts, random.randint(0, 0xFFFF))


def store_path(cfg, handle):
    return os.path.join(expand(cfg["store"]), handle + ".txt")


def make_preview(text, limits):
    lines = text.splitlines()
    n = int(limits["previewLines"])
    head = lines[:n]
    tail = lines[-n:] if len(lines) > n else []
    body = "\n".join(head)
    if tail:
        body += "\n... [{} lines omitted] ...\n".format(max(0, len(lines) - 2 * n))
        body += "\n".join(tail)
    cap = int(limits["previewChars"])
    if len(body) > cap:
        body = body[:cap] + "\n... [preview truncated] ..."
    return body, len(lines)


def cmd_wrap(cfg, argv):
    """运行命令并按上限/去重处理输出。"""
    if not argv:
        sys.stderr.write("usage: ctxkit wrap -- <command>\n")
        return 2
    if argv and argv[0] == "--":
        argv = argv[1:]
    feats = cfg.get("features", {})
    limits = cfg.get("limits", {})
    try:
        proc = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out = proc.stdout.decode("utf-8", "replace")
        err = proc.stderr.decode("utf-8", "replace")
        text = out
        if err:
            text += "\n[stderr]\n" + err
    except Exception as e:
        sys.stdout.write("[ctxkit] wrap 执行失败，原始报错：{}\n".format(e))
        return 127

    sys.stdout.write(stash_text(cfg, text))
    return proc.returncode


def stash_text(cfg, text):
    """把一段文本句柄化：落盘/去重/预览。返回给模型看到的替换文本。供 wrap 与 opencode 桥接。"""
    feats = cfg.get("features", {})
    limits = cfg.get("limits", {})
    if not cfg.get("enabled", True) or not feats.get("handle", True):
        return text
    cap = int(limits["observationMaxChars"])
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    ledger = load_ledger(cfg)
    if feats.get("dedup", True) and digest in ledger["observations"]:
        old = ledger["observations"][digest]
        return ("[CTXKIT/unchanged] 本段输出与已投递观测 {} 完全相同（{} 字符），未重复注入。\n"
                "如需查看：ctxkit peek {} --lines 1:{}\n".format(
                    old["handle"], old["chars"], old["handle"], int(old["lines"])))
    ensure_dir(expand(cfg["store"]))
    handle = new_handle()
    with open(store_path(cfg, handle), "w", encoding="utf-8") as f:
        f.write(text)
    line_count = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
    ledger["observations"][digest] = {
        "handle": handle, "chars": len(text), "lines": line_count,
        "created": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    save_ledger(cfg, ledger)
    if len(text) <= cap:
        return text
    preview, _ = make_preview(text, limits)
    return cfg["wrapHint"].format(
        chars=len(text), limit=cap, handle=handle, preview=preview,
        n=min(line_count, int(limits["previewLines"])))


def cmd_stash(cfg):
    """stdin 进 → 句柄化文本出。opencode 插件通过它复用核心逻辑。"""
    text = sys.stdin.read()
    sys.stdout.write(stash_text(cfg, text))
    return 0


def cmd_peek(cfg, handle, lines=None, grep=None):
    """按行段/关键词取回句柄内容，重复取回标记 unchanged。"""
    p = store_path(cfg, handle)
    if not os.path.isfile(p):
        sys.stdout.write("[CTXKIT] 句柄不存在：{}\n".format(handle))
        return 1
    with open(p, encoding="utf-8") as f:
        content = f.read()
    all_lines = content.splitlines()

    if lines:
        try:
            a, b = lines.split(":")
            start = int(a) if a else 1
            end = int(b) if b else len(all_lines)
        except Exception:
            sys.stdout.write("[CTXKIT] --lines 格式应为 A:B，例如 1:80\n")
            return 1
        start = max(1, start)
        end = min(len(all_lines), end)
        picked = all_lines[start - 1:end]
        label = "{}:{}".format(start, end)
    elif grep:
        pat = grep.lower()
        picked = [(i + 1, ln) for i, ln in enumerate(all_lines) if pat in ln.lower()]
        label = "grep:" + grep
        picked = ["L{}: {}".format(i, ln) for i, ln in picked]
    else:
        picked = all_lines
        label = "all"

    feats = cfg.get("features", {})
    ledger = load_ledger(cfg)
    key = "{}|{}".format(handle, label)
    if feats.get("dedup", True) and key in ledger["peeked"]:
        sys.stdout.write("[CTXKIT/unchanged] {} 的 {} 片段已投递过，本次未重复注入。\n".format(handle, label))
        return 0

    text = "\n".join(picked)
    cap = int(cfg["limits"]["peekMaxChars"])
    truncated = False
    if len(text) > cap:
        text = text[:cap]
        truncated = True
    sys.stdout.write("[CTXKIT/peek] {} {}\n".format(handle, label))
    sys.stdout.write(text)
    if truncated:
        sys.stdout.write("\n[CTXKIT] 已达单次取回上限 {} 字符，用 --lines 分段取回 remainder。\n".format(cap))
    if feats.get("dedup", True):
        ledger["peeked"][key] = datetime.datetime.now().isoformat(timespec="seconds")
        save_ledger(cfg, ledger)
    return 0


def note_path(cfg, cwd, file=None):
    """notebook 路径：优先放在 .ctxkit-thread 所在的项目根（向上找），否则 cwd。
    LoopForge 里没有 thread 文件，cwd 即 run workspace，天然按需求隔离。"""
    name = file or cfg.get("notebook", "notebook.md")
    root = os.path.dirname(find_thread_file(cfg, cwd)) if find_thread_file(cfg, cwd) else cwd
    return os.path.join(root, name)


def note_backup(cfg, path):
    """清空类操作前先备份到 store，返回备份路径；失败返回 None（不阻断清空）。"""
    try:
        if not os.path.isfile(path):
            return None
        bak_dir = os.path.join(expand(cfg["store"]), "notebook-backups")
        ensure_dir(bak_dir)
        ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        dst = os.path.join(bak_dir, "{}-{}.md".format(
            os.path.basename(path) or "notebook", ts))
        with open(path, "r", encoding="utf-8") as src, open(dst, "w", encoding="utf-8") as out:
            out.write(src.read())
        return dst
    except Exception:
        return None


PUBLIC_START = "<!-- CTXKIT:PUBLIC:START -->"
PUBLIC_END = "<!-- CTXKIT:PUBLIC:END -->"


def _plain_sections(lines):
    heads = [(i, ln.strip()[3:].strip()) for i, ln in enumerate(lines)
             if ln and ln.lstrip().startswith("## ")]
    out = []
    for k, (i, name) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        out.append((name, i, end))
    return out


def note_sections(lines):
    """返回 [(章节名, 起始行, 结束行)]，结束行为下一 ## 的下标（不含）。
    旧版 CTXKIT:PUBLIC 边界块仅保留只读兼容（老 notebook 不报错），新工具不再生成这种块。"""
    s = e = None
    for i, ln in enumerate(lines):
        t = ln.strip() if ln else ""
        if t == PUBLIC_START:
            s = i
        elif t == PUBLIC_END and s is not None:
            e = i
            break
    if s is None or e is None:
        return _plain_sections(lines)
    hi = None
    for i in range(s + 1, e):
        if lines[i].startswith("## "):
            hi = i
            break
    out = []
    if hi is not None:
        out.append((lines[hi].strip()[3:].strip(), hi, e))
    masked = lines[:s] + [None] * (e - s + 1) + lines[e + 1:]
    out.extend(_plain_sections(masked))
    return out


def cmd_note(cfg, cwd, section=None, add=None, file=None,
             list_mode=False, show_section=None, clear_all=False, clear_section=None, no_backup=False,
             last=None):
    """notebook.md 的增/查/清。清空前默认备份到 store/notebook-backups/。"""
    if not cfg.get("enabled", True) or not cfg.get("features", {}).get("note", True):
        return 0
    path = note_path(cfg, cwd, file)
    try:
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                lines = f.read().splitlines()
        else:
            lines = []
        secs = note_sections(lines)

        # --list：列章节与条目数
        if list_mode:
            sys.stdout.write("[CTXKIT/note] {}  共 {} 章节\n".format(path, len(secs)))
            for name, i, end in secs:
                sys.stdout.write("  ## {}  ({} 条)\n".format(name, sum(
                    1 for ln in lines[i + 1:end] if ln.strip())))
            return 0

        # --show：显示某章节
        if show_section:
            hit = [s for s in secs if s[0] == show_section]
            if not hit:
                sys.stdout.write("[CTXKIT/note] 章节不存在：{}\n".format(show_section))
                return 1
            name, i, end = hit[0]
            body = [ln for ln in lines[i + 1:end] if ln.strip()]
            if last:
                n = int(last)
                if n > 0:
                    body = body[-n:]
                    sys.stdout.write("[CTXKIT/note] {} 章节最后 {} 条：\n".format(name, len(body)))
            sys.stdout.write("\n".join(body).rstrip() + "\n")
            return 0

        # --clear：清空整个 notebook（保留文件，内容清空）
        if clear_all:
            bak = None if no_backup else note_backup(cfg, path)
            with open(path, "w", encoding="utf-8") as f:
                f.write("")
            sys.stdout.write("[CTXKIT/note] 已清空 {}。备份：{}\n".format(path, bak or "无（--no-backup）"))
            return 0

        # --clear-section：清空某章节的条目（保留章节标题）
        if clear_section:
            hit = [s for s in secs if s[0] == clear_section]
            if not hit:
                sys.stdout.write("[CTXKIT/note] 章节不存在：{}\n".format(clear_section))
                return 1
            name, i, end = hit[0]
            bak = None if no_backup else note_backup(cfg, path)
            # 保留标题行 i，删除 i+1..end 的条目行
            del lines[i + 1:end]
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines).rstrip() + "\n")
            sys.stdout.write("[CTXKIT/note] 已清空 {} 的 {} 章节条目，标题保留。备份：{}\n".format(
                path, clear_section, bak or "无（--no-backup）"))
            return 0

        # 默认：追加条目
        if not section or not add:
            sys.stderr.write("usage: ctxkit note --section NAME --add '主题|文件|行号|一句话'\n"
                             "       ctxkit note --list | --show NAME | --clear | --clear-section NAME\n")
            return 2
        head = "## " + section
        idx = None
        for i, ln in enumerate(lines):
            if ln.strip() == head:
                idx = i
                break
        entry = add.strip()
        if idx is None:
            if lines and lines[-1] != "":
                lines.append("")
            lines.append(head)
            lines.append(entry)
        else:
            end = len(lines)
            for j in range(idx + 1, len(lines)):
                if lines[j].startswith("## "):
                    end = j
                    break
            for j in range(idx + 1, end):
                if lines[j].strip() == entry:
                    sys.stdout.write("[CTXKIT/note] 条目已存在，跳过。\n")
                    return 0
            lines.insert(end, entry)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        sys.stdout.write("[CTXKIT/note] 已追加到 {} 的 {} 章节。\n".format(path, section))
        return 0
    except Exception as e:
        sys.stdout.write("[CTXKIT/note] 操作失败：{}\n".format(e))
        return 0


def find_thread_file(cfg, cwd):
    """从 cwd 向上逐级找 .ctxkit-thread（hook 常在子目录触发，配置文件在项目根）。"""
    name = cfg.get("threadFile", ".ctxkit-thread")
    d = os.path.abspath(cwd or ".")
    while True:
        candidate = os.path.join(d, name)
        if os.path.isfile(candidate):
            return candidate
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def resolve_thread(cfg, cwd, session_id):
    """会话链 ID：env CTXKIT_THREAD > 向上查找 .ctxkit-thread > session_id。决定 notebook 读写哪一段。"""
    env = os.environ.get("CTXKIT_THREAD")
    if env:
        return env.strip()
    tf = find_thread_file(cfg, cwd)
    try:
        if tf:
            val = open(tf, encoding="utf-8").read().strip().splitlines()[0].strip()
            if val:
                return val
    except Exception:
        pass
    return session_id or "unknown"


def gen_thread_id(prefix="t"):
    """生成可读且唯一的 thread ID：前缀-日期-时分秒-4位随机码。"""
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    suffix = "".join(random.choice("0123456789abcdef") for _ in range(4))
    return "{}-{}-{}".format((prefix or "t").strip(), stamp, suffix)


# ---- config 子命令：四个功能独立开关 + 上限，供斜杠命令调用 ----
CONFIG_ALIASES = {
    "handle": ("features", "handle"), "句柄": ("features", "handle"), "观测": ("features", "handle"),
    "dedup": ("features", "dedup"), "去重": ("features", "dedup"),
    "budget": ("features", "budget"), "上限": ("features", "budget"), "预算": ("features", "budget"),
    "note": ("features", "note"), "笔记": ("features", "note"),
    "autonote": ("features", "autoNote"), "自动笔记": ("features", "autoNote"),
    "refine": ("features", "refine"), "提炼": ("features", "refine"), "语义": ("features", "refine"),
    "map": ("features", "map"), "地图": ("features", "map"),
    "mapfile": ("mapFile",), "地图路径": ("mapFile",), "地图文件": ("mapFile",),
    "enabled": ("enabled",), "总开关": ("enabled",),
    "budgetbytes": ("limits", "budgetBytes"), "上下文上限": ("limits", "budgetBytes"),
    "obsmax": ("limits", "observationMaxChars"), "观测上限": ("limits", "observationMaxChars"),
    "injectmax": ("limits", "injectMaxChars"), "注入上限": ("limits", "injectMaxChars"),
    "injectentries": ("limits", "injectMaxEntries"), "注入条数": ("limits", "injectMaxEntries"),
    "refineevery": ("limits", "refineEvery"), "提炼频率": ("limits", "refineEvery"),
    "refinemax": ("limits", "refineMaxChars"), "提炼上限": ("limits", "refineMaxChars"),
    "peekmax": ("limits", "peekMaxChars"), "取回上限": ("limits", "peekMaxChars"),
}


def resolve_config_key(key):
    k = str(key or "").strip()
    if k.lower() in CONFIG_ALIASES:
        return CONFIG_ALIASES[k.lower()]
    if k in CONFIG_ALIASES:
        return CONFIG_ALIASES[k]
    if "." in k:
        parts = tuple(k.split(".", 1))
        if parts[0] in ("features", "limits") and len(parts) == 2:
            return parts
    return None


def parse_config_value(s):
    low = str(s).strip().lower()
    if low in ("on", "true", "1", "yes", "enable", "enabled", "开"):
        return True
    if low in ("off", "false", "0", "no", "disable", "disabled", "关"):
        return False
    try:
        return int(low)
    except ValueError:
        return str(s).strip()


def get_nested(d, path):
    cur = d
    for p in path:
        if not isinstance(cur, dict) or p not in cur:
            return None
        cur = cur[p]
    return cur


def set_nested(d, path, val):
    cur = d
    for p in path[:-1]:
        if not isinstance(cur.get(p), dict):
            cur[p] = {}
        cur = cur[p]
    cur[path[-1]] = val


def cmd_config(cfg, action="list", key=None, value=None):
    """查看/设置开关与上限，写回 --config 指向的配置文件（斜杠命令底座）。"""
    path = cfg.get("_path") or DEFAULT_CONFIG_PATH
    if action == "which":
        sys.stdout.write("[CTXKIT/config] 配置文件：{}\n".format(path))
        return 0

    raw = {}
    try:
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as f:
                raw = json.load(f)
    except Exception:
        raw = {}
    effective = deep_merge(DEFAULTS, raw)

    if action in (None, "list"):
        sys.stdout.write("[CTXKIT/config] 配置文件：{}\n".format(path))
        sys.stdout.write("总开关 enabled : {}\n".format(effective.get("enabled")))
        sys.stdout.write("--- features 功能开关 ---\n")
        for k, v in effective.get("features", {}).items():
            sys.stdout.write("  {:<12} {}\n".format(k, v))
        sys.stdout.write("--- limits 上限 ---\n")
        for k, v in effective.get("limits", {}).items():
            sys.stdout.write("  {:<22} {}\n".format(k, v))
        return 0

    p = resolve_config_key(key)
    if not p:
        sys.stdout.write("[CTXKIT/config] 未知 key：{}（运行 ctxkit config 查看可用项）\n".format(key))
        return 2
    label = ".".join(p)

    if action == "get":
        sys.stdout.write("[CTXKIT/config] {} = {}\n".format(label, get_nested(effective, p)))
        return 0

    if action == "set" and (value is None or str(value).strip() == ""):
        sys.stdout.write("[CTXKIT/config] {} = {}（跟上 VALUE 可修改）\n".format(
            label, get_nested(effective, p)))
        return 0

    if action == "toggle":
        newval = not bool(get_nested(effective, p))
    elif action == "set":
        newval = parse_config_value(value)
        # budgetBytes 输入小整数按 KB 解释（/ctxkit-limit 600 → 600KB）
        if p == ("limits", "budgetBytes") and isinstance(newval, int) and newval < 100000:
            newval = newval * 1024
    else:
        sys.stdout.write("[CTXKIT/config] 未知动作：{}\n".format(action))
        return 2

    set_nested(raw, p, newval)
    try:
        ensure_dir(os.path.dirname(path) or ".")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(raw, f, ensure_ascii=False, indent=2)
        sys.stdout.write("[CTXKIT/config] 已设置 {} = {}  → {}\n".format(label, newval, path))
    except Exception as e:
        sys.stdout.write("[CTXKIT/config] 写入失败：{}\n".format(e))
    return 0


def cmd_thread(cfg, cwd, new_id=None, new=False, prefix="t", force=False):
    """显示 / 自动生成 / 手动设置 .ctxkit-thread。文件写到项目根（向上找到的 thread 文件所在目录，否则 cwd）。"""
    name = cfg.get("threadFile", ".ctxkit-thread")
    existing = find_thread_file(cfg, cwd)
    tf = existing or os.path.join(cwd, name)  # 已有则原地更新，否则新建在 cwd

    if new or new_id:
        if os.path.isfile(tf) and not force and not new_id:
            sys.stdout.write("[CTXKIT/thread] {} 已存在（ID={}）。换 ID 请加 --force，"
                             "或先确认要覆盖旧分区。\n".format(
                                 tf, open(tf, encoding="utf-8").read().strip().splitlines()[0]))
            return 0
        value = gen_thread_id(prefix) if new else new_id.strip()
        try:
            with open(tf, "w", encoding="utf-8") as f:
                f.write(value + "\n")
            sys.stdout.write("[CTXKIT/thread] 已写入 {} → {}\n".format(tf, value))
            sys.stdout.write("[CTXKIT/thread] 新会话（含预算到顶后重开的会话）只要还在本目录下，"
                             "都会用这个 ID 续接 notebook.md 的 ## {} 章节。\n".format(value))
        except Exception as e:
            sys.stdout.write("[CTXKIT/thread] 写入失败：{}\n".format(e))
        return 0

    # 显示当前 thread 及其来源
    env = os.environ.get("CTXKIT_THREAD", "").strip()
    if env:
        sys.stdout.write("[CTXKIT/thread] 当前：{}  来源：环境变量 CTXKIT_THREAD\n".format(env))
    elif existing:
        val = open(existing, encoding="utf-8").read().strip().splitlines()[0]
        sys.stdout.write("[CTXKIT/thread] 当前：{}  来源：{}\n".format(val, existing))
    else:
        sys.stdout.write("[CTXKIT/thread] 当前：未设置（按 session_id 回退，换会话会丢历史）"
                         "  文件：{}\n".format(tf))
    return 0


RAW_PREFIX = "[CTXKIT-raw] "  # 未提炼流水账标记：注入/地图提炼会自动过滤；模型改写后不带此前缀


def auto_note_fact(tool_name, tool_input, tool_response, cfg=None):
    """把一次工具动作机械压成一条 '主题|文件|行号|事实'，不写大段正文。
    返回值带 RAW_PREFIX——它是待提炼的素材，不是可直接复用的语义事实。"""
    ti = tool_input if isinstance(tool_input, dict) else {}
    path = ""
    for k in ("file_path", "path", "notebook_path"):
        if isinstance(ti.get(k), str):
            path = ti[k]
            break
    base = os.path.basename(path)
    # 模型自己写笔记/改地图的动作不再记流水账（否则提炼动作本身产生新 raw，永远清不完）
    own_files = set()
    if cfg:
        own_files.add(os.path.basename(cfg.get("notebook", "notebook.md")))
        own_files.add(os.path.basename(cfg.get("mapFile", "docs/PROJECT-MAP.md")))
    if base in own_files:
        return ""
    if tool_name in ("Read", "ReadFile"):
        loc = str(ti.get("offset", "") or "")
        return RAW_PREFIX + "读|{}|{}|读取文件（offset={} limit={}）".format(
            base, loc, ti.get("offset", "-"), ti.get("limit", "-"))
    if tool_name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return RAW_PREFIX + "改|{}|-|{} 文件".format(base, tool_name)
    if tool_name in ("Grep", "Bash"):
        cmd = ti.get("command") or ti.get("pattern") or ""
        cmd = str(cmd).replace("\n", " ")[:80]
        return RAW_PREFIX + "查|-|-|{}: {}".format(tool_name, cmd)
    if tool_name in ("Glob",):
        return RAW_PREFIX + "列|-|-|Glob {}".format(str(ti.get("pattern", ""))[:80])
    # 其他工具只记名字，不记参数与返回（避免把大段输出写进 notebook）
    return RAW_PREFIX + "tool|-|-|调用 {}".format(tool_name)


def hook_auto_record(cfg, cwd, thread, tool_name, tool_input, tool_response):
    """PostToolUse：把工具动作追加到 notebook 的 ## <thread> 章节，按 hash 去重。"""
    fact = auto_note_fact(tool_name, tool_input, tool_response, cfg)
    if not fact:  # 模型写笔记/改地图本身，不记流水账
        return False
    digest = hashlib.sha256((thread + "|" + fact).encode("utf-8")).hexdigest()
    ledger = load_ledger(cfg)
    if digest in ledger["autoRecorded"]:
        return False
    path = note_path(cfg, cwd)
    try:
        if os.path.isfile(path):
            content = open(path, encoding="utf-8").read()
        else:
            content = ""
        lines = content.splitlines()
        secs = note_sections(lines)
        hit = [s for s in secs if s[0] == thread]
        if hit:
            _, i, end = hit[0]
            lines.insert(end, fact)
        else:
            if lines and lines[-1] != "":
                lines.append("")
            lines.extend(["## " + thread, fact])
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines).rstrip() + "\n")
    except Exception:
        return False
    ledger["autoRecorded"][digest] = datetime.datetime.now().isoformat(timespec="seconds")
    save_ledger(cfg, ledger)
    return True


def hook_inject(cfg, cwd, thread, session_id, mode):
    """SessionStart / UserPromptSubmit：注入该 thread 章节的事实。
    mode=start 注入最近 N 条；mode=prompt 只注入 ledger 未投递过的增量。返回注入文本或空。"""
    path = note_path(cfg, cwd)
    if not os.path.isfile(path):
        return ""
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except Exception:
        return ""
    hit = [s for s in note_sections(lines) if s[0] == thread]
    if not hit:
        return ""
    _, i, end = hit[0]
    entries = [ln.strip() for ln in lines[i + 1:end] if ln.strip()]
    if not entries:
        return ""
    limits = cfg["limits"]
    max_chars = int(limits["injectMaxChars"])
    # 语义优先、raw 兜底：优先注入模型提炼过的语义事实；一条都没有才退化到 raw 流水账
    # （否则 Stop 提炼功能一开，还没提炼时新会话会注入空内容）
    semantic = [e for e in entries if not e.startswith("[CTXKIT")]
    pool = semantic if semantic else entries
    if mode == "start":
        picked = pool[-int(limits["injectMaxEntries"]):]
        picked = [e for e in picked if not e.startswith("[CTXKIT") or e.startswith(RAW_PREFIX)]
    else:  # prompt：未投递的增量
        ledger = load_ledger(cfg)
        delivered = set(ledger["delivered"].get(thread, []))
        picked = []
        for e in pool:
            if e.startswith("[CTXKIT") and not e.startswith(RAW_PREFIX):
                continue
            h = hashlib.sha256(e.encode("utf-8")).hexdigest()
            if h not in delivered:
                picked.append(e)
                delivered.add(h)
        ledger["delivered"][thread] = sorted(delivered)
        save_ledger(cfg, ledger)
    if not picked:
        return ""
    body = "\n".join("- " + e for e in picked)
    truncated = False
    if len(body) > max_chars:
        body = body[:max_chars]
        truncated = True
    head = "[CTXKIT/note] {} 章节（thread={}）已记录 {} 条事实：\n".format(
        cfg.get("notebook", "notebook.md"), thread, len(picked))
    tail = "\n[CTXKIT] 注入已达上限，其余可用 ctxkit note --show {} 查看。".format(thread) if truncated else ""
    return head + body + tail


def scope_ok(cfg, cwd):
    cwd = cwd or ""
    scope = cfg.get("scope", "")
    excl = cfg.get("excludeScope", "")
    if scope and scope not in cwd:
        return False
    if excl and excl in cwd:
        return False
    return True


def extract_tool_text(resp):
    """从 tool_response 中提取可度量的文本。"""
    if resp is None:
        return ""
    if isinstance(resp, str):
        return resp
    if isinstance(resp, dict):
        parts = []
        for k in ("stdout", "output", "content", "text", "result", "stderr"):
            v = resp.get(k)
            if isinstance(v, str) and v:
                parts.append(v)
            elif isinstance(v, (list, dict)):
                parts.append(json.dumps(v, ensure_ascii=False))
        return "\n".join(parts) if parts else json.dumps(resp, ensure_ascii=False)
    return json.dumps(resp, ensure_ascii=False)


# ---- 项目地图：notebook(热) → 地图(稳定) 双向依托 ----
def map_path(cfg, cwd):
    """地图文件路径：绝对路径直接用；相对路径相对项目根（.ctxkit-thread 所在目录，否则 cwd）。
    项目已有地图文件时，用 `config set mapfile <路径>` 指过去即可。"""
    name = cfg.get("mapFile", "docs/PROJECT-MAP.md")
    if os.path.isabs(name):
        return name
    tf = find_thread_file(cfg, cwd)
    root = os.path.dirname(tf) if tf else cwd
    return os.path.join(root, name)


def map_seed(cfg, cwd, thread=None):
    """从 notebook 章节机械生成地图首版素材：只取事实行，压成「机制名|关键路径|一句话」待提炼清单。"""
    path = note_path(cfg, cwd)
    if not os.path.isfile(path):
        return ""
    lines = open(path, encoding="utf-8").read().splitlines()
    picked, raw_fallback = [], []
    for name, i, end in note_sections(lines):
        if thread and name != thread:
            continue
        for ln in lines[i + 1:end]:
            ln = ln.strip()
            if not ln or ln.startswith("<!--"):
                continue
            if ln.startswith(RAW_PREFIX):
                raw_fallback.append(ln[len(RAW_PREFIX):])
            elif not ln.startswith("[CTXKIT"):
                picked.append(ln)
    # 语义事实优先；还没提炼时退化用 raw 当素材（否则地图提炼拿不到东西）
    if not picked:
        picked = raw_fallback
    # 去重保序
    seen, uniq = set(), []
    for ln in picked:
        if ln not in seen:
            seen.add(ln)
            uniq.append(ln)
    return uniq


def map_create(cfg, cwd, thread=None):
    """首次创建地图：机械落一个待提炼骨架（语义提炼留给模型/Stop hook）。返回 (path, 是否新建)。"""
    path = map_path(cfg, cwd)
    if os.path.isfile(path):
        return path, False
    ensure_dir(os.path.dirname(path) or ".")
    facts = map_seed(cfg, cwd, thread)
    header = [
        "# 项目地图",
        "",
        "> 由 ctxkit 辅助维护：跨会话稳定机制索引。ok，从 notebook 各 thread 章节提炼；",
        "> 一次性需求流水账不写入。机制名 → 关键路径 → 一句话；建议 ≤300 行。",
        "> 会话开启时本文件全文自动注入新会话；无需写入 notebook 公共章节。",
        "",
        "## 待提炼（来自 notebook，模型收尾时整理为稳定机制）",
        "",
    ]
    body = ["- " + f for f in facts[:200]] or ["- （notebook 暂无事实，后续由 Stop 收尾维护）"]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(header + body) + "\n")
    return path, True


def map_thread_facts(cfg, cwd, thread):
    """取当前 thread 章节的事实行（Stop 提示与手动维护共用）。"""
    return map_seed(cfg, cwd, thread)


def map_public_text(cfg, cwd):
    """SessionStart 用：直接读地图文件全文注入给所有会话（不按 thread、不经过 notebook 副本）。"""
    if not cfg.get("features", {}).get("map", False):
        return ""
    mpath = map_path(cfg, cwd)
    if not os.path.isfile(mpath):
        return ""
    try:
        body = open(mpath, encoding="utf-8").read().rstrip()
    except Exception:
        return ""
    if not body.strip():
        return ""
    cap = int(cfg.get("limits", {}).get("injectMaxChars", 4000))
    tail = ""
    if len(body) > cap:
        body = body[:cap]
        tail = "\n[CTXKIT] 地图已截断（上限 {} 字符），完整内容见 {}。".format(cap, mpath)
    return "[CTXKIT/map] 项目地图（{}，所有会话共享）：\n".format(mpath) + body + tail


def refine_stop_hook(cfg, cwd, thread, sid):
    """Stop：攒够 N 条 raw 流水账才 block 一次，让模型改写成语义事实写回 notebook。
    比地图提炼优先级高（先有语义事实才能谈沉淀）；每批 hash 只提示一次，不浪费 token。"""
    feats = cfg.get("features", {})
    if not (feats.get("refine", True) and feats.get("note", False) and feats.get("autoNote", False)):
        return None
    path = note_path(cfg, cwd)
    if not os.path.isfile(path):
        return None
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except Exception:
        return None
    hit = [s for s in note_sections(lines) if s[0] == thread]
    if not hit:
        return None
    _, i, end = hit[0]
    raws = [ln.strip() for ln in lines[i + 1:end]
            if ln.strip().startswith(RAW_PREFIX)]
    every = max(1, int(cfg["limits"].get("refineEvery", 3)))
    if len(raws) < every:
        return None
    digest = hashlib.sha256("\n".join(raws).encode("utf-8")).hexdigest()
    ledger = load_ledger(cfg)
    if ledger["refinePrompted"].get(thread) == digest:  # 本批已提示过
        return None
    ledger["refinePrompted"][thread] = digest
    save_ledger(cfg, ledger)
    msg = cfg["refineMessage"].format(n=len(raws), every=every, thread=thread)
    cap = int(cfg["limits"].get("refineMaxChars", 3000))
    snippet = "\n".join(r[len(RAW_PREFIX):] for r in raws)  # 素材不带前缀，模型照着改写
    if len(snippet) > cap:
        snippet = snippet[:cap] + "\n... (截断，完整见 notebook ## {})".format(thread)
    return msg + "\n\n本批流水账（待改写）：\n" + snippet


def map_stop_hook(cfg, cwd, thread, sid):
    """Stop：有新事实未沉淀则 block 一次，让模型做语义提炼写回地图。每批 hash 只提示一次。"""
    feats = cfg.get("features", {})
    if not feats.get("map", False) or not feats.get("note", False) or not feats.get("autoNote", False):
        return None
    facts = map_thread_facts(cfg, cwd, thread)
    if not facts:
        return None
    digest = hashlib.sha256("\n".join(facts).encode("utf-8")).hexdigest()
    ledger = load_ledger(cfg)
    if ledger["mapMerged"].get(thread) == digest:      # 已沉淀
        return None
    if ledger["mapPrompted"].get(thread) == digest:    # 本批已提示过，不反复 block
        return None
    ledger["mapPrompted"][thread] = digest
    save_ledger(cfg, ledger)
    mpath = map_path(cfg, cwd)
    if not os.path.isfile(mpath):
        map_create(cfg, cwd, thread)  # 首次建图
    msg = cfg["mapMessage"].format(
        n=len(facts), mapfile=os.path.basename(mpath), thread=thread)
    # 附上本批事实（限量），让模型不必再回头翻 notebook
    cap = int(cfg["limits"].get("mapMaxChars", 8000))
    snippet = "\n".join("- " + f for f in facts)
    if len(snippet) > cap:
        snippet = snippet[:cap] + "\n... (截断，完整见 notebook ## {})".format(thread)
    return msg + "\n\n本批事实：\n" + snippet


def cmd_map(cfg, cwd, action="status", thread=None):
    """手动地图维护：init/create/sync/facts/status/merged。"""
    feats = cfg.get("features", {})
    if not feats.get("note", True):
        sys.stdout.write("[CTXKIT/map] 需先开启 note 功能。\n")
        return 2
    path = map_path(cfg, cwd)
    if action in ("init", "create"):
        p, created = map_create(cfg, cwd, thread)
        sys.stdout.write("[CTXKIT/map] {}：{}\n".format("已创建" if created else "已存在", p))
    elif action == "sync":
        sys.stdout.write("[CTXKIT/map] sync 已移除：地图不再拷贝进 notebook；"
                         "会话开启时直接读地图文件注入，地图改了下次开会话即生效。\n")
    elif action == "facts":
        facts = map_thread_facts(cfg, cwd, thread or resolve_thread(cfg, cwd, "unknown"))
        sys.stdout.write("\n".join("- " + f for f in facts) + "\n" if facts else "(无事实)\n")
    elif action == "merged":
        t = thread or resolve_thread(cfg, cwd, "unknown")
        facts = map_thread_facts(cfg, cwd, t)
        ledger = load_ledger(cfg)
        if facts:
            ledger["mapMerged"][t] = hashlib.sha256("\n".join(facts).encode("utf-8")).hexdigest()
            save_ledger(cfg, ledger)
            sys.stdout.write("[CTXKIT/map] 已标记 thread {} 本批事实为已沉淀（Stop 不再提示）。\n".format(t))
        else:
            sys.stdout.write("[CTXKIT/map] 无事实可标记。\n")
    else:  # status
        sys.stdout.write("[CTXKIT/map] 文件：{}  ({})\n".format(path, "存在" if os.path.isfile(path) else "不存在"))
        sys.stdout.write("[CTXKIT/map] 功能：{}  （会话开启直接注入地图全文）\n".format(
            "开" if feats.get("map", False) else "关"))
        for name, i, end in note_sections(open(note_path(cfg, cwd), encoding="utf-8").read().splitlines()) \
                if os.path.isfile(note_path(cfg, cwd)) else []:
            sys.stdout.write("[CTXKIT/map] notebook 章节：## {}  ({} 条)\n".format(
                name, sum(1 for _ in range(i + 1, end))))
    return 0


def cmd_hook(cfg, profile, event_default="PostToolUse"):
    """上下文预算闸 + 支持替换输出的 CLI 自动句柄化。"""
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    cwd = data.get("cwd", "")
    if not cfg.get("enabled", True) or not scope_ok(cfg, cwd):
        return 0
    event = data.get("hook_event_name") or event_default
    sid = data.get("session_id") or "unknown"
    feats = cfg.get("features", {})
    limits = cfg.get("limits", {})
    auto = feats.get("autoNote", True)
    thread = resolve_thread(cfg, cwd, sid)

    # 1) SessionStart：会话开启时直接读地图文件注入（只受 map 开关控制，不经 notebook 副本）
    if event == "SessionStart":
        pub = ""
        if feats.get("map", False):
            pub = map_public_text(cfg, cwd)
        inject = hook_inject(cfg, cwd, thread, sid, mode="start") if auto else ""
        combined = "\n\n".join(x for x in (pub, inject) if x)
        if combined:
            emit_hook(profile, event, advisory=combined)
        return 0

    # 2) UserPromptSubmit：每轮注入 ledger 里未投递过的增量（不重复灌）
    if event == "UserPromptSubmit" and auto:
        inject = hook_inject(cfg, cwd, thread, sid, mode="prompt")
        if inject:
            emit_hook(profile, event, advisory=inject)
        return 0

    # 2b) Stop：先提炼笔记本（refine），再沉淀地图（map）；同一轮只 block 一次，被 block 后不再拦
    if event == "Stop" and not data.get("stop_hook_active", False):
        msg = refine_stop_hook(cfg, cwd, thread, sid)
        if not msg and feats.get("map", False):
            msg = map_stop_hook(cfg, cwd, thread, sid)
        if msg:
            emit_hook(profile, event, reason=msg)
        return 0

    # 3) 预算闸：每会话只干预一次（仅 PostToolUse，与工具动作同点位）
    if event == "PostToolUse" and feats.get("budget", True):
        tp = data.get("transcript_path", "")
        if tp and os.path.isfile(tp):
            size = os.path.getsize(tp)
            budget = int(limits["budgetBytes"])
            if size > budget:
                flag_dir = expand(cfg.get("flagDir", "~/.ctxkit/flags"))
                ensure_dir(flag_dir)
                flag = os.path.join(flag_dir, "ctxkit-budget-{}-{}.flag".format(profile, sid))
                if not os.path.exists(flag):
                    with open(flag, "w") as f:
                        f.write(str(size))
                    msg = cfg["budgetMessage"].format(kb=size // 1024, budget_kb=budget // 1024)
                    emit_hook(profile, event, reason=msg)
                    return 0

    # 4) PostToolUse：自动把工具动作记进 notebook（读写全自动的核心）
    if event == "PostToolUse" and auto:
        hook_auto_record(cfg, cwd, thread,
                         data.get("tool_name", ""), data.get("tool_input", {}),
                         data.get("tool_response"))

    # 5) 输出替换（仅 CodeBuddy 支持 shell hook 契约里的 updatedToolOutput）
    if profile == "codebuddy" and event == "PostToolUse" and feats.get("handle", True):
        text = extract_tool_text(data.get("tool_response"))
        cap = int(limits["observationMaxChars"])
        if len(text) > cap:
            replaced = stash_text(cfg, text)
            emit_hook(profile, event, updated=replaced)
    return 0


def emit_hook(profile, event, reason=None, updated=None, advisory=None):
    """按 CLI 契约输出 hook JSON。"""
    out = {}
    if profile == "claude":
        if reason:
            out = {"decision": "block", "reason": reason}
        elif advisory:
            out = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": advisory}}
    elif profile == "codebuddy":
        hso = {"hookEventName": event}
        if updated:
            hso["updatedToolOutput"] = updated
        if reason or advisory:
            hso["additionalContext"] = reason or advisory
        out = {"hookSpecificOutput": hso}
    elif profile == "codex":
        out = {"systemMessage": reason or advisory or updated or ""}
        if not out["systemMessage"]:
            out = {}
    if out:
        print(json.dumps(out, ensure_ascii=False))


def cmd_status(cfg):
    limits = cfg["limits"]
    print("config     : {}".format(cfg.get("_path")))
    print("enabled    : {}".format(cfg.get("enabled")))
    print("scope      : {}  (空=所有目录)".format(cfg.get("scope") or ""))
    print("features   : {}".format(", ".join("{}={}".format(k, v) for k, v in cfg.get("features", {}).items())))
    print("limits     : obs={}B peek={}B preview={}lines budget={}KB inject={}条/{}B".format(
        limits["observationMaxChars"], limits["peekMaxChars"], limits["previewLines"],
        limits["budgetBytes"] // 1024, limits["injectMaxEntries"], limits["injectMaxChars"]))
    print("store      : {}".format(expand(cfg["store"])))
    ledger = load_ledger(cfg)
    print("observations: {}   peeked: {}   delivered-threads: {}   auto-recorded: {}".format(
        len(ledger["observations"]), len(ledger["peeked"]),
        len(ledger["delivered"]), len(ledger["autoRecorded"])))
    print("notebook   : {}   threadFile: {}".format(cfg.get("notebook"), cfg.get("threadFile")))


def cmd_init(path, force):
    if os.path.exists(path) and not force:
        print("已存在：{}（--force 覆盖）".format(path))
        return 0
    ensure_dir(os.path.dirname(path) or ".")
    payload = {k: v for k, v in DEFAULTS.items()}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print("已生成：{}".format(path))
    return 0


def main():
    ap = argparse.ArgumentParser(prog="ctxkit", description="上下文治理工具包")
    ap.add_argument("--config", help="配置文件路径")
    sub = ap.add_subparsers(dest="cmd")

    p_wrap = sub.add_parser("wrap", help="包装命令：大输出落盘回句柄")
    p_wrap.add_argument("argv", nargs=argparse.REMAINDER)

    p_peek = sub.add_parser("peek", help="取回句柄内容")
    p_peek.add_argument("handle")
    p_peek.add_argument("--lines", help="行段 A:B，如 1:80")
    p_peek.add_argument("--grep", help="按关键词过滤")

    sub.add_parser("stash", help="stdin 文本→句柄化（供 opencode 插件桥接）")

    p_note = sub.add_parser("note", help="notebook.md 增/查/清（清空前自动备份）")
    p_note.add_argument("--section", help="章节名（追加时用）")
    p_note.add_argument("--add", help="条目：主题|文件|行号|一句话")
    p_note.add_argument("--file", help="自定义笔记文件名")
    p_note.add_argument("--list", action="store_true", help="列出所有章节与条目数")
    p_note.add_argument("--show", metavar="NAME", help="显示某章节内容")
    p_note.add_argument("--last", metavar="N", help="配合 --show：只读最后 N 条（防整章读爆）")
    p_note.add_argument("--clear", action="store_true", help="清空整个 notebook（保留空文件）")
    p_note.add_argument("--clear-section", metavar="NAME", help="清空某章节条目（保留标题）")
    p_note.add_argument("--no-backup", action="store_true", help="清空时不备份（默认会备份）")

    p_thread = sub.add_parser("thread", help="显示/生成/设置会话链 ID（notebook 分区）")
    p_thread.add_argument("id", nargs="?", help="手动设置 ID；省略则显示当前")
    p_thread.add_argument("--new", action="store_true", help="自动生成 ID 并写入项目根")
    p_thread.add_argument("--prefix", default="t", help="--new 的 ID 前缀（默认 t）")
    p_thread.add_argument("--force", action="store_true", help="--new 时允许覆盖已有 ID")

    p_config = sub.add_parser("config", help="查看/设置开关与上限（斜杠命令底座）")
    p_config.add_argument("action", nargs="?", default="list",
                          choices=["list", "get", "set", "toggle", "which"])
    p_config.add_argument("key", nargs="?", help="开关/上限名，支持别名如 handle/budget/note")
    p_config.add_argument("value", nargs="?", help="set 时的新值")

    p_map = sub.add_parser("map", help="项目地图：init/sync/facts/merged/status（依赖 note）")
    p_map.add_argument("action", nargs="?", default="status",
                       choices=["status", "init", "sync", "facts", "merged"])
    p_map.add_argument("--thread", help="章节/thread（facts、merged、init 用；省略=当前）")

    p_hook = sub.add_parser("hook", help="上下文预算闸 + notebook 自动读写（供 CLI hook 调用）")
    p_hook.add_argument("--profile", choices=["claude", "codebuddy", "codex"], default="claude")
    p_hook.add_argument("--event", default="PostToolUse")

    sub.add_parser("status", help="查看生效配置与状态")

    p_init = sub.add_parser("init", help="生成默认配置")
    p_init.add_argument("--force", action="store_true")
    p_init.add_argument("--path", default=DEFAULT_CONFIG_PATH)

    args = ap.parse_args()
    cfg = load_config(args.config)

    if args.cmd == "wrap":
        return cmd_wrap(cfg, args.argv)
    if args.cmd == "stash":
        return cmd_stash(cfg)
    if args.cmd == "peek":
        return cmd_peek(cfg, args.handle, args.lines, args.grep)
    if args.cmd == "note":
        return cmd_note(cfg, os.getcwd(), section=args.section, add=args.add, file=args.file,
                        list_mode=args.list, show_section=args.show, clear_all=args.clear,
                        clear_section=args.clear_section, no_backup=args.no_backup, last=args.last)
    if args.cmd == "thread":
        return cmd_thread(cfg, os.getcwd(), args.id, new=args.new,
                          prefix=args.prefix, force=args.force)
    if args.cmd == "config":
        return cmd_config(cfg, args.action, args.key, args.value)
    if args.cmd == "map":
        return cmd_map(cfg, os.getcwd(), args.action, args.thread)
    if args.cmd == "hook":
        return cmd_hook(cfg, args.profile, args.event)
    if args.cmd == "status":
        cmd_status(cfg)
        return 0
    if args.cmd == "init":
        return cmd_init(expand(args.path), args.force)
    ap.print_help()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        # fail-open：任何异常不阻塞
        sys.stderr.write("[ctxkit] 静默放行：{}\n".format(e))
        sys.exit(0)
