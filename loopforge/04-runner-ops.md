# LoopForge Runner 运维手册（macOS / momodeMac-mini.local）

> 2026-12-07 整理，2026-12-09 补充第 7 节（diff 快照限额）。Runner 本机运维的唯一权威参考：plist 结构、launchctl 操作、环境变量、历史故障与恢复方案。

## 1. 架构速览

- **Runner 二进制**：`/Users/momo/.local/bin/agentflow-runner`（当前版本 0.13.2）
- **launchd 服务定义**：`~/Library/LaunchAgents/com.agentflow.runner.plist`
- **运行数据**：`~/.agentflow-runner/`（state.json、env、workspace/、runner.log）
- **平台**：`https://loopforge.wlab.de5.net`，Runner 以长连接 websocket 注册，平台侧状态存 `runners` 表

## 2. launchctl 三条核心命令

```bash
# 启动/加载服务（改动 plist 后必须重新 bootstrap）
launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.agentflow.runner.plist

# 停止/卸载服务
launchctl bootout gui/501/com.agentflow.runner

# 查看服务状态（state / pid / 环境变量）
launchctl print gui/501/com.agentflow.runner
```

- `gui/501`：图形登录会话域，501 是用户 UID；服务随桌面登录运行，可访问模拟器、钥匙串等 GUI 资源
- `bootstrap`/`bootout` 是一对装载/卸载；改了 plist 必须先 bootout 再 bootstrap 才生效
- plist 本身有 `RunAtLoad` + `KeepAlive`，所以**登录即自动启动、崩溃自动拉起**

## 3. plist 关键字段

| 字段 | 当前值 | 说明 |
|---|---|---|
| ProgramArguments | `/Users/momo/.local/bin/agentflow-runner -server ... -token ... -name momodeMac-mini.local -concurrency 1 -labels macos,flutter,ios,android,simulator` | 启动命令 |
| EnvironmentVariables | 含 `AGENTFLOW_GATE_MCP_BINARY`、PATH 等 | **子进程（CLI）会继承这里的环境变量**——这就是为什么想给 CLI 注入环境变量必须改这里（或 wrapper 脚本），进程起来后外部脚本无法再注入 |
| StandardOutPath / StandardErrorPath | `~/.agentflow-runner/runner.log` | 直跑模式（不经 launchd）不写这个日志 |

## 4. 轮次控制：软预算（硬闸已于 2026-12-07 撤除）

- **软预算（现行唯一防线）**：规则 `COMMON-DESIGN-DELIVERABLE` 正文里"调研预算至多 20 次工具调用（一批并行计 1），到预算即成稿"。模型自己收敛，有产物。prompt 层约束，通常有效但**非强制**——若 design 再现长跑，第一嫌疑是软预算没拦住。
- **硬闸 `CLAUDE_CODE_MAX_TURNS=100`（2026-12-07 13:57 用户决定撤除）**：曾写入 plist EnvironmentVariables + `~/.agentflow-runner/env`，后均删除，**重启 Runner 后彻底失效**。撤除原因：注入必须改 plist 并重启服务（WorkBuddy 内做不了 bootstrap，需手动 Terminal 操作），运维成本大于收益。若将来想恢复，参考第 5.5 节的注入原理与历史数值依据（合法 design <30 turns、implement 估计 40–80、病态 run 81/118/215 次）。

## 5. 故障排查

### 5.1 runner.log 刷 `control websocket disconnected: close 1006`

- **先查是否有两个 Runner 进程**：`pgrep -fl "agentflow-runner -server"`。同名 Runner 会互相顶掉 control websocket，必现 1006。删掉多余的进程即恢复。
- 单进程仍断连：查平台可达性（`curl https://loopforge.wlab.de5.net`）。

### 5.2 WorkBuddy 会话内 launchctl bootstrap 报 `5: Input/output error`

- **是 WorkBuddy 代理环境限制，不是配置问题**：备份原件、换 Label、清 provenance xattr、`/bin/launchctl`、非沙箱执行全部试过，任何 plist 都失败。
- **解法**：在系统 Terminal（WorkBuddy 之外）执行 bootstrap。2026-12-07 已验证可行。
- WorkBuddy 会话被卡住时的应急恢复：直接后台运行二进制（参数照抄 plist 的 ProgramArguments，`CLAUDE_CODE_MAX_TURNS=100` 要显式 export）——注意这是临时方案，会话结束进程可能被带走、且不写 runner.log，事后必须回 launchd 托管。

