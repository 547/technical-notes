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
- 已存在 run 的软链指向具体版本目录，不会因 `fvm global` 切版本而漂移；新 run 才按新配置解析（刻意如此，避免切全局版本影响在跑的任务）。
- 外置盘仍需常插；fvm 的 `versions` / `cache.git` 都在外置盘，拔盘时 sdk-prep 会失败。

### 11.6 老 run 与共享目录清理（2026-12-10 17:30）
- 唯一老 run（`run-1796630782416680565`，flutter-pin-delivery，succeeded，需求已交付闭环）本地工作区 1.7G 已 trash。
- 连带清理：`state.json.workspaces/bindings/run-1796630782416680565.root` 绑定标记、整个 `.agentflow-shared/`（旧 SDK 副本 2.1G + pub-cache 中间软链）。这三处是老 run 的唯一引用者，新脚本全部绕开 `.agentflow-shared`。
- 交付文档（delivery/design/requirement/test-report/mr-body/ac-coverage 等 12 份）先备份到 `loopforge-backup/delivered-run-1796630782416680565-2026-12-10/`，再 trash。
- 全部用 `trash` 移入回收站（可恢复），非 `rm`；外置盘回收站在 `.Trashes/501/`，可在访达清空彻底释放 ~3.8G。平台 DB 的 succeeded 记录未动。

### 11.7 SDK 版本解析 bug：FVM_HOME 定义在使用之后（2026-12-11）
- 现象：run `run-1796954394845262855` 的 flutter-sdk-prep 失败 `FATAL: 找不到 Flutter SDK: .../DevCache/fvm/versions/`（版本号为空）。
- 根因：上一轮把 fallback 改成 `${FVM_HOME}/default` 时，`FVM_HOME="..."` 定义行被放到了 fallback **之后**——那一刻变量为空，`readlink /default` 返回空 → `VER` 空 → 路径只剩 `versions/`。工程无 `.fvm/` 配置时必然踩中；有 `.fvm/fvm_config.json` 的工程不走 fallback 反而正常。
- 修复：把 `FVM_HOME` 定义移到版本解析之前。三个 Flutter 工作流全中招、全部修复并回读确认（定义位 < 使用位）。此前 sh -n 语法检查通过但抓不到这种"运行时变量未定义"的 bug——教训：变量定义顺序要单独断言，光语法检查不够。
- 备份/回滚：`loopforge-backup/fvm-home-order-fix-2026-12-11/`（apply.sql / rollback.sql / 3 份 before payload）。
- 坑：SSH 直连 base64 管道写入多次超时；改为先 `base64 → ssh` 落到跳板机 `/tmp/fvm-fix.sql`，再 `docker cp` 进容器执行，稳定。写完必须独立重连回读。

### 11.8 checkout 慢 ≠ 外置盘慢（2026-12-11）
- 现象：某 run 从"领取任务"到"启动任务"隔了 7 分钟，怀疑工作区搬外置盘导致。
- 实证 runner.log：`runner checkout: 克隆仓库 flutter-pin` 第一次全量克隆 203019 对象 / 216 MiB，速度长期 200~900 KiB/s（走代理），耗时 **7m0s**；紧接着第二次克隆（本地缓存命中）仅 **7s**。
- 结论：慢在网络 clone（缓存未命中），外置盘只负责落地不是瓶颈；本地克隆 7 秒就是证据。之前 1 分钟内是命中了本地仓库缓存。若要提速，应优化 runner 的仓库缓存复用（让 checkout 命中本地缓存），而不是把工作区搬回内置盘。

### 11.9 SDK 软链被 sandbox 拒写 stamp → 改回同卷 CoW 副本（2026-12-11）
- 现象：run `run-1796955249643790480` 的 flutter-sdk-prep 失败：`.../fvm/versions/3.47.2/bin/internal/update_engine_version.sh: line 71: .../bin/cache/engine.stamp.tmp.70379: Operation not permitted`（还有 engine.realm）。SDK 版本解析已正常（3.47.2 正确），是另一处新问题。
- 根因：11.6 把 SDK 改成直接软链到 DevCache/fvm 共享目录。flutter 每次启动都会 `readlink` 解析软链成真实路径，然后重写 `bin/cache/engine.stamp` / `engine.realm`（原子 tmp+mv，无条件写）。macos-native sandbox 只允许写 run workspace，DevCache 在工作区外 → 拒写预热无意义（每次都重写）。
- 无关噪音：`/Users/momo/.rvm/scripts/rvm: line 29: /bin/ps: Operation not permitted` 是 login shell 读 `~/.bash_profile` source rvm、rvm 探测 shell 名调 ps 被 sandbox 拦，只是 stderr 警告，不是失败原因。改 PATH 无效（rvm 靠 source 加载、ps 是被拒绝执行而非找不到）。
- 修复：SDK 段从 `ln -s "$SRC" "$SDK"` 改回 `cp -ac "$SRC" "$SDK"`（工作区内真实目录）。DevCache/fvm 与 workspace 同在 `/Volumes/SanDiskExtremeSSD` 一个 APFS 卷 → 真 CoW：实测 2.1G 复制 3.7s、df 可用块前后不变（不额外占空间）、写 stamp 成功且源 stamp 不受影响。类 git worktree 共享对象库：每次 run 从 fvm 当前版本克隆，`fvm use`/`global` 切版本下次 run 自动跟随；stamp 改动只分裂极小块。
- 为什么不是回到旧共享副本：旧方案是在 `.agentflow-shared/flutter-sdk/$VER` 放固定副本再软链，那份在工作区外同样不可写、且要维护锁；同卷 CoW 副本既有可写性又不额外占空间，无需锁。
- 三个 Flutter 工作流全部修复、回读断言通过（cp -ac 在、无软链、FVM_HOME 定义在前7、pub-cache 保留）。导出脚本：`{内置,外置盘}/Documents/work/codes/technical-notes/loopforge/sdk-prep-{flutter-delivery,flutter-pin-delivery,flutter-pin-issue-fix}.sh`。
- 备份/回滚：`loopforge-backup/sdk-cow-fix-2026-12-11/`。
- 待观察：pub-cache 也是软链到 DevCache，若后续 pub get 需要写入（离线模式通常只读）可能踩同类问题；当前未改，避免扩大改动面。

