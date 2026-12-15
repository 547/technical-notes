# ctxkit：上下文治理工具包（2026-12-12）

把观测句柄化、span 去重、单次上限、notebook 记忆四件事，做成**一套可开关、可设上限、跨 CLI 复用**的工具。一个零依赖 Python 脚本为核心，四种 CLI 各有一层薄适配。

> **2026-12-12 08:40 升级：notebook 读写全自动。** 早期版本只有手动 `note --add`，模型要知道"当前是哪个需求、该读哪段"——那是半成品。现在改为 thread ID 自动定位 + hook 自动记/自动注入，模型什么都不用管。详见第 3c 节。

## 0. 先说清楚能力边界（决定了形态）

实测各 CLI 的 PostToolUse 契约（2026-12-12 查官方文档）：

| CLI | 能替换工具输出？ | 句柄化如何生效 |
|---|---|---|
| Claude Code | ❌ 只能 `additionalContext` / `decision:block` | **模型主动** `ctxkit wrap`；hook 只做预算闸 |
| Codex | ❌ 只有 `systemMessage` | 同 Claude，主动 wrap；hook 只做预算闸 |
| CodeBuddy | ✅ `hookSpecificOutput.updatedToolOutput` | 超大 `tool_response` 由 hook **自动**句柄化 |
| opencode | ✅ 插件改 `output.output` | 插件调 `ctxkit stash` **自动**句柄化 |

这是旁路 hook 与 dsh 那种「接管 harness 的插件」的本质差别：Claude/Codex 上工具输出已进上下文，hook 无法撤销，只能靠模型主动用 wrap。工具把这个降级路径**显式做出来**，而不是假装四家一致。

## 1. 文件

| 文件 | 用途 |
|---|---|
| `ctxkit.py` | 核心，零依赖：`wrap / stash / peek / note / thread / config / hook / status / init` |
| `install-slash-commands.py` | 安装 `/ctxkit-*` 斜杠命令到四端（可重装/卸载/预览） |
| `ctxkit-opencode-plugin.js` | opencode 适配：调 `stash` + 预算闸 |
| `ctxkit.config.example.json` | 配置样例（所有开关与上限都在这） |

配置查找：`--config` > `CTXKIT_CONFIG` > `~/.ctxkit/config.json` > 内置默认。
单个上限可用环境变量覆盖：`CTXKIT_OBSERVATION_MAX_CHARS`、`CTXKIT_PEEK_MAX_CHARS`、`CTXKIT_BUDGET_BYTES` 等（键名大写）。

## 2. 配置：开关与上限

```bash
python3 <目录>/ctxkit/ctxkit.py init          # 生成 ~/.ctxkit/config.json
python3 <目录>/ctxkit/ctxkit.py status        # 看当前生效值
```

`ctxkit.config.example.json` 里的关键项：

- `enabled`：总开关，false 则所有命令 no-op（wrap 原样透传）。
- `features.handle / dedup / note / budget`：四个机制各自可关。
- `limits.observationMaxChars`（默认 20000）：wrap/stash 超过则落盘回句柄。
- `limits.peekMaxChars`（12000）：单次 peek 取回上限。
- `limits.previewLines / previewChars`：句柄预览头尾行数与字符上限。
- `limits.budgetBytes`（614400=600KB）：会话预算闸阈值。
- `scope`：cwd 必须含此串才生效；留空=所有目录生效；LoopForge runner 填 `.agentflow-runner/runs`。
- `store / ledger / flagDir / notebook`：落盘位置，均可改。

## 3. 命令