### 5.3 改 plist 后服务没起来

1. `plutil -lint ~/Library/LaunchAgents/com.agentflow.runner.plist` 校验语法
2. `launchctl print gui/501/com.agentflow.runner` 看状态
3. 沙箱/代理写过的 plist 若 launchd 拒绝，可重写新 inode（`cat` 到 /tmp 再 `cp` 回去）
4. Terminal 里 bootstrap 也失败时：查 系统设置 → 通用 → 登录项与扩展 是否禁用了 agentflow；或重启观察自动加载

### 5.4 Runner 改配置后 run 不生效

- 配置类改动（rules/prompt/workflow payload）改库后，**必须取消重发 run**；同 run 暂停→恢复不生效，attempt 2 新会话才吃到新配置。

### 5.5 想给 CLI 注入环境变量（如恢复轮次硬闸）时

- CLI 只在**被创建那一刻**继承父进程环境，链路是 launchd → runner → CLI。变量必须在 runner 出生前就位，之后无法注入（平台节点无 env 字段、executor 不走 shell profile、无 hook 点）。
- 唯一可靠入口是 plist `EnvironmentVariables`（或把 ProgramArguments 换成 wrapper 脚本在 exec 前 export——数值可放脚本里管理，但仍需重启 Runner）。`~/.agentflow-runner/env` 未见 runner 读取的证据，不可依赖。
- 改完必须 `bootout` + `bootstrap`（WorkBuddy 会话内做不了 bootstrap，需系统 Terminal）。
- 曾用值参考：`CLAUDE_CODE_MAX_TURNS=100`（2026-12-07 上午配置、当晚撤除；数值依据见第 4 节）。

## 6. 历史故障记录（供复盘）

| 日期 | 事件 | 处理 |
|---|---|---|
| 2026-12-04 | design 节点 40 分钟 120 轮卡死（task_calls 81/118/215 全烧 design） | 根因=旧规则注入过重+任务定义过重；4.1 解绑/4.3 收窄/4.2 双层预算已落库 |
| 2026-12-07 上午 | 改 plist 重启服务，WorkBuddy 内 bootstrap 全部 `5: I/O error`，Runner 短暂离线 | 直跑二进制恢复在线（带 env 变量），用户在 Terminal bootstrap 后切回 launchd |
| 2026-12-07 13:39 | 双 Runner 抢 websocket，1006 断连刷屏 | 停掉直跑进程（运行 1h53m），launchd 版（PID 68033）独占后恢复 |
| 2026-12-07 13:57 | 用户决定撤除 `CLAUDE_CODE_MAX_TURNS=100` 硬闸（改 plist 需重启、运维成本高） | plist 与 env 文件两处已删；等下次重启 Runner 后彻底失效；软预算（规则内 20 次工具调用）成为唯一防线 |

## 7. 官方一键安装命令 vs 手动运维（勿混淆）

平台「添加 Runner」对话框会给出：

```bash
(curl -fsSL --connect-timeout 5 https://loopforge.wlab.de5.net/runners/install.sh \
  || curl -fsSL http://loopforge.wlab.de5.net/runners/install.sh) \
  | bash -s -- --server loopforge.wlab.de5.net --token bind-<一次性token> --service
```

功能等价于本文第 2、3 节的手动流程（下载二进制 + 写 plist + 注册 launchd），适用于**全新机器**。**在已装好且定制过的 Runner 上执行有风险**：

1. 脚本生成的默认 plist 会**覆盖**现有 plist → `CLAUDE_CODE_MAX_TURNS=100` 硬闸丢失，必须重新写回
2. 每次生成的是**新的一次性 bind token** → 可能注册出第二个 Runner 实例，与现有实例同名抢 control websocket（复现 5.1 的 1006 断连）

若确需重装：跑完脚本后①补写硬闸环境变量并重新 bootstrap；②`pgrep -fl "agentflow-runner -server"` 确认单进程；③平台侧确认无多余 Runner 注册。

## 8. 相关文档