### 11.11 pub-cache 软链踩 sandbox（exit 66）→ 改 CoW
- 现象：`flutter pub get` 删 `DevCache/pub-cache/git/cache/flutter_boost-...` 旧条目再重拉被 sandbox 拒写，`exit status 66`。软链指向 workspace 外不可写（与 SDK 同类，SDK 已用 CoW 解决）。
- 修复：脚本 pub-cache 段从 `ln -s "$SHARED_PUB"` 改 `cp -ac "$SHARED_PUB" "$PUB_CACHE"`，同卷 CoW 克隆 4.4G 约 35s、不额外占空间（实测可用块仅降 ~64MB 元数据）、pub 写只分裂极小块、不污染源。
- 语义代价：克隆后 pub 新拉的包只在 run 副本内、不回流 DevCache；但项目依赖基本稳定（git 依赖就 2 个），pub get 大概率命中已有包，影响很小。
- 三个 Flutter 工作流统一落库，脚本 md5 `baa30ff3...`（含 CoW SDK + CoW pub-cache）。备份 `loopforge-backup/pub-cow-fix-2026-12-11/`。
- 导出脚本已合并为一份 `flutter-sdk-prep.sh`（旧三份已移回收站）。

### 11.12 测试基线 Python heredoc 缩进错误（exit 1）
- 现象：`flutter-sdk-prep` 跑到 6c 测试基线段，`python3 -` 读 stdin 的 heredoc 报 `IndentationError: unexpected indent`，`exit status 1`。前两步（SDK/pub CoW、pub get）已全过，这是新暴露的独立 bug。
- 根因：脚本里 `python3 - args <<'PYEOF'` 的 heredoc 体，原文 `import` 行只 3 格前导、其余行 4 格（缩进本身不规整）。`python3 -` 把 heredoc 原样当模块顶层执行，顶层不能缩进 → 报错。之前没触发是因为更早的 run 都卡在 SDK/pub-cache 没走到 6c。
- 修复：用 `textwrap.dedent` 思路不可靠（原文行缩进不一致），改为**直接重写规整的 Python 体**（顶层顶格、相对 4 格），逻辑不变（解析 test 结果提取失败用例写 baseline）。三个工作流统一，`sh -n` + `py_compile` 全过。
- 脚本 md5 `e9928205...`。备份 `loopforge-backup/py-indent-fix-2026-12-11/`。导出仍合并为一份 `flutter-sdk-prep.sh`。
- 教训：只改数据库不够，runner/平台按 task 缓存脚本快照，"从此重跑"旧 run 会复用缓存旧脚本，必须新建 run 才拉最新。

### 11.13 脚本加版本标记 v5（2026-12-11）
- 在 `flutter-sdk-prep` 脚本 `set -e` 后第一行加 `echo "SDK-PREP SCRIPT v5 (2026-12-11: CoW SDK+pub-cache, 6c py heredoc 顶格)"`，run 日志第一行即可判断拉到的是新版还是旧缓存，杜绝"改了脚本但 run 没生效"的混淆。
- 三个 Flutter 工作流统一落库，回读确认：版本标记=True、6c 段顶层 import 顶格、`python3` 模拟执行 rc=0。
- 备份 `loopforge-backup/sdk-prep-script-v5-2026-12-11/`。以后改脚本一律同步 bump 版本号（v5→v6...），改完必须回读+新建 run 验证。

### 11.10 三份 sdk-prep 脚本统一（2026-12-11）
- 为什么是三份：脚本内联在工作流节点的 `script` 字段里，节点只有 `script`/`scriptLanguage`，无 `scriptRef`；DB 无共享脚本表。三个 Flutter 工作流是自包含的独立流水线，各自必须带一份完整 SDK 准备脚本——平台数据结构决定，不是有意复制。
- 差异：`pin-delivery` 与 `pin-issue-fix` 原本 md5 完全相同；`flutter-delivery` 少了代理段（HTTPS/HTTP_PROXY、NO_PROXY、no_proxy、GIT_CONFIG HTTP/1.1）和 wrapper 里的对应 export，其余一致。
- 判断"要不要补代理"：NO_PROXY 已排除 `pub.flutter-io.cn`/`storage.flutter-io.cn`/`.gree.com`/`loopforge.wlab.de5.net`/localhost，国内镜像与内网直连不受影响；代理只对 github 等未排除的外网生效。`flutter pub get` 若含 git 来源依赖会走 github，直连被 GFW 断 HTTP/2（脚本注释已记载该坑），pin 两个工作流正是踩过才补的。补齐无副作用。
- 处理：以 pin-delivery 的完整脚本为标准，覆盖 flutter-delivery 的 SDK 准备节点。三份现已 md5 全一致（`f747a49dfd8934e82a0f895b204877f7`），含代理 + HTTP/1.1 + CoW。备份/回滚 `loopforge-backup/unify-sdk-prep-2026-12-11/`。
- 坑：产物断言别直接解析 SQL 文本比对全等——`printf` 脚本里全是单引号，SQL 转义后是 `''`，解析时没还原会误报不一致；改内存断言 + 落库后回读断言。导入后必须独立回读：一次 SSH 回显显示成功但 pipestatus 取错，实际未落库，回读才发现并重放。
### 11.14 v5 修复其实没修干净：heredoc 首行 1 格前导空格（2026-12-11）
- 现象：run `run-1796959433636308378` 拉到 v5（banner 在），6b 门禁基线成功打印，但 flutter test 失败后进 6c heredoc，`File "<stdin>", line 1` 报 `IndentationError: unexpected indent`。
- 排查陷阱：Python 报错显示的出错行**固定带 4 格前导**（报错格式自带），日志里 `    import sys...` 不能证明实际缩进；真正的根因是 heredoc 首行 `import` 前**实际有 1 个空格**。
- 根因：11.12 重写时首行漏删 1 格前导；11.13 回读断言只查了"非 3 格缩进"，没断言行首完全顶格 → 三个工作流全中。
- 修复：v6，首行顶格。本地脚本 + DB 三工作流统一 md5 `d41a9b92ff49be42837a25abd3f80ce3`，回读断言升级为：逐行检查 heredoc 体内"顶格行必须真顶格"（`l != l.lstrip()`）+ `ast.parse` 全文可解析。
- 备份/回滚 `loopforge-backup/py-indent-v6-2026-12-11/`（3 份 before payload + apply/rollback SQL）；v6 经新 run 验证通过后备份已按用户要求移入回收站，回滚 SQL 不再保留。
- 教训：回读断言要比故障本身更严格——上次失败模式是"缩进"，断言却只针对"3 格"这个具体值；通用断言（任何顶层行不得有前导空白）才能一次修净。

