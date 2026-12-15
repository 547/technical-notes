// ctxkit —— opencode 插件适配层（opencode 无 shell hook，只有 JS/TS 插件）。
// 放到 ~/.config/opencode/plugins/ctxkit.js（全局）或 <项目>/.opencode/plugins/（项目级）。
//
// 复用核心：大输出句柄化调用 python3 ctxkit.py stash（stdin 进→替换文本出），
// 去重账本/落盘/上限与 shell hook 完全共用一份，JS 不重复实现。
// 预算闸沿用 SDK 的 client.session.messages 估算大小，超阈值往 output.output 追加收尾指令。

import { spawnSync } from "node:child_process"

const CTXKIT = process.env.CTXKIT_PY ||
  "/Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py"
const CONFIG = process.env.CTXKIT_CONFIG || ""
const BUDGET_BYTES = Number(process.env.CTXKIT_BUDGET_BYTES || 614400)
const SCOPE = process.env.CTXKIT_SCOPE || "" // 空=所有目录；runner 填 .agentflow-runner/runs
const WRAPUP = `上下文预算已到上限（会话消息约 {kb}KB > 预算 {budget_kb}KB）：立即停止常规工作并收尾，不要再开始新的任务步骤。执行：1) 把当前批次的事实与进度以「主题|文件|行号|一句话」追加进 notebook.md 自己章节；2) 任务未完成——不提交门禁结果，直接结束会话（门禁缺失会触发平台重试，下一会话按续作规则从 notebook.md 最后一条记录接上，不会重做）；3) 任务确已完成——正常提交收尾。`

function stash(text) {
  const args = [CTXKIT]
  if (CONFIG) args.push("--config", CONFIG)
  args.push("stash")
  const r = spawnSync("python3", args, { input: text, encoding: "utf8", timeout: 10000 })
  if (r.status === 0 && r.stdout) return r.stdout
  return text // fail-open
}

export const CtxkitPlugin = async ({ client, $ }) => {
  const fired = new Set() // 每会话预算干预一次
  return {
    "tool.execute.after": async (input, output) => {
      try {
        // 1) 句柄化：替换超大工具输出（opencode 支持改 output.output）
        if (typeof output.output === "string" && output.output.length > 20000) {
          output.output = stash(output.output)
        }
        // 2) 预算闸
        const sid = input.sessionID
        if (!sid || fired.has(sid)) return
        const msgs = await client.session.messages({ path: { id: sid } })
        const bytes = JSON.stringify(msgs.data ?? msgs).length
        if (bytes <= BUDGET_BYTES) return
        // scope 过滤（opencode 插件拿不到 cwd 时跳过限制，需靠环境变量约束）
        if (SCOPE) {
          const info = await client.session.get({ path: { id: sid } }).catch(() => null)
          const cwd = info?.data?.directory || ""
          if (cwd && !cwd.includes(SCOPE)) return
        }
        fired.add(sid)
        const kb = Math.round(bytes / 1024)
        const msg = WRAPUP.replace("{kb}", String(kb)).replace("{budget_kb}", String(Math.round(BUDGET_BYTES / 1024)))
        output.output = (output.output || "") + "\n\n[CTXKIT] " + msg
      } catch (e) {
        // fail-open：任何异常不阻塞工作
      }
    },
  }
}