- `01-rules-distilled.md`：规则正文与绑定（含 2026-12-07 解绑与预算条款）
- `02-workflow-templates-design.md`：workflow 模板（含 design prompt 收窄条款）
- `03-setup-guide.md`：环境搭建与排障（含 2026-12-07 两次追加）
- 完整 SQL/回滚/审计备份：`~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/design-slim-2026-12-07/`

## 7. Git diff 预览限额（2026-12-09）

### 7.1 现象与根因
- UI「查看已提交代码变更」显示 `diff_unavailable` / 无法读取 Git 差异。
- 根因在 Runner 源码 `internal/gitwork/review_objects.go`：`createReviewSnapshot` 里 `copyRemaining := int64(128 << 20)`（128MiB 硬编码，**无环境变量/配置项**）。快照通过复制 `.git/objects/pack` 到临时目录实现，单仓库 pack 超过预算即报 `Git object snapshot exceeds the workspace review limit`。
- flutter-pin 仓库 pack 216.7MiB（>128MiB），必超。**Linux 上走 `unix.Linkat` 硬链接快路径不计入限额**，macOS 无 `/proc/self/fd`，回退到有界复制，所以只有 macOS Runner 触发。
- 官方（v0.4.5 与 main 一致）未修，README/CHANGELOG/openapi/issue 均无说明。注意区分另一个限额：`patch.go` 的 `MaxPatchBytes = 1<<20` 只管**输出**大小（1MiB 截断），本次 diff 52KB 远低于它，忽略即可。

### 7.2 本地修法（已做，2026-12-09；注：后来发现平台官方二进制已内置此修复，见 7.5）
1. 拉取 v0.4.5 源码建独立 worktree：`git -C /tmp/loopforge-src2 worktree add --detach /tmp/loopforge-v045 v0.4.5`。
2. 改 `internal/gitwork/review_objects.go`：`128 << 20` → `512 << 20`。
3. 编译（本机 go 1.26.5 < go.mod 要求的 1.26.11，须绕开工具链自动下载）：
   - 临时把 `go.mod` 的 `go 1.26.11` 改为 `go 1.26.5`（补丁版本差异不影响该功能）；
   - `GOTOOLCHAIN=local GOSUMDB=off GOOS=darwin GOARCH=arm64 go build -o /tmp/agentflow-runner-new-arm64 ./cmd/agentflow-runner`。
   - **架构必须 arm64**：本机 `uname -m`=arm64，旧二进制也是 arm64；不加 GOARCH 会在 Rosetta 下编出 x86_64。
4. 备份旧二进制为 `~/.local/bin/agentflow-runner.bak-20261209`，替换新二进制（19M）。
5. `launchctl bootout gui/$(id -u)/com.agentflow.runner` 停服 → **必须在系统 Terminal**（WorkBuddy 沙箱内 bootstrap 必 `5: I/O error`，见 5.2）执行 `bash ~/Documents/work/codes/technical-notes/loopforge/restart-runner.sh`（内含 `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.agentflow.runner.plist`）→ 验证 `pgrep -fl "agentflow-runner -server"`。

### 7.3 验证（不依赖 Runner 在线）
- 用独立 Go 程序直接调用 `gitwork.WorkspaceReviewDiff(ctx, workspaceRoot, []RepositoryContext{...})`，`WorkspaceDir` 填 `flutter-pin`，`root` 填 run 的 `workspace/` 目录。
- 预期：`problem="" truncated=false diff_bytes=52237 diff_lines=1221`，开头为 `diff --git a/lib/constants/constants.dart ...` 和 `@@ -779,6 +779,18 @@ class AuditInfoTemplateId {`——即截图那样的代码级 diff。2026-12-09 已实测通过。
- 注意：workspace 里的 `.git/agentflow-baseline` 是 baseline（如 `900d2ab...`），diff 是 baseline→HEAD；强推改的是本地仓库的 HEAD，不影响 workspace checkout 的 diff 生成。