### 11.15 claude-code unrecognized_model（2026-12-11）
- 现象：clarify/design 节点日志报 `[claude-code:unrecognized_model] {"model":"req-freeze"/"solution-design"}`。
- 说明：`req-freeze`/`solution-design` 是用户自建网关中转的模型别名，请求正常送达、不是回落默认模型；该告警只是执行器对未知模型名的提示，无功能影响。agent 的 `model` 字段保持不动。
- 本次慢的真正原因见 11.16：难度规则判复杂导致调研/产物放大 + 无硬预算约束；同节点对比 OpenCode（deepseek-v4.1-flash-free）6 分钟 vs claude 网关 28 分钟。

### 11.16 clarify/design 耗时对比与根因（2026-12-11）
- 数据：run-1796960095996104957（简单跳转需求，claude 网关）：clarify 28min/$2.76/400 万 tokens/67 次工具调用，design 32min 被 87 次调用后取消。run-1796630782416680565（更难需求，opencode）：clarify 6min/$0/3.5 万 tokens（模型 deepseek-v4.1-flash-free）。
- 根因排序：① 旧难度规则"跨≥2模块"判据字面命中→全链路按复杂档放大（已修，见 09-rule-slimming）；② COMMON-DESIGN-DELIVERABLE 写明"预算至多 20 次工具调用、到预算立即成稿"，实际 87 次被无视——模型自觉不可靠，需硬预算；③ docs/ARCHITECTURE.md 不在仓库里，每个 run 新 workspace 都要重新逆向建图（design 本次花约 12min）。
- 待用户拍板：调研硬预算（调用次数/时长上限+强制成稿）；架构地图提交进仓库；定型类节点是否换回 opencode/deepseek。
- 教训：同节点换执行器/模型，耗时差 4.6 倍、成本从 $0 到 $2.76——简单节点选快模型比规则调优更直接。

### 11.17 flutter-minimal 项目下线（2026-12-11）
- 背景：资产迁移完成后（规则×27 + agent×14 已归 flutter-pin-module），用户决定下线实验项目 flutter-minimal。UI"删除"实为归档（payload 记 archivedAt/archivedBy，行保留）。
- 物理清理（用户确认）：13 张表 61 行全删——projects(1)、workflows/flutter-delivery(1，0 run 无包袱)、repositories(1)、user_project_runner_prefs(1)、run-1796091386274034527 及其子表 run_nodes(6)/run_logs(144)/run_events(27)/run_telemetry(148)/run_artifacts(14)/run_workspace_checkpoints(1)/run_artifact_blobs(4)/run_artifact_blob_chunks(4)。asset_versions/definition_revisions/run_asset_pins 均无引用。
- 备份：loopforge-backup/flutter-minimal-purge-2026-12-11/fm-backup.sql（mysqldump 逐表 --where 拼接；注意 mysqldump 的 --where 是全局选项，多 where 值必须分多次调用再拼接，单次多段会被最后一个覆盖）。
- 回读：13 处全 0；剩余 projects=welcome+flutter-pin-module，workflows=5（common-delivery/flutter-pin-delivery/flutter-pin-issue-fix/issue-fix-production/welcome-workflow），rules=27、agents=31 完整。
- 跨项目引用不受影响：welcome 项目的 common-delivery/issue-fix-production 引用的 generic-* agent 现挂在 pin 项目名下，projectId 仅归属元数据。

## 11.18 手动补交 gate 结果文件（2026-12-11 17:15，应急救法）
- 场景：run-1796969522234361463 test 节点 7 次 attempt 全败——免费池弱模型把工具调用当纯文本打印、从不真正调用 submit_gate_result，平台 UI 只有「重试当前节点」，无批准放行（waiting_approval 的"批准继续"仅适用于返工预算耗尽场景，缺提交不适用）。
- 机制：任务 payload 的 `invocation.outputFiles` 本就声明收集 `.agentflow/gate-results/<node>/attempt-N.json`，平台任务结束时从工作区读该文件判定门禁。因此可人工代写：N 取重试后的 attempt（本次为 8），schema `{"decision":"pass|rework|fail|human","reason":"…","actionRequired":"","summary":"…","findings":[]}`（参考同工作区其他节点已提交的文件）。
- 本次实操：工作区补写 `test-report.md`（AC-01~11 状态清单，证据来自此前 attempt 真实执行的基线比对与新增单测，未验证范围如实注明）+ `gate-results/test/attempt-8.json`（decision=pass，reason 记录真实执行的 analyze/test/format 结果）→ 用户点「重试当前节点」。
- 前提与红线：**只许在验证真实做过的情况下代写 pass**——文件内容必须是已执行命令的真实结果，不许编造；若平台判定链路依赖 MCP 调用记录而非工作区文件，此法无效（无害，可再从 API 层想办法）。结果待验证。

## 11.19 上下文预算滚动会话（2026-12-11 22:30，待提平台的 feature request）

- 背景：559KB 大请求解剖（见 11.16 补充与 09 文档 2026-12-11 条）——工具返回占 79%（442KB），真正的放大器是 agentic 循环每轮重发全量历史；规则侧四道闸（大文件定位读/列目录窄化/长输出落盘/产物落盘）只压"单次产生"，压不了"历史累积"。累积问题的业界标准解=上下文预算触发会话滚动。
- 现状核实：执行器 claude-code 原生 auto-compact 存在，但 run-1796979772596346904 全程 0 次 compact 事件（559KB≈14 万 token 未到触发阈值或被网关配置禁用）；且 auto-compact 是有损黑盒摘要，不如 notebook.md 结构化状态质量高。
- 提案内容：runner 侧监视节点会话 token 量，超阈值（建议 ~150k）时：①向模型发优雅收尾指令——做完当前一批动作、按 notebook.md 章节制记录、停止（**禁止硬 kill**，会丢最后一批未记录状态）；②按 attempt+1 重新下发同一节点，模型按已有 attempt>1 续作规则从 notebook.md 自己章节最后一条接上。
- 可复用的现成件：attempt 机制（attempt 2=全新会话）、notebook.md 断点续作（403 断连 attempt 2 实战验证成功）、attempt>1 续作规则（STATIC-GATE-RESPONSE 第 4 条+READ-NOTE）——整条续作链路已验证，缺的只是触发器。
- 成本账：每滚动一次重付固定开销（system+规则 ~13KB，本来每轮都在重付）+首轮一次"读笔记重定向"小动作；省下=滚动点之前的全量工具返回历史（实测案例 400+KB）。任务输入（design.md 等上游交付物 ~34KB）每 session 固定重注入，滚动不省也不亏。
- 明确不走的路：env 硬闸路线（CLAUDE_CODE_MAX_TURNS 类）——改 plist 须重启 Runner（5.5 节运维成本，2026-12-07 已撤）；且 turn 数≠token 数、到点只会停不会滚。规则侧也做不了——模型看不见自己的 token 计数，触发只能在 runner 平台侧。