```bash
CT="python3 <目录>/ctxkit/ctxkit.py"

# 包装命令：小输出原样回；大输出落盘回句柄+预览；重复内容回 unchanged
$CT wrap -- bash -lc 'grep -R pattern src/ | head -200'

# 取回句柄：按行段 / 关键词；同一片段第二次取回回 unchanged（span 去重）
$CT peek obs-20261212-080000-1a2b --lines 1:80
$CT peek obs-20261212-080000-1a2b --grep 'error'

# 结构化记笔记：章节不存在自动建，重复条目自动跳过
$CT note --section implement --add '路由重构|lib/router.dart|42|统一走 RouteUtil.build'

# notebook 查/清（清空前自动备份到 store/notebook-backups/）
$CT note --list                       # 列章节与条目数
$CT note --show implement             # 看某章节
$CT note --clear-section implement    # 清空某章节条目（保留标题）
$CT note --clear                      # 清空整个 notebook（保留空文件）
$CT note --clear --no-backup          # 不备份地清空

# stdin 文本句柄化（供 opencode 插件调用，手动也能用）
cat big.log | $CT stash

# 查看/设置开关与上限（斜杠命令的底座）
$CT config                          # 列出四开关 + 所有上限
$CT config set handle off           # 关观测句柄化（别名：dedup/budget/note/上限/去重...）
$CT config set budgetbytes 600      # 上下文上限按 KB 解释 → 600KB
$CT config toggle note              # 翻转 notebook 开关
$CT config get 上限                 # 按别名读单个值
```

## 3b. notebook 是按什么隔离的？需求切换怎么做？

**路径 = `cwd + notebook.md`**（可用 `--file` 改文件名）。所以「按什么隔离」完全取决于 cwd：

- **LoopForge runner**：每个 run 有自己的 workspace（cwd），需求 A 和需求 B 的 notebook.md **本来就是两个不同文件**，天然隔离，不需要清空。这是「run 级笔记本」的设计原意。
- **本地 CLI 同项目多需求**：cwd 是项目根目录，所有需求共用一个 notebook.md，靠 `--section` 分章节。此时需求切换有三种做法：

| 做法 | 命令 | 适用 |
|---|---|---|
| **分章节**（推荐，不丢历史） | 需求 A 记在 `--section reqA`，需求 B 记在 `--section reqB` | 想保留 A 的全程记录 |
| **按章节清空** | `note --clear-section reqA`，然后继续记 reqB | 只要清掉 A 的条目，保留文件与其他章节 |
| **整个清空重建** | `note --clear`（清空前自动备份），再从头记 reqB | 从头开始、A 不再需要 |

清空是破坏性操作，所以默认先备份原文到 `store/notebook-backups/<文件名>-<时间戳>.md`，输出里会打印备份路径；`--no-backup` 才跳过备份。清空章节保留 `## NAME` 标题，方便同名需求重新记录；`--clear` 保留空文件，下次 `--add` 直接可用。

## 3c. notebook 读写全自动（本地 CLI 核心，2026-12-12 08:40）

早期想法是"让模型在规则里写 `note --add`、自己决定读哪段"——那是半成品。现在改为**hook 自动读写，模型零感知**。

### 怎么定位"读哪个章节、写哪个章节"——thread ID

不按需求名（本地会话不一定知道自己在做哪个需求），按 **thread ID**：

```
thread = env CTXKIT_THREAD  >  向上查找的 .ctxkit-thread  >  session_id
```

- ID 存在项目根 `.ctxkit-thread`（一行），**不绑具体会话**——所以会话换了（包括上下文到顶后自动/手动重开），只要还在同一项目目录，读到的还是同一个 ID；
- **生成 ID 用命令**：`ctxkit thread --new [--prefix req]` → 自动生成 `req-20261212-085002-a3f1` 这样的 ID 并写入项目根；已有 ID 时默认拒绝覆盖（保护旧分区），确要换就加 `--force`。`ctxkit thread` 无参显示当前 ID 及来源。
- 换需求就 `ctxkit thread --new --prefix reqB`（或手动 `ctxkit thread reqB`），notebook 自动切到新章节；
- 没设置时回退 `session_id`，即每个会话一个章节——**此时换会话会丢历史**，所以断点续作必须先跑一次 `thread --new` 把 ID 落到文件里；
- hook 从子目录触发时**向上逐级找** `.ctxkit-thread`，notebook.md 也跟着放项目根。