### 7.4 重启结果（2026-12-09 11:30 实测）
- 用户在系统 Terminal 执行本目录 `restart-runner.sh` 后：launchd `state=running`、pid 72273、平台 `runners` 表 `status=online / runner_version=0.13.5 / arch=arm64`（旧版 0.13.2，确认新二进制生效）。
- **卡住的 run 不受影响**：`run-1796630782416680565` 状态 `waiting`（停人工审批，非执行中），`workspace_cleaned_at=NULL`（未清理）、`lease_until=NULL`（无租约），重启不会重新派发也不会删数据。
- 注意版本号：源码 tag v0.4.5 编出的二进制自报 `0.13.5`（runner 独立版本线），与平台版本 0.4.5 是两套编号，勿混淆。

### 7.5 重要更正：平台官方二进制已内置 512MiB（2026-12-09 11:35）
- **7.2 的修法有效但非必需**：平台分发的官方 Runner（`/runners/agentflow-runner?os=darwin&arch=arm64`，自报 0.13.5）反汇编后限额常量已是 `mov x7, #0x20000000` = 536870912 = 512MiB，与我本地改的一致。
- **GitHub 公开源码（v0.4.5 tag 与 main）仍是 `128 << 20`**，但平台私有构建已 patch，README/CHANGELOG 无记录。所以别用公开源码版本判断平台二进制。
- **自更新不会"冲掉"限额**：Runner 自更新按 hash 比对（`/runners/agentflow-runner` 返回二进制 + SHA256 头），本地 hash 与官方不同时会下载官方版替换。但官方版本身就是 512MiB，替换后功能等价，diff 预览依旧可用。
- **之前"别跑官方 install.sh 否则冲掉限额"的说法是错的**，已更正。官方 `--upgrade` 会保留机器绑定/工作区（第 7.4 节确认），可安全使用；只是它会把自定义二进制换回官方版（功能等价）。
- **可选**：若想彻底消除自更新带来的自动重启（避免跑 run 时被打断），可在 plist ProgramArguments 末尾加 `-auto-update=false`（官方脚本 `--no-auto-update` 就是做这个）。代价是平台后续 Runner 修复不再自动生效，需手动 upgrade。**当前未加**，因为官方版本已够用。

## 8. Runner 数据迁到外置盘（2026-12-10）

### 8.1 目标与结论
- 内置盘空间紧张，把 `.agentflow-runner` 的 8.7G 工作区迁到外置 SSD（`/Volumes/SanDiskExtremeSSD`，APFS、304Gi 可用）。
- **最终结构（重要）**：`~/.agentflow-runner/` 本体留在内置盘（`state.json`/`env`/`runner.log`/`state.json.workspaces` 是小文件），只有 `~/.agentflow-runner/workspace` 是指向 `/Volumes/SanDiskExtremeSSD/.agentflow-runner/workspace` 的**软链**。
- 不要 attempt 把整个 `~/.agentflow-runner` 做成软链——launchd 拉起时会 EX_CONFIG（exit 78）：平台 UI 的工作区根目录设置和 plist 的 `-state`/日志路径都指向 `~/.agentflow-runner/*`，launchd 进程读外置盘上的 state/日志会失败，且日志一行不写。手动跑同样参数却能连平台（环境一致），即可判定是 launchd 访问外置盘配置文件的坑。
- **2026-12-10 追加实测：把 plist 的 `-state` 和 `StandardOutPath`/`StandardErrorPath` 直接改成外置盘绝对路径（`/Volumes/SanDiskExtremeSSD/.agentflow-runner/*`）同样 EX_CONFIG（exit 78），外置盘 runner.log 时间戳不动、一行不写。** 所以不是软链的问题，是 launchd 后台进程在 spawn 阶段打不开可移动卷上的日志文件（系统对后台进程访问外置卷的限制）。手动终端跑同参数能连平台，因为终端进程有访问授权，launchd 拉起的进程没有。结论：**plist 的 state/日志路径必须留在内置盘**，只有工作区数据（经 `workspace` 软链）放外置盘。
- "工作区根目录"设置（平台 UI）是 runner 进程起来之后经 WebSocket 下发的，只影响新 run 工作区建在哪；进程没起来时改它无效——它跟 EX_CONFIG 无关。当前 `~/.agentflow-runner/workspace` 软链已指向外置盘，新建 run 自动落外置盘，该设置保持默认 `/Users/momo/.agentflow-runner/workspace` 即可，等价。

