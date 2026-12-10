# CLI 重复约束清理与任务书精简（2026-12-09）

## 背景
用户要求：删掉"CLI 一定有、我们又写了一遍"的规则，并检查角色任务书是否精简。

## 决定性事实：CLI 注入方式不同（务必先确认再删通用约束）
查平台源码 `internal/runtime/`：
- **codex**：`provider_codex.go` 用 `-c developer_instructions=`（**追加**，CLI 自带约束保留）
- **codebuddy**：`provider_agentcli.go` 用 `--append-system-prompt`（**追加**）
- **opencode / pi**：`agentCLINativeSystemPrompt` 返回 true，自己加载 system prompt 文件（**追加式**）
- **claude-code**：`provider_claude.go` 用 `--system-prompt-file`（**覆盖** Claude 自带 system prompt）

你的 31 个角色混用这 4 种 CLI（design/implement 多为 claude，其余多为 codex）。
**结论**：对 claude 角色，"CLI 自带通用约束"被整体覆盖、不存在；但模型本身经 RLHF 内化的工程常识（不泄密/不伪造/YAGNI/单一职责）与注入方式无关。所以只删纯通用常识规则，项目特定的保留。

## 删除的 3 条规则（25 → 22）
| 规则 | 原绑定数 | 删除理由 |
|---|---|---|
| `public-engineering` | 30 | 内容纯通用（不泄密/不伪造/用现有命令/报告真实结果），且大部分被 `COMMON-ARTIFACT-REUSE` 覆盖 |
| `COMMON-QUALITY` | 10 | 遵守既有约定、不顺手重构——模型自带 |
| `public-engineering-flutter-pin-module` | 0 | 与上条几乎相同，且无角色绑定 |

**保留**的项目特定规则：`COMMON-CODE-QUALITY`（量化标准）、`COMMON-SAFETY`（"不绕 hooks"是平台特有）、`COMMON-DOC`（Dart /// 分行）、`COMMON-CONTEXT`（派子代理）、`COMMON-SINGLE-SOURCE`、`COMMON-ACCEPT`。

操作：从 30 个角色的 `rules` 数组解绑 3 个 ID + `DELETE FROM rules`；version 乐观锁保护。独立回读校验：规则删除 3/3、角色解绑无残留、规则总数 22。

## 任务书精简（4 个角色）
- **3 个 push 角色**（generic/pin-issue/issue-fix-production 的 mr）：第 3 条"commit 信息遵守 `COMMON-GIT`"是**悬空引用**——这 3 个角色 rules 只有 `COMMON-ARTIFACT-REUSE`，根本没绑 COMMON-GIT，agent 看不到该规则。改为自包含表述（直接写 Conventional Commits 格式要求，去掉规则名）。各 -12 字符。
- **ac-coverage**：去掉与执行步骤 3 重复的禁止条款、平台机制注释（`rejectTo: implement` 由平台注入，agent 不需要知道）。1234 → 1098 字符（-11%）。

## 操作与回滚
- 备份：`loopforge-backup/cli-dup-cleanup-2026-12-09/`（rules-current / agents-full / agents-after-unbind .b64）
- 落库：`apply-delete.sql` + `rollback-delete.sql`（删规则+解绑）、`apply-prompt.sql` + `rollback-prompt.sql`（任务书）
- 独立回读校验：4/4 角色任务书无悬空引用和平台注释

## 坑
- `dbq.sh` 的管道会吞输出（返回空但退出码 0）或在 SSH 抖动时误报 exit 255。**验证一律用直连**：`base64 SQL → ssh → docker exec mysql`，`2>/dev/null` 只丢 warning。批量执行用整文件 base64 一次传输，减少抖动点。

## 补充修正（同日）：悬空引用应绑规则，而非内联
- 上面"任务书精简"把 3 个 push 角色的 COMMON-GIT 引用改成自包含表述，**做法反了**。用户指出：既然有现成规则就该直接绑上，不该在任务书里另写一遍。
- 查证：COMMON-GIT 规则完整覆盖任务书第 3 条（Conventional Commits/多行 body/小块提交/不 --no-verify/不强推共享分支）。
- 正确修法：给 3 个 push 角色 `rules` 数组追加 `COMMON-GIT`，同时删除任务书第 3 条整行并把后续 4/5 重编号为 3/4。
- 落库：`apply-bind-git.sql` / `rollback-bind-git.sql`（备份 `push-agents-before-bind.b64`）。逐条执行（大 payload 整批传易 SSH 超时）。回读校验：3/3 角色已绑 COMMON-GIT、任务书无内联 commit 格式描述、版本乐观锁未变。
- **通用原则**：发现任务书引用某规则时，先查该角色是否已绑；未绑且内容重复 → 绑规则 + 删任务书副本；不要改成自包含内联（等于复制规则正文，违背单一来源）。
