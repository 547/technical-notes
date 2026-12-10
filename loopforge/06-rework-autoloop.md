# 自动返工（rework）机制与配置

## 2026-12-08：全部自定义 LOOP 接入自动打回

### 需求与最终行为

独立评审/测试验证发现问题 → 自动打回 implement → implement **按报告只修不重做** → 自动回到评审/测试 → 通过后继续下游；人工验收只验收 agent 发现不了的问题（体验、业务合理性等）。

### 平台机制（源码确认，Tencent/LoopForge）

`submit_gate_result` 的 decision 枚举：`pass` / **`rework`** / `fail` / `human`。

| 决策 | 平台行为 |
|---|---|
| `rework` | 打回节点 `rejectTo` 指向的上游，**不消耗本节点 attempts**；要求节点配了 rejectTo，否则降级为 fail |
| `fail` | 节点终态失败，不打回 |
| `pass` | 正常流转 |
| `human` | 挂起等人工，`actionRequired` 必填 |

关键实现：

- `internal/engine/node_outcome.go`：`gateReworkReject()` 判定 rework 决策直接走返工；`node.RejectTo != ""` 是打回前提。
- `internal/engine/gate_submit.go`：`applyGateResult()` 把 rework 映射到 `"reject"`，并在 prompt 尾部**自动注入决策说明**——配了 rejectTo 就告诉模型可以选 rework 且平台会自动打回；没配就明确说 rework 不可用。
- `internal/engine/prompt.go`：`compileTaskPrompt()` 默认策略就是 `targeted_fix`（仅修复失败项），并注入 `{{feedback}}`（上一轮反馈）和 `{{rejectTo}}`。

**因此角色 prompt 不需要改**——平台根据节点配置自动注入全部必要引导。这是本次方案最干净的地方。

### 落库内容（5 个自定义 LOOP，13 个节点）

对 `review`、`test`、`ac-coverage` 三类 agent 节点设置：

```json
"rejectTo": "implement",
"retryStrategy": "targeted_fix",
"maxReworks": 2
```

| LOOP | 改动节点数 |
|---|---|
| `common-delivery` | 3（review/test/ac-coverage） |
| `flutter-delivery` | 3 |
| `flutter-pin-delivery` | 3 |
| `issue-fix-production` | 2（review/test，无 ac-coverage） |
| `flutter-pin-issue-fix` | 2 |

`welcome-workflow` 是平台内置示例，未改。`accept` 节点原有 `rejectTo: implement` 保持不变（人工驳回路）。

### 防死循环

`maxReworks: 2` 控制上游节点最多被返工 2 次。耗尽后平台不再打回，节点转 `waiting_approval` 等人工决策（批准=接受当前结果继续下游），见 `node_outcome.go` 的 `reworkBudget` 逻辑。

### 人工验收打回（accept.rejectTo）：按验收意见定向修复，不是重做

源码确认（`internal/engine/run_ops.go` 的 `Engine.Reject` + `internal/engine/prompt.go` + `internal/engine/human_context.go`）：

```go
if id == target {
    nr.ReworkCount++
    nr.Feedback = recordHumanContext(&r, req.NodeID, req.Reason, req.Context)
}
```

- 验收人填写的驳回理由（`Reason`）和补充上下文（`Context`）被合成一段，写入目标节点 `implement` 的 `Feedback`
- 同时人工上下文落盘为 `human-context.md` 产物，并注入 prompt 的 `{{humanContext}}`（"请优先采信并据此行动"）
- `compileTaskPrompt` 生成任务书时固定带 `- 策略：仅修复失败项`（targeted_fix 为默认）+ `- 上一轮反馈：{{feedback}}`，所以 implement 拿到的是**定向修复指令**，不是从头重做
- `Reject` 把 target（implement）及其所有下游节点（review/test/accept）重置为 `pending`，修完会自动重新走评审→验收
- 重跑范围固定为 `target + descendants`；`Reject` 本身不读 `retryStrategy` 决定范围，策略只作为 prompt 文案引导

注意：`accept` 节点当前**没有配 `maxReworks`**（5 个 LOOP 均无），源码里人工打回的 limits 检查是 `n.MaxReworks > 0` 才生效——即人工验收驳回**没有次数上限**。这与 agent 自动 rework（配了 maxReworks=2）不同，属预期：人工保留最终决定权，不应被自动次数锁死。

### 产物与回滚

- 目录：`loopforge-backup/rework-routing-2026-12-08/`
- `before-*.json`：5 个 LOOP 落库前完整 payload
- `after-*.json`：落库后预期 payload
- `apply.sql` / `rollback.sql`：带版本/修订并发保护的写入与回滚
- 校验：JSON_TABLE 按节点 id 精确回读，13/13 全部 `rejectTo=implement, retryStrategy=targeted_fix, maxReworks=2`

### 运维教训

双层 SSH + base64 通道（本地→oracle→docker mysql）会间歇超时；`apply.sql` 报错检测不可靠——第一次执行后 3 个节点实际未落库却被判成功。落库后**必须独立重连按字段回读校验**，不能信 apply 的退出回显。

### 与产物复用规则的关系（2026-12-08 补充）