### 8.2 为什么 workspace 可以放外置盘
- 外置盘 APFS、`mount` 无 `noexec`、大小写不敏感 → Flutter SDK 二进制可执行、路径大小写行为与内置盘一致。
- 模拟器设备与 Xcode 产物都在内置盘（`~/Library/Developer/CoreSimulator/Devices`、`~/Library/Developer/Xcode/DerivedData`），不在 runner 目录 → 跑 iOS 模拟器不受影响。
- 编译脚本（flutter-sdk-prep / gate）里 SDK/pub-cache 全用 `$ROOT` 相对变量，没有写死 `/Users/momo/.agentflow-runner` → 路径随软链自动指向外置盘。
- 代价：外置盘小文件 IO 比内置盘慢，`pub get`/`flutter build` 耗时变长，结果不变。
- 外置盘挂载带 `noowners`，git 可能把权限位差异当改动 → 仓库里加 `git config core.fileMode false` 规避。

### 8.3 执行步骤（已完成）
1. `launchctl bootout gui/$(id -u)/com.agentflow.runner` 停服（沙箱内可执行）。
2. `rsync -aH ~/.agentflow-runner/workspace/ /Volumes/SanDiskExtremeSSD/.agentflow-runner/workspace/`（macOS 自带 rsync 2.6.9，**不支持 `--info=progress2`**；无硬链接，`-H` 可省）。
3. 校验：大小 8.7G、文件数 200327、软链数 247，三方一致。
4. 内置盘 `~/.agentflow-runner/workspace` 改名为 `workspace.bak-20261210` 留底，建软链 `ln -s /Volumes/SanDiskExtremeSSD/.agentflow-runner/workspace ~/.agentflow-runner/workspace`。
   - **关键**：state.json / runner.log / env 保留在内置盘真实文件，只有 workspace 走软链。整个目录做软链会让 launchd 读不到 state（exit 78 EX_CONFIG），日志无新内容。
5. 系统 Terminal 执行 `restart-runner.sh` 拉起 → 平台 `runners.status=online`、`runner_version=0.13.5`、`last_seen_at` 实时更新。

### 8.2 平台侧"工作区根目录"设置（UI 位置）
- 执行机器卡片 → 更改工作区根目录，`GET/PUT /api/runners/{id}/workspace-root`。
- 弹窗明确："保存后，新建工作区使用此目录；**已有工作区沿用各自的路径**"——改这里不会迁移已有 run。
- 当前值 `/Users/momo/.agentflow-runner/workspace` 正好是软链，所以**无需修改**，新建 run 自动落到外置盘。
- 若想把新工作区直接设成外置盘绝对路径，可改成 `/Volumes/SanDiskExtremeSSD/.agentflow-runner/workspace`，两种写法等价（前者经软链）。

### 8.4 删除内置盘留底（2026-12-10 用户已授权）
- 外置盘副本复核：200334 文件 / 247 软链 / 8.7G，比迁移时多 7 个文件（runner 期间写入的新数据都在外置盘，副本最新）。
- 删除命令：`rm -rf ~/.agentflow-runner/workspace.bak-20261210`
- **坑**：在 WorkBuddy 工具层执行会被 `safe-delete` 拦下（`SAFE_DELETE_BULK_CONFIRM_REQUIRED`，20 万文件超阈值 50，fail-closed），不会拆分规避。必须在**系统 Terminal**（WorkBuddy 之外）执行，用户自己的 shell 无此保护。
- 注意外置盘必须常插；拔盘/休眠断连期间 runner 会报 workspace 不存在，且 launchd KeepAlive 会反复重启。

## 9. SDK/pub-cache 跨 run 共享（2026-12-10，类 git worktree）

### 9.1 问题
- 每个 flutter run 工作区 8.7G，其中 pub-cache 4.9G + Flutter SDK 2.1G = 7G 是**每 run 独立一份**。
- 根因：`flutter-sdk-prep` 脚本用 `cp -ac` 从内置盘 `~/fvm/versions/$VER` 和 `~/.pub-cache` 克隆到工作区。原注释以为 APFS 写时复制"不额外占空间"——但**工作区已迁到外置盘，源在内置盘，跨卷 `cp -ac` 退化成完整复制**（实测 200MB 测试文件实占 200MB）。
- 用户类比：flutter-pin-module 的 git worktree 各 1.0G/1.3G，无 SDK/cache——因为 worktree 共享 .git 对象库，工作树各自独立。

