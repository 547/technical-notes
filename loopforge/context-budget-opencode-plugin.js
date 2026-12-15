// 上下文预算闸 —— opencode 插件版（opencode 无 shell hook，只有 JS/TS 插件）。
// 放到 ~/.config/opencode/plugins/context-budget.js（全局）或 <项目>/.opencode/plugins/（项目级）。
//
// 与其他 CLI 的差异：opencode 插件拿不到 transcript_path 字段，改用 SDK 的
// client.session.messages({path:{id}}) 汇总消息文本字节数来估算上下文大小。
// 超限后通过 tool.execute.after 修改 output.output，把收尾指令追加到工具返回给模型的文本里。

const THRESHOLD = 600 * 1024 // 600KB，可自行调整
const WRAPUP = `上下文预算已到上限（会话消息约 {kb}KB > 预算 {budget_kb}KB）：立即停止常规工作并收尾，不要再开始新的任务步骤。执行：1) 把当前批次的事实与进度以「主题|文件|行号|一句话」追加进 notebook.md 自己章节；2) 任务未完成——不提交门禁结果，直接结束会话（门禁缺失会触发平台重试，下一会话按续作规则从 notebook.md 最后一条记录接上，不会重做）；3) 任务确已完成——正常提交收尾。`

export const ContextBudgetPlugin = async ({ client }) => {
  const fired = new Set() // 每会话只干预一次
  return {
    "tool.execute.after": async (input, output) => {
      const sid = input.sessionID
      if (!sid || fired.has(sid)) return
      try {
        const msgs = await client.session.messages({ path: { id: sid } })
        const bytes = JSON.stringify(msgs.data ?? msgs).length
        if (bytes <= THRESHOLD) return
        fired.add(sid)
        const kb = Math.round(bytes / 1024)
        const msg = WRAPUP.replace("{kb}", String(kb)).replace("{budget_kb}", String(Math.round(THRESHOLD / 1024)))
        output.output = (output.output || "") + "\n\n[CONTEXT BUDGET] " + msg
      } catch (e) {
        // fail-open：读取消息失败时不阻塞工作
      }
    },
  }
}