> **上下文到顶 → 断点续作为什么成立**：预算闸到阈值只发一条"收尾并重开会话"的指令（它本身不自动开新会话，开会话是 CLI/平台的事）。新会话用新的 `session_id`，但 `resolve_thread` 的优先级里 `.ctxkit-thread` 文件在 `session_id` 之前——所以 thread 不变 → 读的还是 `## <原ID>` 章节 → `SessionStart` 把该章节最近 N 条注入，接上次的进度。验证见 `verify.py` 的 `new session same ID continues (breakpoint resume)`：用两个完全不同的 session_id，后者仍注入了前者写的 `x.dart` 事实。

### 自动写（PostToolUse）→ 语义提炼（Stop，2026-12-12 09:55）

对照 LoopForge 的 READ-NOTE 规则后发现：它写进 notebook 的每一条都是**模型消化后的语义事实**（"记事实：线索、改了哪些文件、验证命令与退出码、关键发现；不写结论"），而初版本工具只记了**动作流水账**（"读取文件 offset=42"）——格式一样，但流水账提炼不出地图、接不上上下文。现已补齐这一环，分两段：

**第一段 · PostToolUse 记 raw（兜底，零成本）**：每次工具调用后，hook 把动作压成一条带 `[CTXKIT-raw]` 前缀的流水账写进 `## <thread>`：

```
[CTXKIT-raw] 读|main.dart|42|读取文件（offset=42 limit=20）
[CTXKIT-raw] 改|router.dart|-|Edit 文件
```

按内容 hash 去重；**不写大段正文**。模型自己写笔记/改地图的动作不记 raw（否则提炼动作本身又攒出待提炼，永远清不完）。

**第二段 · Stop 让模型改写成语义事实（AI 提炼，`refine` 开关，默认开）**：`Stop` 是 per-turn 事件（每次 Claude 回应完成触发，不是会话结束——那是 `SessionEnd`，那时模型已不在）。hook 攒够 `refineEvery`（默认 3）条 raw 才 `decision:block` 一次，把本批 raw 附在 reason 里让模型改写成：

```
路由方案|router.dart|12|FlutterBoost 在 init 阶段拦截，GetX 只管页面内跳转
```

主题是下游引用键，事实写真正看到/改掉的东西——**这一步必须 AI 做**：hook 是零依赖 Python，能从 transcript 拿到 raw，但没有 LLM，看不懂"这 200 行是路由拦截"，压缩成语义是理解动作，脚本做不了。

**省 token 的三道闸**（来自用户关切）：① `refineEvery=3`——每 3 条 raw 才拦一次，不是每轮拦；② reason 只附本批 raw、`refineMaxChars=3000` 截断，**不喂整个 transcript**（素材本来就在模型上下文里）；③ 每批 raw 算 hash 记进 ledger，同一批只提示一次，不会反复 block。改写成语义行后前缀消失，自动进入下面的注入流程。

> raw 行不必删除：注入和地图提炼都**语义优先、raw 兜底**——有语义事实时 raw 被过滤，一条语义都没有时才退化注入 raw（否则新会话在提炼前会注入空内容）。

### 自动读（SessionStart + UserPromptSubmit）

| 事件 | 注入什么 | 去重 |
|---|---|---|
| `SessionStart` | 该 thread 章节最近 `injectMaxEntries`（12）条**语义事实** | 每次开工都注入（让模型知道历史） |
| `UserPromptSubmit` | ledger 里**未投递过**的增量（语义优先） | 已投递的永不重复灌 |

语义优先、raw 兜底：章节里只要有不带 `[CTXKIT-raw]` 前缀的语义行，就只注入这些；一条都没有才注入 raw。注入走 `hookSpecificOutput.additionalContext`（Claude/CodeBuddy）或 `systemMessage`（Codex），有 `injectMaxChars`（4000）上限，超出提示用 `ctxkit note --show <thread>` 自己看。**笔记本身不会变成新膨胀源**。

### 本地配置（与 runner 分开）

本地日常用单独一份配置 `~/.ctxkit/config.local.json`（`scope=""`、`budget=false`、`autoNote=true`），runner 场景继续用 `~/.ctxkit/config.json`（scope 限定、budget 开）。两者不互相干扰——避免在交互会话里误触发收尾闸。