`COMMON-ARTIFACT-REUSE` 规则与本机制相容：review/test/ac-coverage 打回时 feedback 非空 → 规则禁止复用 → implement 按报告定向修复，正是 `targeted_fix`。人工验收驳回同理。唯一例外是人工**明确要求重新生成产物**，规则要求完整重做并覆盖默认 targeted_fix 文案；这只改变本节点的工作方式，不改 `rejectTo`、`maxReworks` 或重跑范围。详见 `07-artifact-reuse.md`。


### gate（静态门禁）接入自动打回 + 测试基线化（2026-12-08 晚）

gate 原本 `rejectTo` 为空，失败直接 fail 整个 run，UI 只显示 `失败原因 Run: exit status 1`（平台对 script 节点失败的固定展示，详细输出在节点日志与 `gate-report.md`）。本次两项改造（3 个 Flutter LOOP：`flutter-delivery` / `flutter-pin-delivery` / `flutter-pin-issue-fix`）：

1. **gate 配 rework**：`rejectTo: "implement", retryStrategy: "targeted_fix", maxReworks: 2`。源码依据：`node_outcome.go` 的 `allowRejectOnFailure()` 对 script/command 节点在配了 rejectTo 时直接放行。打回 Reason 只有 exit status，但 implement 由 `COMMON-STATIC-GATE-RESPONSE` 规则指引先读 `gate-report.md` 获取明细。Reject 的重置范围是 `descendants(target) + target`（`run_ops.go`），所以 gate 打回 implement 后 review → test → gate → ac-coverage 全链重跑。
2. **测试基线化**：此前只有 analyze 有基线对比，`flutter test` 全量一票否决——实测该工程基线提交上就有 19 个存量测试失败（多 为 setUpAll 污染型），任何 run 都会被拦。现 `flutter-sdk-prep` 在代码改动前用 `flutter test --machine` 抓失败用例名单到 `test-baseline.txt`，gate 用同一协议跑当前全量，集合差只拦**新增失败**；存量失败写进 `gate-report.md` 的"存量失败用例"节，仅供知悉。新增失败名单写在"新增失败用例（修复目标）"节，每条带测试文件路径与断言位置（从 machine 协议 error 事件的 stackTrace 里取第一个非 package 帧的 `文件 行:列`；machine 流不含 Expected/Actual 文案，属 Flutter 已知限制）。基线与当前的对比键统一为 `"<suite 路径>: <用例名>"`，两侧格式一致保证集合差稳定。rev2 已回读校验。协议解析用 `type: testStart/testDone`（package:test JSON protocol），`result ∈ {failure, error}` 且非 hidden。

新 gate-report.md 结构：检查表（analyze/format/test 三行，test 行含基线与新增计数）+ `## 新增问题`（analyze）+ `## 新增失败用例（修复目标）` + `## 存量失败用例（不拦截）`。备份（before/after 快照、apply.sql、rollback.sql、generate.py）在 `loopforge-backup/gate-upgrade-2026-12-08/`；回读校验 3 工作流脚本与节点配置逐字段一致，规则绑定仅 3 个 implement 角色。

## 已完成（succeeded）的 run 在同一 run 里继续：replay 机制（2026-12-09）

需求：跑通的需求后续要对接后端接口，希望在**同一个 run** 里继续（不只是同一个分支）。源码确认平台原生支持，不需要 reject、不需要新建 run。

### 源码依据

`internal/engine/run_ops.go` 的 `Engine.RetryContext`（`POST /api/runs/{id}/retry`，`internal/httpapi/runs.go`）：

- `replaySucceeded := r.Status == "succeeded"` —— **succeeded 的 run 明确允许 replay**；状态校验 `waiting / failed / cancelled / succeeded` 都放行，仅拒绝 running/有活跃节点。
- 前置：必须显式指定 `nodeId`（`explicitNode`），且 `replayUpstreamSucceeded(r, nodeID)` —— 所选节点的全部上游已 succeeded（如 implement 的上游 clarify/design/flutter-sdk-prep 均通过）。
- 重置范围固定 `descendants(nodeID) + nodeID` → 从 implement 重跑则 review/test/gate/mr/ac-coverage/accept 全部重走。
- 说明文字（弹窗里的"给这次重跑的说明"）作为 `reason/context` 落 `human-context.md`，注入 `{{humanContext}}` + 目标节点 `Feedback`（`{{feedback}}`）——与人工 reject 同一条注入链。
- 工作区：`workspace_cleaned_at` 为空则直接复用现有工作区（同一 work 分支继续 commit/push）；已清理则走 `restoreCheckpointBeforeExecution` 恢复。

### UI 入口

已完成 run 的详情页，每个节点可点"从此重跑"（`data-rerun-from-here` → `openRerunFromNode`，`issue-drawer.js`/`issue-model.js`），弹窗提示"会保留该节点之前的上游结果，从所选节点及其下游重跑"+ 可填说明。

### 与产物复用规则的配合

目标节点 Feedback 非空 → `COMMON-ARTIFACT-REUSE` 禁止复用 → implement 按说明定向干活（如"接口已就绪，对接 XX"）；被重置的下游节点 Feedback 清空，review/test 重跑时可正常复用规则判定。

### 实测（run-1796630782416680565）

`status=succeeded`、`workspace_cleaned_at=NULL`、11 节点全部 succeeded（implement attempt=10）。后续对接接口的操作：run 详情 → 点 implement"从此重跑" → 说明写接口对接要求（附接口文档/字段约定） → 自动走完 implement→review→test→gate→push→验收全链，同一分支追加 commit。