### 9.2 方案（已落地）
- 共享目录（外置盘一份，所有 run 引用）：
  - `/Volumes/SanDiskExtremeSSD/.agentflow-shared/flutter-sdk/<VER>/` —— **按版本分目录**（本机有 3.47.2 / custom_ohos 两版）
  - `/Volumes/SanDiskExtremeSSD/.agentflow-shared/pub-cache/` —— 全局一份
- 各 run 工作区内 `.agentflow-flutter-sdk` / `.agentflow-pub-cache` 改为**软链**指向共享目录。
- 每个 run 仍是独立的：项目代码 / build / .dart_tool / `.agentflow/private-home` / `.agentflow-home/.dartServer`（这三项共 ~1.6G 是运行时状态，不能共享，类比 worktree 各自的工作树）。
- 效果：每 run 从 8.7G → **1.7G**；当前老 run 已切换，工作区实测 1.7G。

### 9.3 脚本改动（3 个工作流）
- 涉及：`flutter-delivery`（脚本变体 A）、`flutter-pin-delivery` + `flutter-pin-issue-fix`（变体 B，两份相同）。
- 改动点：SDK 段 + pub-cache 段的 `cp -ac` 改为"共享目录 + 软链"；用 `mkdir "$LOCK"` 原子锁保护首次初始化（macOS 无 `flock`），带 60 秒超时防残留锁死锁。
- 备份：`loopforge-backup/sdk-share-2026-12-10/`（3 份 payload + apply/rollback.sql）。
- 回读校验：3 工作流 script 均含 SHARED_ROOT 定义 + 双软链 + 超时锁 + 无旧克隆，ALL OK。

### 9.4 关键实测（改前验证）
- 软链调用 Flutter 正常：经软链 `flutter --version` 出 3.47.2。
- **同盘 APFS 克隆是真写时复制**：2.1G SDK 同盘 `cp -ac` 花 6 秒、额外仅占 8.7MB；跨盘则实占 2.1G。种子（SDK+pub-cache）已用同盘克隆建好，几乎不额外占空间。
- 外置盘从 294Gi 可用 → 296Gi（释放了老 run 的 7G 冗余副本）。

### 9.5 注意事项
- **共享 pub-cache 的并发写**：runner `concurrency=1`，同一时刻只有一个 run 跑，安全。若将来调大并发，需给 pub get 加互斥。
- **外置盘必须常插**：SDK/cache 都在外置盘，拔盘期间新 run 的 sdk-prep 会失败（且老 run 的软链会断）。
- 老 run 的旧 SDK/cache 副本已 `trash` 到外置盘回收站（`.Trashes`），确认无误后可在访达清空外置盘回收站彻底释放 7G。

## 10. pub-cache 改用 DevCache + 工作区根目录调整（2026-12-10）

### 10.1 pub-cache 不再自建副本 → 直接复用 DevCache
- 用户已有 `/Volumes/SanDiskExtremeSSD/DevCache/pub-cache`（4.4G，且 `~/.pub-cache` 本身就是软链到此），且 DevCache/ 下已有 android-avd/cocoapods/dartServer/gradle/npm/pub-cache 等开发缓存集中管理。
- 之前 `.agentflow-shared/pub-cache` 又复制一份 4.9G 是浪费（两份独立 inode）。改为：`.agentflow-shared/pub-cache` 本身也做成软链 → `DevCache/pub-cache`；3 个工作流脚本的 `SHARED_PUB` 直接写死 `/Volumes/SanDiskExtremeSSD/DevCache/pub-cache`，去掉整段 cp -ac 初始化（FATAL 检查存在性即可）。
- 备份/回退：`loopforge-backup/sdk-share-2026-12-10/apply.sql`（已更新为 DevCache 版），rollback.sql 仍是原始脚本。
- 校验：3 工作流 script 均含 DevCache 路径、无旧 `SHARED_PUB` 克隆，回读 OK。
- **不必担心源差异**：DevCache 的 pub.dev 源包含 shared 独有包（asn1lib/flutter_svg/pdfx 等 18 个），`~/.pub-cache` 本就是它的软链，缓存完整。