### 四 CLI 事件支持（已查证）

| CLI | SessionStart | UserPromptSubmit | 自动写 PostToolUse | Stop 语义提炼 |
|---|---|---|---|---|
| Claude Code | ✅ additionalContext | ✅ | ✅ | ✅ decision:block |
| CodeBuddy | ✅ additionalContext | ✅ | ✅ + 输出替换 | ✅ additionalContext（不阻断，模型看到提示） |
| Codex | ⚠️ 仅 systemMessage（不进模型上下文，价值有限） | ⚠️ 同 | ✅ 写仍生效 | ⚠️ systemMessage 仅显示给用户 |
| opencode | 插件 `session.started` / `user.prompted`（需接 SDK 事件，当前插件只做 tool.execute.after） | ⚠️ 未接 | ✅ 写仍生效 | ⚠️ 插件未接 Stop 事件 |

Codex 的 `systemMessage` 只显示给用户、不进模型上下文，所以它的"自动读/Stop 提炼"价值有限；"自动写"不受影响。opencode 的自动读和 Stop 提炼需要在插件里补 SDK 事件订阅，当前版本只做了自动写。**语义提炼目前完整生效的是 Claude Code**（Stop block 强制模型继续改写）。

## 3d. 斜杠命令：/ctxkit-*（2026-12-12 08:56）

不想记 `python3 ... config set ...` 这串命令？四端都有 `/ctxkit-*` 斜杠命令，输入即执行、结果直接回显。底层是各 CLI 的命令文件（`.md`），正文里用 `` !`python3 ...` `` 语法在加载时**真实跑脚本**——不是让模型猜着执行。

| 命令 | 作用 |
|---|---|
| `/ctxkit-status` | 列出四个功能开关 + 所有上限的当前值 |
| `/ctxkit-switch handle off` | 切开关：`handle`/`dedup`/`budget`/`note`/`autoNote`/`enabled` + `on\|off` |
| `/ctxkit-limit 600` | 设上下文上限 600KB（不带参数显示当前值） |
| `/ctxkit-thread --new --prefix req` | 生成新 ID；不带参数显示当前 ID 与来源 |
| `/ctxkit-note` | 列 notebook 分区 |
| `/ctxkit-note-show <章节>` | 看该章节最后 20 条（防整章读爆） |

**四个功能各自独立开关**（都是 `features.*`，互不干扰）：

| 功能 | 开关名 | 关掉的效果 |
|---|---|---|
| 观测句柄化 | `handle` | 大输出不再落盘回句柄，原样返回（wrap / CodeBuddy 输出替换都停） |
| 去重 | `dedup` | 相同内容不再回 `[unchanged]`，重复注入 |
| 上限（上下文预算闸） | `budget` | 到 600KB 不再发收尾指令 |
| notebook | `note` | 自动记 + 自动注入全停 |
| 语义提炼 | `refine` | Stop 不再拦模型改写 raw；raw 仍记录，注入退化为 raw 兜底 |
| 项目地图 | `map` | Stop 不再拦模型沉淀地图；会话开启不再注入地图 |

> 注意区分「**开关**」和「**上限值**」：`/ctxkit-switch budget on|off` 是开/关预算闸这个功能；`/ctxkit-limit 600` 是设它的阈值 600KB。阈值设了但功能关着不会生效——本地配置 `config.local.json` 默认 `budget:off`、`handle:off`（本地无大输出场景），要用就先 `/ctxkit-switch budget on`。

**安装/重装**（命令文件装在个人全局目录，一次安装所有项目可用）：

```bash
python3 <目录>/ctxkit/install-slash-commands.py           # 装到四端
python3 <目录>/ctxkit/install-slash-commands.py --only claude   # 只装 Claude
python3 <目录>/ctxkit/install-slash-commands.py --dry-run       # 预览
python3 <目录>/ctxkit/install-slash-commands.py --uninstall     # 卸载
python3 <目录>/ctxkit/install-slash-commands.py --ctxkit-path <path> --config-path <path>  # 换路径
```

