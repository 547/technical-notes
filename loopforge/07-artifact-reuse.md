# 产物复用检查：重跑时避免重复劳作

## 2026-12-08 最终方案：一条规则 + 30 个角色绑定

**主旨：产物没问题就复用，有问题就不复用。** 人工明确要求重新生成产物是「有问题/有新指令」的一种，必须完整重做，不得复用。

### 为什么用规则而不是 hook / prompt 副本

- 平台会把绑定的 rules 注入角色提示的 `## Rules` 段；12-04 试跑日志里 agent 直接引用过规则内容（`single-source-of-truth violation per project rules`），证明注入确实生效。
- 规则是**单一来源**：改一处即对所有绑定角色生效；之前 30 份 prompt 副本是复制粘贴，改一次要动 30 行且容易漏。
- 源码里角色确实支持 `hooks`（`AgentDefinition.Hooks`，SessionStart/UserPromptSubmit/PreToolUse/PostToolUse/Stop），但 hook 要在 30 个角色 payload 里各写一段脚本，运维和排障成本远高于规则；而且这条是行为约束、不是工具调用拦截，规则足够。
- 平台没有「产物已存在就自动跳过节点」的机制：`SkipReason` 来自工作流条件路由，与产物无关；产物存在时平台只做物化输入、契约校验、归档发布。重跑节点就是重新执行，所以只能在 prompt 层引导。

### 落库内容

新建规则 `COMMON-ARTIFACT-REUSE`（priority 115，global/shared=true），正文核心：

1. **产物没问题就复用**：产物存在、完整、满足交付定义与门禁，且 `{{feedback}}` 与 `{{humanContext}}` 都为空 → 只做必要核对，通过后 `submit_gate_result(pass)`，不重新调研/生成/重写。
2. **产物有问题或有新指令就不复用**：`{{feedback}}` 或 `{{humanContext}}` 非空、产物缺失/不完整/门禁不过、review/test/ac-coverage 打回、人工验收驳回 → 一律不得拿旧产物交差，按反馈定向修复；反馈指出产物本身不可用则完整重做。
3. **人工明确要求重新生成就必须重新生成**：出现「重新生成 / 重新设计 / 重写 / 重做 / 从头来 / regenerate / redo」→ 以人工要求为准，忽略任务书默认的「仅修复失败项」策略，丢弃旧产物完整重做，不得复用也不得只做局部修补。
4. **不改变 rework 路由**：review/test/ac-coverage 自动打回仍按 `rejectTo=implement` 走，`maxReworks` 与人工验收最终决定权不变。

30 个角色在 `payload.rules` 数组末尾追加 `COMMON-ARTIFACT-REUSE`，同时把 11:49 追加到 `payload.prompt` 末尾的旧副本完整删除（恢复成 `artifact-reuse-2026-12-08/before-*.txt` 原文）。`baseline-align-resolver` 不在工作流中、无产物契约，未绑定。

### 与 rework / 人工打回的相容性（已按源码核对）

| 场景 | feedback / humanContext | 规则判据 | 与 rework 配置的关系 |
|---|---|---|---|
| 手动重跑，无新指令 | 都为空 | 产物合格 → 复用后 pass | 不触发打回，无冲突 |
| review/test/ac-coverage 自动打回 | feedback 非空 | 不复用 → 按报告定向修复 | 正是 `retryStrategy=targeted_fix`，语义一致 |
| 人工验收驳回，要求改几处 | 都非空 | 不复用 → 按验收意见定向修复 | `Engine.Reject` 写入 Feedback + human-context.md，任务书固定 targeted_fix，一致 |
| 人工明确要求重新生成产物 | humanContext（或 feedback）非空且含重做措辞 | 不复用 → 完整重做本节点 | 覆盖默认 targeted_fix 文案，不改路由、不改 maxReworks |

源码依据：

- `internal/engine/prompt.go` 的 `compileTaskPrompt()`：`- 策略：%s` 由 `node.RetryStrategy` 映射成文案，默认 `targeted_fix`（「仅修复失败项」），**只是 prompt 文本，不是硬约束**。
- 同文件 `applyPromptPlaceholders()`：当 `run.HumanContext` 非空时，把「## 人工补充上下文……请优先采信并据此行动」追加到**整段 prompt 末尾**，位置在任务书的策略行之后。因此人工重做要求能压过默认定向修复文案。
- `internal/engine/run_ops.go` 的 `Engine.Reject`：验收意见写入目标节点 `Feedback`，人工上下文落 `human-context.md` 并注入 `{{humanContext}}`；重跑范围 `target + descendants`，与规则无关。

### 覆盖范围

| 类别 | 角色 | 数量 |
|---|---|---|
| 交付 LOOP（common/flutter/flutter-pin） | clarify/design/implement/review/test/mr/deliver/ac-coverage | 15 |
| 缺陷修复 LOOP（通用 / pin 专用） | clarify/design/implement/review/test/mr/deliver | 14 |
| 共享 | ac-coverage | 1（含在上表） |

共 30 个角色（31 个角色中除 `baseline-align-resolver`）。

### 产物与校验

- 目录：`loopforge-backup/artifact-reuse-rule-2026-12-08/`
- `rule.json`：规则正文；`before-<id>.json` / `after-<id>.json`：30 个角色完整 payload 快照；`generate.py`：可重复生成
- `apply.sql` / `rollback.sql`：规则 INSERT + 30 条版本保护 UPDATE；回滚先恢复 payload 再删规则
- 回读校验：规则正文/优先级/global 一致；30/30 角色规则已绑定、旧 prompt 副本已清除、版本递增、payload 与预期一致（仅 `updatedAt` 按写入时间变化）

### 历史：2026-12-08 上午的第一版（已被规则版取代）

第一版是给 30 个角色 `payload.prompt` 末尾各追加一段「产物复用检查」条款。需求来源是 `run-1796630782416680565` 的 design 节点：16:56 已写出合格 `design.md`，17:07 手动重跑后新 attempt 看不到产物已存在，重新调研 30+ 分钟。

那一版验证了机制可行，但暴露两个问题：副本散落在 30 份 prompt 里、缺少「人工明确要求重新生成」的显式出口。最终改成规则版，并由 `artifact-reuse-2026-12-08/rollback.sql` 保留第一版回滚路径。

### 运维教训（沿用）

双层 SSH + base64 通道会间歇超时；`apply.sql` 的输出不能作为成功依据。落库后必须**独立重连按字段回读**。另外 `TO_BASE64()` 默认每 76 字符插换行，导出长 payload 要用 `REPLACE(TO_BASE64(...),CHAR(10),'')`，否则解析会失败。