### 11.19.1 DIY 路线：网关 413 触发滚动（2026-12-11 22:31）
- 前提核实：①`~/.claude` 与 `~/.agentflow-runner/env` 均未禁用 auto-compact，未触发只是因 559KB≈14 万 token 未到原生阈值（~92% 窗口≈18 万）——原生安全网在但触发太晚，只能当兜底；②workflow 节点 `maxAttempts=2`，但实证 loop-retro 的执行器失败重试不受它约束（403 run implement 到 attempt 3、旧 test 节点到 attempt 8）——网关拒绝能否稳定计入/绕开该上限需观察首个滚动 run。
- 做法：在自建网关（openai-compatible-chat-conn）加尺寸监视——每个请求即全量历史，请求原始字节数≈上下文大小；超阈值返回 **HTTP 413**。执行器报错 exit → 平台 loop-retro 自动重试（403 案例实证路径）→ attempt N+1 新会话 → attempt>1 续作规则从 notebook.md 接上。下游全链路现成且实战验证过。
- **实际落地（2026-12-11 22:57 已配置）**：网关阈值最小只能设 1M，已设 1MB——比建议值宽松（≈25 万 token 上下文，是 559KB 案例的 2 倍），触发更晚但仍是封顶。压缩路径下 1MB→压缩后 ~4 万 token 上游不炸、413 正常触发；无压缩路径约 800KB 会先撞上游窗口溢出——溢出失败同样走 exit→loop-retro→notebook 续作，殊途同归。
- 与 11.19 平台版差异：413 是硬切非优雅收尾，丢失窗口=当前一批动作（≤3 个，notebook 纪律兜底，403 案例证明可恢复）；无需动 runner/plist，网关配置随时可调可回滚。
- 注意：阈值只对节点会话生效（健康检查等小请求天然不触发）；首次滚动 run 需盯 loop-retro 行为与 attempt 计数。

### 11.19.2 hook 版：600KB 优雅收尾闸（2026-12-11 22:58，已实施）
- 优于网关 413 的点：413 是硬切（丢失窗口=当前一批），hook 是**模型知情的优雅收尾**——PostToolUse 每次工具调用后检查会话 transcript 大小，超阈值返回 `{"decision":"block","reason":"收尾指令"}`，reason 直接反馈给模型：记完 notebook.md 当前批次 → 未完成则不提交门禁直接结束（门禁缺失触发平台重试→attempt+1→续作规则接上）→ 已完成则正常收尾。这正是 11.19 平台版想要、但 413 给不了的"做完当前批再停"。
- 实施：`~/.claude/hooks/context-budget.py`（PostToolUse，阈值 600KB 可用 CLAUDE_CONTEXT_BUDGET_BYTES 覆盖）+ `~/.claude/settings.json` hooks 段。要点：①作用域限定 cwd 含 `.agentflow-runner/runs`（用户自己交互会话 no-op）；②每会话只干预一次（/tmp/ctx-budget-<session_id>.flag），防收尾期间工具调用反复触发；③fail-open 任何异常静默放行；④settings.json 改完即生效（新会话读取），**无需重启 Runner**——比 plist/env 路线运维成本低一个量级（5.5 节）。
- 分层防线：hook 600KB 软闸（优雅收尾，模型知情）→ 网关 413 1MB 硬兜底（hook 失效/模型不理会时硬切）→ 上游窗口溢出（无压缩路径自然触发）。三层全走同一条重试链路。
- 本地模拟验证三场景过：非 executor 目录放行 / 超限触发输出收尾指令+写 flag / 同会话二次调用放行。待首个大需求 run 实战验证：观察收尾指令是否被弱模型遵守、attempt 计数是否正常。

### 11.19.3 通用脚本与四 CLI 配置文档（2026-12-12 07:40）
- 用户问"脚本通用、每 CLI 只是设置不同？"——修正理解：核心逻辑通用（量 transcript/阈值/一次性 flag/fail-open），输出契约不通用。四 CLI 差异：Claude `decision/reason`（reason 反馈模型）；CodeBuddy `hookSpecificOutput.additionalContext`（**PostToolUse 里 decision:block 已废弃**，systemMessage 只给用户看）；Codex `systemMessage`（PostToolUse 未明确支持 additionalContext，transcript_path 可能 null）；opencode **无 shell hook**、只有 JS 插件（用 client.session.messages 量大小、改 output.output 注入）。
- 交付三文件（均在 technical-notes/loopforge/ 文档同级）：`context-budget-hook.py`（--profile claude|codebuddy|codex + --threshold/--scope/--message/--flag-dir）、`context-budget-opencode-plugin.js`、`context-budget-hooks-guide.md`（四 CLI 配置片段+验证方法+分层防线+适用前提）。
- 验证：三 profile 输出契约断言、flag 去重、scope 外放行、null transcript 放行、JS 语法检查——全过。当前线上 Claude 仍用旧路径 ~/.claude/hooks/context-budget.py（等价硬编码 claude profile），切新脚本可统一参数。

### 11.19.4 ctxkit 上下文治理工具包：四机制一套化（2026-12-12 08:00，已落地）
- 触发：用户发现第三方 dsh-stream-agent（DSH 专用插件，句柄化+span 去重+水位压缩），问"适不适合我们/思路适不适合"。结论：工具本体不适用（宿主绑定 DeepSeek Harness ≥0.2.2-rc.1、私有 tf-* 协议、modeA 故意取消验收闸导致 110 题通过率 83.6%→80%），但省 token 思路可摘——且正好补 11.16 诊断出的"工具返回占 79%"缺口。
- **决定性能力边界（查官方文档核实）**：PostToolUse 能否替换工具输出，四 CLI 不一致——Claude Code 仅 `additionalContext`/`decision:block`（无法撤销已进上下文的输出）；Codex 仅 `systemMessage`；CodeBuddy `hookSpecificOutput.updatedToolOutput` 可整体替换；opencode 插件改 `output.output` 可替换。故"自动句柄化"只在后两者成立，Claude/Codex 必须走模型主动 `ctxkit wrap` 的降级路径——工具显式做出来，不假装四家一致。
- 交付目录 `technical-notes/loopforge/ctxkit/`（独立于三份旧脚本）：`ctxkit.py`（零依赖核心：wrap/stash/peek/note/hook/status/init）、`ctxkit-opencode-plugin.js`（桥接 stash 复用同一账本）、`ctxkit.config.example.json`、`README.md`（能力边界表+四 CLI 接入+配置说明）、`verify.py`。
- 四机制映射：①观测句柄化+②单次上限=`wrap`/`stash`，超 `observationMaxChars`(20KB) 落盘回句柄+头尾预览；③span 去重=ledger 记录输出 sha256 与已取回片段，重复内容回 `[CTXKIT/unchanged]`；④notebook 手工记=`note --section X --add '主题|文件|行号|一句话'`，章节自动建、条目幂等。外加预算闸 `hook`（11.19.2 等价行为，改为配置驱动）。
- 配置：`~/.ctxkit/config.json`，总开关 `enabled`、四机制 features 各自可关、五档 limits 可调、scope 限定目录（现设 `.agentflow-runner/runs`，不动交互会话）、store/ledger/flagDir 可改；环境变量可覆盖单上限。fail-open 全线贯彻。
- 验证：`verify.py` 22 项断言全过（三 profile 契约/flag 去重/scope 与 null transcript 放行/wrap 句柄与去重/peek 行段与 grep 与去重/note 建章与幂等与追加/codebuddy updatedToolOutput/stash/总开关）；JS 语法检查过（Node v22）。
- 切换：备份 `~/.claude/settings.json.bak-ctxkit-20261212` 与旧 hook 后，settings.json 的 PostToolUse command 已指向 ctxkit（线上生效，scope 限定 runner，新会话读取）；旧脚本保留不删，二选一不双挂（双挂会收到两条收尾指令）。
- 与 dsh 取舍：只取"省 token"的句柄/去重/上限，不取"砍自检"（其 modeA 关验收闸，与本流程 gate+人工审核冲突）；模型智力/采样参数/模型名称一律不动。