安装目录：Claude `~/.claude/commands/`、CodeBuddy `~/.codebuddy/commands/`、opencode `~/.config/opencode/commands/`（这三端 `!` 语法都真实执行 shell）。路径用稳定的 `~/Documents/...`，不用软链的物理解路径。

**Codex 例外**：`~/.codex/prompts/ctxkit.md` 只列命令清单，prompt 不执行 shell——输入 `/ctxkit` 后由模型去跑其中命令。这是 Codex 的机制限制，不是偷懒。

## 3e. 项目地图：notebook(热) ↔ 地图(稳定) 双向依托（2026-12-12 09:31 去掉公共章节）

和 LoopForge 规则库里 `docs/ARCHITECTURE.md` 是同一套「run 内热缓存 → 跨会话稳定沉淀」逻辑，本地 CLI 化。**独立开关 `map`，依赖 `note`**，默认关。

> 2026-12-12 修订：曾做过「会话开启把地图全文拷进 notebook 顶部公共章节」的方案，已去掉。理由：读取已由 hook 自动注入，拷贝层不再产生价值，反而引入副本陈旧（会话中途地图被 Stop 更新后 notebook 快照过时）、边界标记解析特例、多一个概念。现在直接读地图文件注入，模型零感知。

### 为什么"会话关闭时维护"落地成 Stop 而不是 SessionEnd

查证过 hook 契约：`SessionEnd`（会话真正终止）时模型已经不在，hook 不能注入上下文也不能拦截——**做不了"提炼"这种语义动作**（ctxkit 是零依赖 Python，没有 LLM）。`Stop`（Claude 每次准备结束回复）时模型还在，可 `decision:block` 强制它继续——这才是能触发提炼的点位。所以落地为：

> `Stop` 检测到本 thread 有事实没沉淀进地图 → 拦一次，把本批事实附在 reason 里喂给模型 → 模型做语义提炼、写回地图 → 标记 merged。

### 两个方向

| 方向 | 谁做 | 怎么触发 |
|---|---|---|
| notebook → 地图（语义提炼） | 模型 | Stop 拦截提示（`/ctxkit-map-on` 开后生效）；每批事实 hash 只提示一次，不会反复 block |
| 地图 → 会话（机械直读） | ctxkit | **会话开启（SessionStart）时直接读地图文件全文注入**，不按 thread、不经过 notebook 副本，所有会话共享 |

**为什么不再要公共章节**：读取已由 hook 自动完成，模型不自己读文件，拷贝进 notebook 这层就没价值了；还带来副本陈旧（会话中途地图被 Stop 更新后，notebook 快照过时）、边界标记解析特例、多余概念。现在地图改了下次开会话即时生效。注入受 `injectMaxChars` 上限约束，超了提示去看地图文件本身。notebook 里旧版公共块（`CTXKIT:PUBLIC` 标记）保留只读兼容、不会报错，但不再生成。

地图文件默认 `docs/PROJECT-MAP.md`（相对项目根，可配绝对路径）。首次不存在时 Stop 会建一个「待提炼」骨架（机械从 notebook 各章节摘事实，不写正文）；之后只从当前 thread 章节提炼增量。一次性需求流水账不写进去。

**指向项目已有的地图文件**（路径和默认不一致时）：

```
/ctxkit-map-path docs/ARCHITECTURE.md     # 相对项目根
/ctxkit-map-path /abs/path/to/MAP.md      # 绝对路径也支持
```

底层是 `config set mapfile <路径>`，也支持中文别名 `地图路径`。改完下次开会话即读新路径。

### 命令与防打扰

```
/ctxkit-switch map on      # 开地图（off 关）
/ctxkit-map status         # 看文件/功能/状态
/ctxkit-map init           # 首建地图（已存在则不覆盖）
/ctxkit-map facts          # 看当前 thread 待提炼素材
/ctxkit-map merged         # 标记本批已沉淀 → Stop 不再提示
/ctxkit-map-path <路径>    # 指向项目已有的地图文件（相对项目根或绝对路径）
```

`map sync` 已移除（调用会提示弃用）：地图不再往 notebook 拷贝，改了地图下次开会话自动生效。

