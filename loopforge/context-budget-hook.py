#!/usr/bin/env python3
"""上下文预算闸 —— 通用 CLI 版（Claude Code / CodeBuddy / Codex）。

核心逻辑通用：量会话 transcript 大小 → 超阈值 → 一次性注入「优雅收尾」指令。
差异在输出契约，用 --profile 切换：
  claude     : {"decision":"block","reason":MSG}   （reason 反馈给模型）
  codebuddy  : {"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":MSG}}
               —— CodeBuddy 的 PostToolUse 里 decision:block 已废弃，必须走 additionalContext
  codex      : {"systemMessage":MSG}
               —— Codex PostToolUse 未明确支持 additionalContext，systemMessage 会在下一个模型请求送达

opencode 没有 shell hook，请用同目录的 context-budget-opencode-plugin.js。

stdin（各 CLI 公共字段）：session_id / transcript_path / cwd / hook_event_name
任何异常静默放行（fail-open），不阻塞工作。
"""
import argparse
import json
import os
import sys

# 默认收尾指令（LoopForge runner 场景）。其他场景用 --message / CONTEXT_BUDGET_MESSAGE 覆盖。
DEFAULT_MESSAGE = (
    "上下文预算已到上限（会话记录 {kb}KB > 预算 {budget_kb}KB）：立即停止常规工作并收尾，"
    "不要再开始新的任务步骤。执行：1) 把当前批次的事实与进度以「主题|文件|行号|一句话」"
    "追加进 notebook.md 自己章节；2) 任务未完成——不提交门禁结果，直接结束会话"
    "（门禁缺失会触发平台重试，下一会话按续作规则从 notebook.md 最后一条记录接上，不会重做）；"
    "3) 任务确已完成——正常提交收尾。"
)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", choices=["claude", "codebuddy", "codex"], default="claude")
    ap.add_argument("--threshold", type=int,
                    default=int(os.environ.get("CONTEXT_BUDGET_BYTES", 614400)))
    ap.add_argument("--scope", default=os.environ.get("CONTEXT_BUDGET_SCOPE", ""),
                    help="cwd 必须含此串才生效；默认空=所有目录生效")
    ap.add_argument("--message", default=os.environ.get("CONTEXT_BUDGET_MESSAGE", DEFAULT_MESSAGE),
                    help="收尾指令模板，支持 {kb}/{budget_kb} 占位")
    ap.add_argument("--flag-dir", default="/tmp", help="一次性 flag 目录")
    args = ap.parse_args()

    data = json.load(sys.stdin)
    cwd = data.get("cwd", "")
    if args.scope and args.scope not in cwd:
        return
    tp = data.get("transcript_path", "")
    if not tp or not os.path.isfile(tp):
        return  # Codex 的 transcript_path 可能为 null，fail-open
    size = os.path.getsize(tp)
    if size <= args.threshold:
        return
    sid = data.get("session_id") or "unknown"
    flag = os.path.join(args.flag_dir, "ctx-budget-{}-{}.flag".format(args.profile, sid))
    if os.path.exists(flag):
        return  # 每会话只干预一次
    with open(flag, "w") as f:
        f.write(str(size))
    msg = args.message.format(kb=size // 1024, budget_kb=args.threshold // 1024)

    if args.profile == "claude":
        out = {"decision": "block", "reason": msg}
    elif args.profile == "codebuddy":
        out = {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}
    else:  # codex
        out = {"systemMessage": msg}
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