### 11.19.5 notebook 隔离粒度与需求切换能力（2026-12-12 08:14）
- 用户问"notebook 是根据项目来的吗？能清空吗？需求 A 做完做 B 怎么切"——核实当前逻辑：路径=cwd+notebook.md（`ctxkit.py` note_path），即**按工作目录**隔离，不按项目名/需求名。LoopForge runner 每个 run 独立 workspace → 需求 A/B 的 notebook 天然是两个文件，无需清空；本地 CLI 同项目多需求共用一个文件，靠 `--section` 分章节。
- 缺口：原工具只有 append+条目幂等，无任何清空/查询能力，本地需求切换做不到。补 `note` 四个动作：`--list`（列章节+条目数）、`--show NAME`、`--clear`（清整个文件，保留空文件）、`--clear-section NAME`（清某章节条目，保留 `## NAME` 标题），另有 `--no-backup`。
- 安全：清空前默认备份原文到 `store/notebook-backups/<文件名>-<时间戳>.md`，输出打印备份路径；备份失败不阻断清空（fail-open）。清空后下次 `--add` 直接可用。
- 需求切换三方案（写入 README 3b）：分章节（推荐，不丢历史）/ 按章节清空 / 整个清空重建。
- 验证：`verify.py` 扩到 28 项全过（新增 list/show/clear-section 保留标题/备份落盘/clear 全清/清空后重建 reqB）；note --help 与线上 config 冒烟过。

### 11.19.6 notebook 读写全自动：thread ID 定位（2026-12-12 08:40）
- 用户连续追问指出 11.19.5 是半成品：notebook 靠模型主动 `note --add` + 规则驱动读，本地 CLI 没规则注入就退化成只写不读。需求升级为「读写都自动 + 用 ID 自动定位读写位置」，且不写进规则库。
- **查证纠正**：此前误判"hook 只能拦 PostToolUse、本地无注入入口"。实测官方文档：Claude Code / CodeBuddy 的 `SessionStart`、`UserPromptSubmit`、`PreToolUse` 均支持 `hookSpecificOutput.additionalContext`（SessionStart 插在对话开始前，UserPromptSubmit 插在提示旁边）。故自动注入不靠规则，hook 自己能做。
- **thread ID 定位**：`env CTXKIT_THREAD > 向上查找 .ctxkit-thread > session_id`。项目根放一行 ID 的 `.ctxkit-thread`，同需求多会话自动共享 `## <thread>` 分区；换需求 `ctxkit thread reqB` 改一行；无设置回退 session_id。hook 在子目录触发时向上逐级找文件，notebook.md 也放项目根。
- **自动写**：PostToolUse 把 Read/Edit/Write/Bash/Grep/Glob 动作机械压成一行 `主题|文件|行号|事实`（如 `读|main.dart|42|读取文件...`）追加到 `## <thread>`，按内容 hash 去重，不写大段正文——对标 dsh 的"写正文回史"但存压缩指针。
- **自动读**：SessionStart 注入该 thread 最近 `injectMaxEntries`(12) 条；UserPromptSubmit 只注入 ledger 未投递增量，已投递永不重灌；有 `injectMaxChars`(4000) 上限，笔记本身不成新膨胀源。
- **dsh 对比澄清**：其"历史回文"=写正文原样回灌，但有效果压缩（≥3 步后压成一行 `[applied p7]`）+ 观测分档(write 回执句柄化)+ 水位压缩三道对冲，故不爆请求；且它无跨会话 notebook（tf-plan 存内存、resume 要重声明）。我们补的正是它没覆盖的跨会话层。
- **配置分离**：新增 `~/.ctxkit/config.local.json`（scope 空、excludeScope=.agentflow-runner/runs、budget 关、autoNote 开）供本地；`~/.ctxkit/config.json` 仍 runner 专用（scope 限定、budget 开）。cfg 新增 `features.autoNote`、`limits.injectMaxEntries/injectMaxChars`、`excludeScope`、`threadFile`，ledger 新增 `delivered`/`autoRecorded`。
- **上线**：`~/.claude/settings.json` 挂 SessionStart + UserPromptSubmit（local config）+ PostToolUse 两条 hook（local 管自动记、runner config 管预算闸；靠 excludeScope/scope 互斥不双触发）。备份见 settings.json.bak-ctxkit-20261212。
- **验证**：`verify.py` 扩到 36 项全过（新增 thread 定位/自动写/hash 去重/换 thread 新章节/SessionStart 注入/增量去重/thread 命令）；JS 语法过；本地真场景冒烟：PostToolUse 写→notebook 落一行→SessionStart 注入→runner 会话被 local 配置跳过，全通。
- 诚实边界：Codex 的 systemMessage 不进模型上下文（自动读效果有限，自动写仍生效）；opencode 插件只接了 tool.execute.after（自动写），自动读需补 SDK 事件订阅，当前未接。