三层防打扰：① `map` 默认关，挂了 Stop hook 也不拦；② 同一批事实 hash 只 `block` 一次；③ 模型标 `merged` 或下次 Stop 带 `stop_hook_active=true` 时不再拦。所以不会卡住会话。

> **hook 接线**：`~/.claude/settings.json` 已加 `Stop`（用 `config.local.json`）。线上 map 当前 off，实测 Stop 静默、runner 会话被 excludeScope 跳过——不会干扰你现在的会话。备份 `settings.json.bak-map-20261212`。

## 4. 四种 CLI / LoopForge 接入

### Claude Code（含 LoopForge runner 的执行器）

三个事件都挂同一命令（配置靠 `--config` 区分 runner / 本地）：

```json
"hooks": {
  "SessionStart": [{
    "hooks": [{
      "type": "command",
      "command": "python3 <目录>/ctxkit/ctxkit.py --config ~/.ctxkit/config.local.json hook --profile claude",
      "timeout": 10
    }]
  }],
  "UserPromptSubmit": [{
    "hooks": [{
      "type": "command",
      "command": "python3 <目录>/ctxkit/ctxkit.py --config ~/.ctxkit/config.local.json hook --profile claude",
      "timeout": 10
    }]
  }],
  "PostToolUse": [{
    "matcher": "*",
    "hooks": [{
      "type": "command",
      "command": "python3 <目录>/ctxkit/ctxkit.py --config ~/.ctxkit/config.local.json hook --profile claude",
      "timeout": 10
    }]
  }]
}
```

- **本地日常**：用 `config.local.json`（scope 空、budget 关、autoNote 开）→ 自动记/自动注入，不触发收尾闸。
- **LoopForge runner**：把 PostToolUse 的 `--config` 换成 `~/.ctxkit/config.json`（scope=.agentflow-runner/runs、budget 开）；SessionStart/UserPromptSubmit 可保留 local 配置或去掉（runner 有自己的 READ-NOTE 规则，autoNote 非必需）。
- 句柄化仍靠模型对大输出命令用 `ctxkit wrap`（Claude 的 hook 无法替换已进上下文的输出）。

### Codex
同上配置片段，`--profile codex`，写到 `~/.codex/hooks.json`（首次 `/hooks` 面板信任）。只能收尾指令，不能替换输出。

### CodeBuddy
`--profile codebuddy`，写到 `~/.codebuddy/settings.json`。额外享受自动句柄化：PostToolUse 里超过 `observationMaxChars` 的 `tool_response` 会被 `updatedToolOutput` 换成句柄+预览（原文落盘，模型按需 peek）。注意 `decision:block` 在 CodeBuddy 的 PostToolUse 已废弃，走的是 `additionalContext`。

### opencode
复制 `ctxkit-opencode-plugin.js` 到 `~/.config/opencode/plugins/ctxkit.js`，改文件里的 `CTXKIT` 路径。环境变量可选：`CTXKIT_CONFIG`、`CTXKIT_BUDGET_BYTES`、`CTXKIT_SCOPE`。插件在 `tool.execute.after` 里对超 20000 字符的输出调 `ctxkit stash`，并做预算闸。

## 5. 与现有 600KB hook 的关系

`ctxkit hook --profile claude` 的行为与旧 `~/.claude/hooks/context-budget.py` **等价**（同样的收尾指令、scope、每会话一次 flag、fail-open），只是阈值/开关/消息改成配置驱动。切换时二选一，不要两个都挂，否则预算到点会拿到两条收尾指令。

分层防线不变：

```
600KB ctxkit hook 软闸 → 模型知情、优雅收尾、notebook.md 零丢失
 1MB  网关 413 硬兜底  → hook 失效/模型不理会时硬切
~800KB 上游窗口溢出    → 无压缩路径的自然保险
```

## 6. 验证方法（无需真跑 agent）

见同目录 `VERIFY.md` 与命令记录。核心断言：三 profile 契约、flag 去重、scope 放行、wrap 大输出→句柄、peek 去重、note 幂等、codebuddy 输出替换。
