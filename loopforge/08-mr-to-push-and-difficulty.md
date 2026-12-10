# LoopForge 运维：MR 节点去留、Git 身份与需求难度分级

> 2026-12-09 整理。对应 8 项交付问题中的第 4、5、8 点，以及 git diff 预览限制的源码结论。

## 1. commit / push 的真实归属（改 MR 前必读）

调查结论（来自 run 日志与 DB 任务书，不是推测）：

| 节点 | 是否 commit | 是否 push |
|---|---|---|
| implement | 是（如 `1794dc9b`、`146f61b2`） | 否 |
| test | 是（如 `2ae80177`，当时缺 `COMMON-GIT` 导致格式跑偏，已补绑） | 否 |
| mr | 兜底 commit | **是**（唯一 `git push -u origin`） |

所以**直接删除 mr 节点会丢掉 push，但 commit 仍会发生**。正确做法是把 mr 节点**改造成「提交并推送」**：保留节点和图连线，任务书只留 commit/push + `COMMON-GIT` 格式约束，删掉创建/更新 MR/PR 的逻辑，产物从 `mr-body.md` 改为 `push-report.md`。

- 落地：5 个工作流 `common-delivery`、`flutter-delivery`、`flutter-pin-delivery`、`flutter-pin-issue-fix`、`issue-fix-production` 的 `mr` 节点；3 个角色 `generic-frontend-delivery-mr`、`issue-fix-production-mr`、`pin-issue-fix-mr`。
- 备份/回滚：`/Users/momo/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/mr-to-push-2026-12-09/`（`apply.sql`、`rollback.sql`、全量 payload 快照）。
- 校验：`JSON_TABLE` 按节点 id 查 5/5 工作流名为「提交并推送」、产物 `push-report.md`；3/3 角色已改名并含新任务书。

## 2. Git committer 身份与强推

- 根因：平台在任务前用**绑定的 Git 凭据**调 GitLab API 解析身份，写入仓库 local config（`applyWorkspaceGitIdentity`），覆盖用户 global。所以 commit 显示 `SevenWang <timer_sevenwang@163.com>`，而非王琦/A80741。
- 根治两条路（二选一）：
  1. `COMMON-GIT` 规则加一句：commit 用 `git -c user.name=王琦 -c user.email=A80741@gree.com.cn commit`（命令行 `-c` 优先级高于平台注入的 local config）。
  2. 在平台个人设置里把绑定的 Git 凭据换成王琦账号（凭据按用户和主机保存，仓库本身不存凭据；见 `docs/conversation-workspaces.md`「Git 凭据」与 `docs/api/collaboration.md`）。
- 本次已执行强推：本地 4 个 commit 重写 author+committer 为 `王琦 <A80741@gree.com.cn>`、去掉 3 个 `Co-Authored-By: Claude Code`、修正 `2ae8017` 消息为三段式；逐 commit 核对 tree 哈希不变；`git push --force-with-lease` 成功，远端与本地同为 `fe2a2c43`。
- 回滚点：本地分支 `backup/pre-rewrite-20261209`（原 HEAD `d40fe317`）。另有 Claude settings `includeCoAuthoredBy: false`（备份 `claude-settings-after.json`）。
- 注意：`COMMON-GIT` 明令不 `--force` 推共享分支；本次强推是用户点名授权的例外，不是常规做法。

## 3. 需求难度分级（澄清「触发方式」）

**误解**：上次说的「双轨 LOOP + issue 标签/人工选 LOOP 触发」不是你要的。

**实际实现**：单条 LOOP 内，由 clarify 判定一次，写在 `requirement.md` 顶部「难度等级：简单|复杂」+ 一行理由；design 与下游按标注自动调整详略。无双轨、无标签、无额外触发动作。

- 规则：`COMMON-DIFFICULTY-TIERING`（priority 112，global），自包含，不引用其他规则。
- 判定标准（任一即复杂）：跨 2+ 模块/状态流、并发/缓存/路由拦截/持久化迁移/损坏修复、新增平台或第三方接口、安全/权限/数据一致性风险、用户点名要详细方案或重点测试、缺陷根因未定位或影响面不明。其余简单。
- 产物差异：
  - 简单：requirement.md 只写关键 AC；design.md 保持五章节骨架但每章最小化，验证计划只列必须命令 + 1~2 个关键用例。
  - 复杂：requirement.md 增加重难点清单 + 分组 AC；design.md 写透取舍与风险，验证计划必须列重难点对应用例清单（用例名+覆盖点+预期）与落点测试文件。
- 下游：implement 的 AC→用例映射、test 验证范围、ac-coverage 核对深度按等级取用；**不改变节点流转、返工路由与验收门槛，不减少必须的验证命令**。
- 绑定 8 个角色：3 个 clarify + 5 个 design（含 `flt-design`、`pin-design` 等）。
- 备份/回滚：`/Users/momo/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/difficulty-tiering-2026-12-09/`。
- 校验：8/8 角色 `$.rules` 含 `COMMON-DIFFICULTY-TIERING`，规则 content 长度 789。

## 4. git diff 预览「无法读取 Git 差异」（源码确认，本轮未改）

查 Tencent/LoopForge 官方源码（v0.4.5 与 main 一致）：

- `internal/gitwork/review_objects.go`：`copyRemaining := int64(128 << 20)` 硬编码，**无环境变量/配置项**；报错原文 `Git object snapshot exceeds the workspace review limit`。
- 同文件 `runtime.GOOS == "linux"` 时用 `unix.Linkat` 硬链接复用大 pack，不计入 128MiB；**只有非 Linux Runner 才走有界复制**。你的 Runner 是 macOS 本机 launchd 那个，`strings` 已确认二进制含该报错，217MB pack 必超。
- `internal/runner/workspace.go` 处理 `review_diff`：预览是在 Runner 机器上做的，不是平台服务端。
- README / CHANGELOG / `docs/api/openapi.yaml` / GitHub issue 均无此限额的配置或修复记录。

结论：不是「仓库太大无解」，而是「macOS Runner 走不到硬链接快路径」。可选解法：
1. 改 Runner 源码把 `128 << 20` 提到 `512 << 20`，用 v0.4.5 源码构建 darwin Runner 替换 `~/.local/bin/agentflow-runner` 并重启 launchd（只影响只读预览，UI 输出仍有 1MiB 截断）。
2. 把该次 run 放到 Linux 沙箱跑（Flutter 构建依赖 macOS，实际不适用）。
3. 不改平台：用本地 `git diff <base>..HEAD` 或看 implementation.md / gate-report.md。

## 5. 通用操作笔记（SSH 抖动）

`oracle` 主机是间歇性抖动：双层 ssh（先传 SQL 再 docker exec）容易超时，改**单次连接**稳定：

```bash
B64=$(printf '%s' "$SQL" | base64 | tr -d '\n')
printf '%s' "$B64" | ssh -o ConnectTimeout=20 oracle \
  "base64 -d | sudo docker exec -i loopforge-mysql-1 sh -c 'mysql -uroot -p\$MYSQL_ROOT_PASSWORD --default-character-set=utf8mb4 --batch --raw loopforge'"
```

落库要点：`rules` 表有独立 `id`/`name` 列，INSERT 不能只给 payload；每条 SQL 执行后必须**独立连接回读**，否则瞬时抖动会被误判成失败/成功。