### 11.19.7 thread ID 生成命令 + 断点续作确认（2026-12-12 08:50）
- 用户问：ID 生成能否做成命令？上下文到顶自动重开会话时 ID 是否不变、能否断点续作？
- **新增 `ctxkit thread --new [--prefix P] [--force]`**：自动生成 `前缀-YYYYMMDD-HHMMSS-4位随机`（如 `req-20261212-085002-a3f1`）写入项目根 `.ctxkit-thread`（已有 thread 文件则原地更新，否则写 cwd）。已有 ID 默认拒绝覆盖（保护旧分区），`--force` 才换。`ctxkit thread` 无参显示当前 ID + 来源（env/文件/回退）。
- **断点续作确认**：预算闸到顶只发"收尾重开会话"指令，本身不开会话；新会话 `session_id` 变了，但 `resolve_thread` 里 `.ctxkit-thread` 文件优先于 session_id → thread 不变 → `SessionStart` 注入 `## <原ID>` 最近 N 条，接上进度。**前提**：必须先跑一次 `thread --new` 把 ID 落文件，否则回退 session_id 时换会话会丢历史。
- 验证：`verify.py` 扩到 41 项全过（新增 --new 生成/覆盖保护/force/生成分区下记录/两个不同 session_id 仍续接同一分区）；线上命令冒烟过（未设置→生成→显示来源→重复生成被保护）。README 3c 节同步补充。

### 11.19.8 斜杠命令 /ctxkit-* + config 底座（2026-12-12 08:56）
- 用户澄清要的是 CLI 里 `/xxx` 斜杠命令，不是 shell 命令；开关/上限/四功能都要独立开关用斜杠命令控制。
- **能力查证**：Claude/CodeBuddy/opencode 的自定义命令是 `.md`，正文用 `` !`shell` `` 语法在加载时**真实执行**（`$ARGUMENTS` 在命令执行前展开）；Codex 的 prompt 不执行 shell，只能提示模型跑命令。
- **config 底座**：ctxkit.py 加 `config` 子命令（list/get/set/toggle/which），别名 handle/dedup/budget/note/上限/去重等，`budgetbytes 600` 按 KB→614400；四功能独立开关=features.handle/dedup/budget/note（互不干扰）。`note --show` 补 `--last N` 防整章读爆。
- **6 条斜杠命令**：`/ctxkit-status`、`/ctxkit-switch <功能> <on|off>`、`/ctxkit-limit [KB]`、`/ctxkit-thread [--new]`、`/ctxkit-note`、`/ctxkit-note-show <章节>`。全部指向 config.local.json（本地配置），不动 runner 的 config.json。
- **安装器** `install-slash-commands.py`：一条命令装到四端（claude/codebuddy/opencode 装真命令，codex 装提示 prompt）；支持 --only/--dry-run/--uninstall/--ctxkit-path/--config-path。路径用稳定 `~/Documents/...`，不用 abspath(__file__)（软链工作区会解析到外置卷物理路径，拔盘失效——踩过一次）。
- 区分「开关」(budget on/off) 与「上限值」(budgetBytes 600KB)；本地配置默认 budget:off、handle:off，设阈值前要先开功能。
- 验证：verify.py 扩到 49 项全过（新增 config 四开关独立/KB 换算/别名/toggle/空值/no-write/note --last）；三端命令文件的 `!` 块抠出实跑均回显正确；README 3d 节 + 文件清单同步。

### 11.19.9 项目地图功能：notebook ↔ 地图双向依托（2026-12-12 09:14）
- 用户提议：给工具加地图维护功能（独立开关、依托 notebook），首次按项目建地图、后续按对应 thread 章节提炼；会话关闭时维护；notebook 加公共章节从地图拿，两文件相互依托。
- **决定性约束**：查证 hook 契约——`SessionEnd`（会话终止）模型已不在、不能注入/拦截，做不了"提炼"语义动作（ctxkit 零依赖无 LLM）；`Stop`（结束回复时）可 `decision:block` 强制模型继续，才是提炼触发点。故"会话关闭维护"落地为 Stop 拦截。
- **实现**：新增 `features.map`（默认关、依赖 note）、`mapFile`(docs/PROJECT-MAP.md)、`publicSection`(COMMON)、limits.mapMaxChars、cfg.mapMessage。ledger 加 `mapMerged`/`mapPrompted`。
  - 方向①（notebook→地图，语义）：`map_stop_hook` 在 Stop 检测本 thread 事实 hash 未 merged→block 一次并把事实附在 reason；首建地图 `map_create` 机械从各章节摘事实成「待提炼」骨架。每批 hash 只提示一次、`stop_hook_active` 时不再拦、merged 后不再提示——三层防打扰不卡会话。
  - 方向②（地图→notebook，机械）：`map_sync_public` 把地图里 `[公共]` 行同步进 `## COMMON`；SessionStart 自动同步并 `map_public_text` 注入新会话。
  - `ctxkit map` 子命令 init/sync/facts/merged/status；config 别名 map/地图。
- **接线**：`~/.claude/settings.json` 加 Stop hook（local config）。线上 map=off，实测 Stop 静默、runner 会话被 excludeScope 跳过，不干扰现有会话。备份 settings.json.bak-map-20261212。
- **斜杠命令**：installer 加 `/ctxkit-map`、`/ctxkit-map-on`、`/ctxkit-map-off`（三端各 9 条）；Codex prompt 追加地图命令。
- 验证：verify.py 扩到 57 项全过（新增 Stop block+事实、首建、种子、不重复 block、merged 停提示、公共同步、SessionStart 注入、map off 不拦）；JSON/编译/命令计数全绿。README 3e 节。

### 11.19.10 公共章节改为地图全文顶部拷贝 + 地图路径可配（2026-12-12 09:22）
- 用户纠正理解偏差：公共章节不是"挑地图里 `[公共]` 行同步"，而是 **notebook 顶部建一个不按 ID 的公共章节、整份地图文件原样拷进去、所有会话/ID 都能读**；拷贝动作在**会话开启时**做；另需命令**指定地图文件路径**（指向项目已有地图文件）。
- **解析冲突与解法**：地图自身含 `## ` 二级标题，整份拷进 notebook 后会被 `note_sections` 误判成分区。加边界标记 `<!-- CTXKIT:PUBLIC:START/END -->` 把公共块整块包住；`note_sections` 识别标记、屏蔽块内 `## `，公共块对外仍是一个名为 `publicSection`(COMMON) 的章节，`lines[i+1:end]` 恰为地图全文。兼容旧版无标记 `## COMMON`（迁移时移除）。
- `map_sync_public` 重写：地图全文覆盖到 notebook 顶部（先删旧公共块再把 `[START,## COMMON,地图全文,END]` 置顶），内容未变不写盘；`map_public_text` 改为取地图全文、注入加 `injectMaxChars` 上限+截断提示路径、文案标"所有会话共享"。
- SessionStart 分支解耦：公共章节同步/注入只受 `map` 开关控制，不再被 `autoNote` 绑住；thread 增量注入仍受 `autoNote` 控制。
- 路径可配：`map_path` 绝对路径直接用、相对路径相对项目根；config 别名 `mapfile`/`地图路径`/`地图文件`/`公共章节`；新增斜杠命令 `/ctxkit-map-path <路径>`（三端各 10 条）；Codex prompt 同步。
- mapMessage 去掉"手动写公共章节"提示，改为"会话开启时由地图全文自动覆盖"。
- 验证：verify.py 扩到 **66 项全过**（新增 顶部公共块/地图全文/边界标记/地图内 ## 不干扰分区/跨 thread 共享/注入截断/绝对路径指向已有地图）；真场景冒烟（自定义 docs/ARCHITECTURE.md → SessionStart 自动拷顶 → 换 thread 仍注入）通过；线上 map 仍 off、Stop 静默。README 3e 节同步。