### 9.x 更正：工作区根目录（roots.json）
- 源码 `validateRootLocation` 的检查是单向的：`workspacePathWithin(existing, path)` 问"新 root 在老 runs 里吗"，不是反过来。用 Go 原样验证：新 root 作为老 workspace 的父目录（`.../.agentflow-runner` vs `.../.agentflow-runner/workspace`）→ **不会拒绝**。之前误判"重叠会拒绝"是参数顺序搞反，已纠正。
- 用户要求把工作区根目录设为 `/Volumes/SanDiskExtremeSSD/.agentflow-runner`，已写：`state.json.workspaces/roots.json` = `{"legacy":".../.agentflow-runner/workspace","current":".../.agentflow-runner"}`。
- **必须重启 runner 生效**（启动时 load 到内存）；老 run 的 binding 为空 → 用 legacy 旧路径，不受影响。
- 注意：runner 27 端口只读内置盘 `~/.agentflow-runner`，外置盘 `.agentflow-runner` 里的小文件（state.json/env/runner.log）是迁移残留、非活跃；新 runs/ 会与这些残留文件同目录，但不冲突（只用 runs/ 和 .conversations/）。

## 11. SDK 直接复用 DevCache/fvm，跟随 fvm 切版本（2026-12-10）

### 11.1 问题
- 第 9 节的 `.agentflow-shared/flutter-sdk/<VER>/` 是从 `~/fvm/versions/$VER` 再 `cp -ac` 出来的一份 2.1G 独立副本。
- 用户已把 `~/fvm` 做成软链 → `/Volumes/SanDiskExtremeSSD/DevCache/fvm`；也就是说 SDK 本体早就在 DevCache 里，共享副本纯属多余。

### 11.2 方案（已落地）
- 3 个工作流 `flutter-sdk-prep` 脚本：
  - 新增 `FVM_HOME="/Volumes/SanDiskExtremeSSD/DevCache/fvm"`，`SRC="$FVM_HOME/versions/$VER"`。
  - 版本解析优先级不变：工程 `.fvm/fvm_config.json` → `.fvm/flutter_sdk` 软链 basename → `${FVM_HOME}/default` 软链 basename（即 `fvm global` 当前版本）。
  - 工作区 `.agentflow-flutter-sdk` 直接 `ln -s "$SRC" "$SDK"`；删除 SHARED_ROOT / `.init.lock` / SHARED_SDK / `cp -ac` 整段。
- 效果：fvm `use` / `global` 切版本后，**下次 run 自动解析到新版本**，无需改脚本、无需重建种子；省掉 2.1G 副本，且 SDK 内容更新（升级补丁）也会被所有 run 同时看到。

### 11.3 备份与校验
- `loopforge-backup/sdk-share-2026-12-10/before-fvm-direct/*.json`（改动前 3 份 payload）、`apply-fvm-direct.sql` / `rollback-fvm-direct.sql`。
- 回读 3 工作流均 ALL OK（含 FVM_HOME、fallback、软链、无旧克隆）；新脚本 `sh -n` 语法检查通过。

### 11.4 坑（写 SQL 时注意）
- MySQL JSON 列对 SQL 字符串里的 `\n` 很敏感：JSON payload 里的每个反斜杠要再转义一层（`\\n`），否则报 `ERROR 3140 Invalid JSON text`。
- mysql 客户端加 `--default-character-set=utf8mb4`，否则中文被问号化；`mysql -B` 输出会把反斜杠翻倍，回读解析时要 `.replace('\\\\', '\\')` 还原。
- 版本解析那行 shell 的嵌套引号（`readlink "${FVM_HOME}/default"`）生成后务必 `sh -n` 检查，第一版少了一个引号导致语法错。

### 11.5 注意事项
- 旧 `.agentflow-shared/flutter-sdk/3.47.2`（2.1G）已不再被任何脚本引用，可手动删除释放空间（未自动删，等用户确认）。
- 已存在 run 的软链指向具体版本目录，不会因 `fvm global` 切版本而漂移；新 run 才按新配置解析（刻意如此，避免切全局版本影响在跑的任务）。
- 外置盘仍需常插；fvm 的 `versions` / `cache.git` 都在外置盘，拔盘时 sdk-prep 会失败。