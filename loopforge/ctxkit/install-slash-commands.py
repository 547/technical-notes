#!/usr/bin/env python3
"""把 ctxkit 斜杠命令安装到四个 CLI 的命令目录（零依赖，可重复运行）。

四个功能开关 + 上下文上限 + thread + notebook，全部通过 /ctxkit-* 斜杠命令控制。
每个命令用 !`...` 语法在加载时真实执行 ctxkit.py（四端都支持该语法）。

用法：
  python3 install-slash-commands.py            # 安装到检测到的 CLI 目录
  python3 install-slash-commands.py --uninstall  # 卸载
  python3 install-slash-commands.py --dry-run    # 只看会写什么

安装目录（个人全局级）：
  Claude Code : ~/.claude/commands/
  CodeBuddy   : ~/.codebuddy/commands/
  opencode    : ~/.config/opencode/commands/
  Codex       : ~/.codex/prompts/   （Codex prompt 不执行 shell，只能提示模型跑命令，故仅装说明命令）
"""
import argparse
import os
import sys

HOME = os.path.expanduser("~")
# 用稳定的用户目录路径，不用 abspath(__file__)——后者在软链工作区会解析到外置卷真实路径，拔盘即失效。
CT = os.path.join(HOME, "Documents", "work", "codes", "technical-notes",
                  "loopforge", "ctxkit", "ctxkit.py")
LOCAL_CFG = os.path.join(HOME, ".ctxkit", "config.local.json")

# 可覆盖：命令行 --ctxkit-path / --config-path
CT_OVERRIDE = None
CFG_OVERRIDE = None

# 命令定义：name -> (description, argument-hint, 命令模板)
# 模板里 {CT} {CFG} 会被替换成绝对路径；$ARGUMENTS 由 CLI 在调用时展开。
COMMANDS = {
    "ctxkit-status": (
        "查看 ctxkit 功能开关(句柄化/去重/上限/notebook/语义提炼/地图)与所有上限当前值",
        "",
        "python3 {CT} --config {CFG} config",
    ),
    "ctxkit-switch": (
        "切换本地 CLI 功能开关。用法 /ctxkit-switch <handle|dedup|budget|note|autoNote|refine|map|enabled> <on|off>",
        "<功能名> <on|off>",
        "python3 {CT} --config {CFG} config set $ARGUMENTS",
    ),
    "ctxkit-limit": (
        "设置上下文上限(KB)。/ctxkit-limit 600 = 600KB；不带参数显示当前值",
        "[KB]",
        'python3 {CT} --config {CFG} config set budgetbytes "$ARGUMENTS"',
    ),
    "ctxkit-thread": (
        "会话链 ID。/ctxkit-thread 查看；/ctxkit-thread --new [--prefix 名] 生成新 ID(断点续作分区键)",
        "[--new] [--prefix 名称]",
        "python3 {CT} --config {CFG} thread $ARGUMENTS",
    ),
    "ctxkit-note": (
        "列出 notebook 分区(章节/条目数)",
        "",
        "python3 {CT} --config {CFG} note --list",
    ),
    "ctxkit-note-show": (
        "查看某章节笔记，只读最后 20 条。用法 /ctxkit-note-show <thread ID 或章节名>",
        "<章节名>",
        'python3 {CT} --config {CFG} note --show "$ARGUMENTS" --last 20',
    ),
    "ctxkit-map": (
        "项目地图维护。init 首建/facts 看提炼素材/merged 标记已沉淀/status 状态（会话开启自动读地图注入）",
        "[init|facts|merged|status]",
        "python3 {CT} --config {CFG} map $ARGUMENTS",
    ),
    "ctxkit-map-on": (
        "开启项目地图功能（Stop 收尾时提示模型从 notebook 提炼到地图，依赖 note）",
        "",
        "python3 {CT} --config {CFG} config set map on",
    ),
    "ctxkit-map-off": (
        "关闭项目地图功能",
        "",
        "python3 {CT} --config {CFG} config set map off",
    ),
    "ctxkit-map-path": (
        "指定地图文件路径（相对项目根或绝对路径）。项目已有地图文件时指过去即可。"
        "用法 /ctxkit-map-path docs/ARCHITECTURE.md",
        "<路径>",
        'python3 {CT} --config {CFG} config set mapfile "$ARGUMENTS"',
    ),
}

# 各 CLI 的命令目录 + frontmatter 前缀风格
TARGETS = {
    "claude": {
        "dir": os.path.join(HOME, ".claude", "commands"),
        "shell_prefix": "!",               # Claude: !`cmd` 内联
        "bash_perm": "Bash",
        "wrap": lambda cmd: "!`{}`".format(cmd),
        "frontmatter": True,
    },
    "codebuddy": {
        "dir": os.path.join(HOME, ".codebuddy", "commands"),
        "bash_perm": "Bash(python3:*)",
        "wrap": lambda cmd: "!`{}`".format(cmd),
        "frontmatter": True,
    },
    "opencode": {
        "dir": os.path.join(HOME, ".config", "opencode", "commands"),
        "bash_perm": None,                 # opencode shell 块不进权限流，无需 allowed-tools
        "wrap": lambda cmd: "!`{}`".format(cmd),
        "frontmatter": True,
    },
}


def render(name, spec, target):
    desc, hint, template = spec
    cmd = template.replace("{CT}", CT).replace("{CFG}", LOCAL_CFG)
    lines = ["---", "description: {}".format(desc)]
    if hint:
        lines.append("argument-hint: {}".format(hint))
    if target["bash_perm"]:
        lines.append("allowed-tools: {}".format(target["bash_perm"]))
    lines.append("---")
    lines.append(target["wrap"](cmd))
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", choices=list(TARGETS.keys()), help="只装某一个 CLI")
    ap.add_argument("--ctxkit-path", help="覆盖 ctxkit.py 绝对路径（默认 ~/Documents/work/.../ctxkit.py）")
    ap.add_argument("--config-path", help="覆盖本地配置绝对路径（默认 ~/.ctxkit/config.local.json）")
    args = ap.parse_args()

    global CT, LOCAL_CFG
    if args.ctxkit_path:
        CT = args.ctxkit_path
    if args.config_path:
        LOCAL_CFG = args.config_path

    targets = {k: v for k, v in TARGETS.items() if not args.only or args.only == k}
    changed = []
    for cli, tgt in targets.items():
        d = tgt["dir"]
        if not args.uninstall:
            if not args.dry_run:
                os.makedirs(d, exist_ok=True)
        for name, spec in COMMANDS.items():
            path = os.path.join(d, name + ".md")
            if args.uninstall:
                if os.path.isfile(path) and not args.dry_run:
                    os.remove(path)
                    changed.append("removed " + path)
                continue
            content = render(name, spec, tgt)
            if args.dry_run:
                changed.append("would write " + path)
                continue
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            changed.append("wrote " + path)

    for line in changed:
        print("[slash] " + line)
    if not args.dry_run and not args.uninstall:
        print("\n可用命令（四端一致）：")
        for name in COMMANDS:
            print("  /" + name)
        print("\n注意：Codex 的 prompt 不执行 shell，需在对话里手动让模型跑 "
              "`python3 {} --config {} ...`；其余三端直接 /ctxkit-* 即可真实执行。".format(CT, LOCAL_CFG))
    return 0


if __name__ == "__main__":
    sys.exit(main())
