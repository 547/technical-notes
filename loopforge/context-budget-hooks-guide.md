# 上下文预算闸：四种 CLI 配置指南（2026-12-12）

## 0. 核心逻辑通用，输出契约不通用

三个可复用文件（本目录）：

| 文件 | 用途 |
|---|---|
| `context-budget-hook.py` | shell hook 版，支持 `--profile claude\|codebuddy\|codex` 切输出契约 |
| `context-budget-opencode-plugin.js` | opencode 插件版（opencode 无 shell hook） |
| 本文档 | 四种 CLI 的配置与差异 |

**通用的部分**：量会话 transcript 大小 → 超阈值 → 每会话一次性注入收尾指令 → 异常静默放行（fail-open）。
**不通用的部分**：各 CLI 把指令送回模型的 JSON 契约不同，脚本用 `--profile` 切换：

| CLI | 配置文件 | 事件 | 送回模型的契约 | 需要审核 |
|---|---|---|---|---|
| Claude Code | `~/.claude/settings.json` | PostToolUse | `{"decision":"block","reason":MSG}` | 否 |
| CodeBuddy | `~/.codebuddy/settings.json` | PostToolUse | `{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":MSG}}` | 是（`/hooks` 面板信任） |
| Codex | `~/.codex/hooks.json` | PostToolUse | `{"systemMessage":MSG}` | 是（`/hooks` 面板信任，或 `--dangerously-bypass-hook-trust`） |
| opencode | `~/.config/opencode/plugins/*.js` | `tool.execute.after` 插件 | 改 `output.output` 追加指令 | 否 |

关键坑：**CodeBuddy 的 PostToolUse 里 `decision:"block"` 已废弃**（工具已执行无法阻止）——必须走 `additionalContext` 才会传给 Agent，`systemMessage` 只显示给用户。
**Codex 的 PostToolUse 未明确支持 `additionalContext`**——用 `systemMessage`，它会在下一个安全点/模型请求送达；Codex 的 `transcript_path` 可能为 null，脚本 fail-open。

通用参数（三种 shell hook 共用）：

```
--threshold N       # 字节阈值，默认 614400（600KB）；或环境变量 CONTEXT_BUDGET_BYTES
--scope STR         # cwd 必须含此串才生效；LoopForge runner 用 .agentflow-runner/runs
--message TMPL      # 收尾指令模板，支持 {kb}/{budget_kb} 占位；非 LoopForge 场景建议覆盖成通用版
--flag-dir DIR      # 一次性 flag 目录，默认 /tmp
```

## 1. Claude Code（当前已实施）

配置 `~/.claude/settings.json`：

```json
{
  "hooks": {
    "PostToolUse": [{
      "matcher": "*",
      "hooks": [{
        "type": "command",
        "command": "python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/context-budget-hook.py --profile claude --scope .agentflow-runner/runs",
        "timeout": 10
      }]
    }]
  }
}
```

当前线上装的是旧路径 `~/.claude/hooks/context-budget.py`（硬编码 claude profile），功能等价；切到本脚本可获得统一参数。改完即生效（新会话读取），无需重启 Runner。

## 2. CodeBuddy Code（v1.16.0+）

在 `~/.codebuddy/settings.json` 加：

```json
{
  "hooks": {
    "PostToolUse": [{
      "matcher": "*",
      "hooks": [{
        "type": "command",
        "command": "python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/context-budget-hook.py --profile codebuddy --scope .agentflow-runner/runs",
        "timeout": 10
      }]
    }]
  }
}
```

首次需要 `/hooks` 面板审核信任（外部改动的安全闸门）。注意 CodeBuddy 还独有 `hookSpecificOutput.updatedToolOutput`（可整体替换工具输出，用来压缩超长日志），本场景不需要。

## 3. Codex

在 `~/.codex/hooks.json` 加（也可写进 `~/.codex/config.toml` 的 `[[hooks.PostToolUse]]`）：

```json
{
  "hooks": {
    "PostToolUse": [{
      "matcher": "*",
      "hooks": [{
        "type": "command",
        "command": "python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/context-budget-hook.py --profile codex --scope .agentflow-runner/runs",
        "timeout": 10
      }]
    }]
  }
}
```

首次 `/hooks` 面板信任（或一次性 `--dangerously-bypass-hook-trust`）。两个限制：①Codex 的 PostToolUse 主要覆盖 Bash/apply_patch/MCP，不覆盖 WebSearch 等托管工具，是护栏不是完整边界；②`transcript_path` 可能为 null，脚本此时放行。

## 4. opencode

复制 `context-budget-opencode-plugin.js` 到 `~/.config/opencode/plugins/context-budget.js`（全局）或 `<项目>/.opencode/plugins/`（项目级）。无需配置文件，启动自动加载。

插件用 `client.session.messages({path:{id}})` 汇总消息字节数估算上下文，超阈值后在 `tool.execute.after` 里往 `output.output` 追加收尾指令。每进程内 `fired` Set 保证每会话只干预一次（进程重启后重置）。

## 5. 验证方法（无需真跑 agent）

```bash
# 触发场景：造一个超阈值的假 transcript，喂给 hook
python3 - <<'EOF'
import json, os, tempfile, subprocess
f = tempfile.NamedTemporaryFile(delete=False, suffix='.jsonl')
f.write(b'x' * 700000); f.close()
for profile in ['claude', 'codebuddy', 'codex']:
    inp = json.dumps({'cwd':'/x/.agentflow-runner/runs/run-1/workspace',
                      'transcript_path': f.name, 'session_id':'verify-'+profile})
    r = subprocess.run(['python3', '/Users/momo/Documents/work/codes/technical-notes/loopforge/context-budget-hook.py',
                        '--profile', profile, '--scope', '.agentflow-runner/runs'],
                       input=inp, capture_output=True, text=True)
    print(profile, '->', r.stdout.strip()[:100])
os.unlink(f.name)
EOF
```

期望：三种 profile 各输出自己的契约 JSON，且无重复的 flag 时才有输出（同 session_id 第二次为空）。

## 6. 分层防线与适用前提

```
600KB  hook 软闸（本方案）→ 模型知情、优雅收尾、状态零丢失
 1MB   网关 413 硬兜底      → hook 失效/模型不理会时硬切
~800KB 上游窗口溢出         → 无压缩路径的自然保险
       三层最终都走同一条路：执行器失败 → loop-retro 重试 → attempt+1 新会话 → notebook.md 续作
```

**前提**：收尾指令里的「不提交门禁 → 触发重试 → 从 notebook.md 续作」只对 LoopForge runner 会话成立。其他场景用 `--message "上下文将满，立即把进度写入项目约定文件并收尾。"` 覆盖成通用版。