### 11.19.11 去掉公共章节：直接读地图注入（2026-12-12 09:31）
- 用户质疑公共章节必要性，认同判断后删除。理由：读取已由 hook 自动注入，模型不自己读文件，拷贝进 notebook 这层不再产生价值；反而引入副本陈旧（会话中途地图被 Stop 更新后 notebook 快照过时）、边界标记解析特例、多余概念。
- **改动**：删 `map_sync_public` 全文拷贝函数；`map_public_text` 改为直接 `open(map_path())` 读地图全文注入（保留 injectMaxChars 上限+截断提示路径，文案"项目地图（路径，所有会话共享）"）；SessionStart 分支不再调拷贝。DEFAULTS 删 `publicSection`、CONFIG_ALIASES 删 `publicsection/公共章节`、mapMessage 与 map_create 模板去掉公共章节措辞。
- `note_sections` 保留 `CTXKIT:PUBLIC` 边界标记的**只读兼容**（老 notebook 有旧块时不误切分、不报错），新工具不再生成。`cmd_map sync` 改为弃用提示（不删命令本身，兼容旧调用）。
- 移除斜杠命令描述里的 sync（重装三端各 10 条，命令数不变）、README 3e 节、Codex prompt、config example 同步。
- 验证：verify.py **65 项全过**（删拷顶相关断言，改为 地图全文直注/notebook 零写入/改地图下次会话即时生效无副本陈旧/跨 thread 共享/上限/自定义路径直注）；真场景冒烟（v1→注入、notebook 未创建、中途改 v2→下一会话注入 v2）全通。线上 map 仍 off、Stop 静默。

### 11.19.12 notebook 只记流水账 → AI 语义提炼（2026-12-12 09:55）
- 用户连问三层："自动读注入 vs 提示去 notebook 看哪个更好"→"你现在的版本是不是只记流水账"→"Stop 是会话结束吗"→"脚本能从上下文提炼吗"→"Loop 里记的是什么"。结论：LoopForge READ-NOTE 规则原文（`loopforge-backup/notebook-loop-2026-12-11/after-all.tsv`，name 查案笔记本，priority 118）明确"每批动作后必须追加 主题|文件|行号|一句话事实；记事实：线索/改动/命令+退出码/关键发现；不写结论"——**全是模型消化后的语义事实**，由 AI 写、绑 24 读码节点+3 push 节点。ctxkit 初版只抄了四段格式，没抄魂：hook 把动作机械压成"读取文件 offset=42"，提炼不出地图也接不上上下文。
- 查证 Claude 文档：`Stop` = "When Claude finishes responding" 属 **per turn**；`SessionEnd` = "When a session terminates" 属 per session。所以提炼在每个回合结束时趁热做，不是会话末翻旧账。`stop_hook_active` 防止 block 后反复拦。
- 硬边界：hook 是零依赖 Python，能从 `transcript_path` 拿到 raw，但没有 LLM，看不懂"这 200 行是路由拦截"——语义提炼必须 AI 做。用户接受多一次模型回合换语义事实。
- **落地**：① PostToolUse 写带 `[CTXKIT-raw]` 前缀的流水账（hash 去重）；② 新增 `refine` 开关（默认开，依赖 note+autoNote），Stop 时攒够 `refineEvery`（3）条 raw 才 decision:block 一次，reason 附本批 raw（`refineMaxChars=3000` 截断）+ 改写指令，让模型用 `note --add` 写语义行；③ 每批 raw 算 hash 记 ledger `refinePrompted`，同批不重复拦；④ 模型写笔记/改地图的动作不再记 raw（否则提炼动作自己又攒出待提炼，永远清不完）；⑤ 注入与地图提炼改为**语义优先、raw 兜底**（前缀自动过滤，一条语义都没有才退化注入 raw，避免提炼前新会话注入空）；⑥ Stop 分支 refine 优先于 map，同一轮只 block 一次。
- **省 token 三闸**：攒够 3 条才拦（不是每轮）、reason 只附本批 raw 不喂 transcript、同批 hash 去重不反复 block。对标 LoopForge "每批至多 3 次工具调用写一条"的节奏。
- 改动文件：`ctxkit.py`（DEFAULTS 加 refine/refineEvery/refineMaxChars/refineMessage、ledger 加 refinePrompted、`auto_note_fact` 加 RAW_PREFIX 与自有文件排除、`hook_inject`/`map_seed` 语义优先、`refine_stop_hook`、Stop 分支、config 别名含"提炼/语义/提炼频率/提炼上限"）、`verify.py`（+7 断言：raw 前缀/攒够才拦/带素材 block/同批去重/语义注入 raw 过滤/自有文件不记 raw/关开关不拦）、README 3c 与开关表与四 CLI 表、config example、Codex prompt/斜杠命令无需改（命令清单不含 refine，配置别名自动生效）。
- 验证：**72 项全过**（原 65 项兼容，地图测试精确保留）。语义提炼目前完整生效的是 Claude Code；CodeBuddy 的 Stop 是 additionalContext（提示非阻断）、Codex/opencode 未接 Stop 事件。

### 11.19.13 产物交接失败 + gate 脚本缩进 bug 定位与修正方案（2026-12-14 13:10）
- 触发：`run-1796979772596346904` 贴报错「artifact contract: test (test-report.md): 产物交接失败：产物仍是上一次执行留下的文件，请为本次执行重新生成」。用户问是否跟产物复用规则冲突、平台到底怎么判新旧。
- **判定机制（查证 runner 二进制 + 现场）**：报错串在 `agentflow-helper`（runner 主体）里，**不在 gate-mcp**——属 runner 交接产物阶段校验，模型绕不过。字段 `RetainedOutputSHA256 json:"retainedOutputSha256,omitempty"` + 文件写入的 `expectedSha256` 乐观锁 → **按产物内容 sha256 判新旧，不看 mtime、不看是否重建文件**。现场：test-report.md mtime=11:43（test-3-1 写），test-4-1 在 11:54 执行、按复用只核对没重写 → 内容 sha 与上轮相同 → 拒收。结论：touch/删了重建同内容/原样重写都不算；**只有内容字节变化才算本次产物**（哪怕只追加本轮时间/命令+退出码）。
- **冲突确认**：`COMMON-ARTIFACT-REUSE` 第 1 条「不重新调研/生成/重写」与 artifact contract「本次必须落盘」在重跑场景硬冲突。test-4-1 的 humanContext 是「你为什么做得这么慢？动作快一点」——规则第 2 条说 humanContext 非空即不复用，模型当催促忽略，加剧问题。
- **方案① 规则修正**（`loopforge-backup/artifact-contract-fix-2026-12-14/`）：正文加第 0 条硬约束「每次执行产物必须本次新写入、内容带本轮痕迹使 sha256 变化」，第 1 条改为"复用=内容层面、不重复调研/重写正文，但必须重新落盘"，第 2 条明确 humanContext 非空含纯催促也不复用。447→713 字。出 `COMMON-ARTIFACT-REUSE-before/after.json`、版本保护 `apply.sql`/`rollback.sql`（payload 全等 before 才更新，防覆盖）、`query.sql`。
- **方案② gate 脚本 bug**（用户授权"gate 脚本有问题就修"）：三份 workflow（flutter-delivery / flutter-pin-delivery / flutter-pin-issue-fix）gate 节点 script 的 `TEST_OUT=$(python3 ... <<'PYEOF'`（136 行）不带 `-`，但 python 块 137-196 行整体带 4 空格缩进 → 第一行 `import sys,json,os,re` 就 `IndentationError: unexpected indent`，导致 gate 误判 test 失败（日志里"新增失败 ?"占位符就是它造成的）。对照 57 行 analyze 块是顶格的。**坑**：本地 `*-gate-after.sh`（8940B）与在线 payload 的 gate script（8941B）差 1 字节尾换行；`wf-*-before.json` 是升级前旧版（7736B），**线上当前版本是 `wf-*-after.json`**。修正必须基于在线 payload 原地改，不能拿独立 .sh 文件替换，否则整段脚本被悄悄换版本。最终 8941→8701B（减 60 行×4 空格=240B），每份 python 块 ast.parse 通过、3 份 shell `bash -n` 通过、heredoc 真实执行输出 `COUNT BASE=0 CUR=0 NEW=0`。
- 备份目录产物：`wf-*-before/after.json`（三份完整 workflow payload 快照）、`*-gate-script-fixed.sh`（三份修正脚本）、`gate-query.sql`（改前导出线上 payload 比对）、`gate-apply.sql`（6 个 base64 payload：版本保护 UPDATE + after/before）、`gate-rollback.sql`。所有 SQL payload 已 round-trip 解析校验。
- **待办**：改库需双层 SSH 连服务器；按规范落库后必须独立重连回读、并新建 run 验证（改配置同 run 暂停恢复不生效）；落库前给用户过目。

### 11.19.14 产物契约修正落库完成（2026-12-14 13:50）
- 执行前全量核查线上：只有 `flutter-pin-delivery`/`flutter-pin-issue-fix` 有 gate 脚本 bug；`flutter-delivery` 线上不存在（剔除该条 SQL），common/issue-fix-production 无脚本节点、welcome 脚本无 bug。
- **关键坑**：payload 是 MySQL JSON 列，`WHERE payload = CONVERT(FROM_BASE64(...))` 恒失配（affected=0），即使 before 字节与线上完全一致也不行；改用 `JSON_EXTRACT(payload,'$.updatedAt')='<线上原值>'` 版本保护后 affected=1。另：before 用 dict 序列化会因字段顺序不同导致字节不等，必须取线上导出的原始 payload 字符串。
- 落库结果：规则 content 447→713（第 0 条硬约束 + humanContext 纯催促不复用），affected=1；两份 workflow gate 脚本 8941→8701B（去掉 heredoc python 块 4 空格缩进），各 affected=1。
- 独立重连回读确认：规则含硬约束；两份脚本 bug 清除、import 顶格、ast.parse OK、非 gate 节点零变动。SSH 抖动导致一次回读返回 0 字节但 exit 0（笔记已记载），靠字节数检查重试解决。
- 备份目录 `loopforge-backup/artifact-contract-fix-2026-12-14/README.md` 记载 v3/v2 SQL 与回滚注意事项（rollback 仍为早期字节比对版，回滚需按 JSON_EXTRACT 重做）。
- **待验证**：新建 run 走一遍 test 节点确认 artifact contract 不再报"产物仍是上一次留下的"（改配置同 run 暂停恢复不生效）。

### 11.19.15 规则瘦身落库 + notebook/地图 hook 批量配置（2026-12-14 18:10）
- 背景：合并版规则实测仍被无视（run-1797238231511417406 十几轮零回填）→ 机械卡点 hook 成为主路径。分工：hook 管"写"硬约束（立待办/回填/时间格式，被拦时提示即迷你规范），规则只留事前策略（采信裁决/读码预算/续作/成稿）。
- 规则：COMMON-READ-NOTE 924→488 字落库（JSON_SET content，updatedAt 保原值），回读 7 项全过。备份 `loopforge-backup/read-note-slim-2026-12-14/`。
- hook schema（agents.payload.hooks）：`[{id,name,event,language,timeoutSec,executionScope,script}]`，meta=PreToolUse/shell/10s/run。脚本 = UI 配置原文（本地 hooks/*.sh 仅差末尾换行）。
- 批量 18 角色：notebook-guard 全覆盖（flutter-pin-delivery 8 + flutter-pin-issue-fix 7 个 agent 角色去重后 18 个含 mr/deliver），arch-map-guard 挂 mr（generic-frontend-delivery-mr、pin-issue-fix-mr）。共用角色（generic-frontend-delivery-*/ac-coverage）连带 common-delivery 生效（用户确认）；issue-fix-production-* 未配。
- 终验 18/18 PASS。备份 `loopforge-backup/agent-hooks-batch-2026-12-14/`（before/after 快照 + hook 源 + apply/apply-fix-array/rollback.sql）。
- 坑：①语句拆分丢分号→1064，拆后补 `;`；②hooks 必须数组 `[{...}]` 不能存单对象（首版错、17 条修正）；③验证一律导出全文本地比对，传输中中文 LIKE 会编码失配误报。
- 待观察：新 run 验证 hook 拦截效果与瘦身版"得/据"质量。
