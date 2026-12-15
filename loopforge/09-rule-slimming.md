# 规则瘦身记录（2026-12-09）

## 背景与原则
- 用户反馈：规则多、提示词一大堆。实测 `COMMON-DIFFICULTY-TIERING` 占 clarify 角色规则总量 39%、design 角色 24-31%。
- 平台注入机制（`internal/runtime/materialize.go`）：规则按 priority 降序**全文注入** prompt（`lines = append(lines, "### "+name, content)`），无裁剪/摘要，还写入 `.agentflow/rules/*.md` 文件。规则长度直接等比例占 token。
- 参考规范：Anthropic CLAUDE.md（简洁、命令式、可快速扫描）、Cursor Rules（聚焦可执行决策）、Google Engineering Practices（决策矩阵用表格）。
- 统一做法：删跨规则引用（"衔接 XXX"）、合并重复条款、去解释性铺垫；用表格/祈使句；**保留全部硬性约束与可操作判据**。

## 精简结果（8 条，共 3396 → 2400 字符，-29%）
| 规则 | 前 | 后 | 变化 |
|---|---|---|---|
| COMMON-DIFFICULTY-TIERING | 789 | 549 | -30%（表格化三环节对照）|
| COMMON-ARTIFACT-REUSE | 704 | 447 | -37% |
| COMMON-DESIGN-DELIVERABLE | 642 | 516 | -20% |
| FLUTTER-ARCH | 556 | 405 | -27% |
| COMMON-STATIC-GATE-RESPONSE | 523 | 456 | -13% |
| COMMON-CODE-QUALITY | 419 | 333 | -21%（删 3 处"衔接 XXX"引用）|
| COMMON-DESIGN | 407 | 339 | -17%（删"衔接 COMMON-UI-COMPONENT"）|
| COMMON-IMPLEMENT-DELIVERABLE | 390 | 355 | -9% |

## 操作与回滚
- 备份：`loopforge-backup/rule-slim-2026-12-09/rules-all.b64`（25 条规则全量 payload）
- 落库：`apply.sql`（难度规则）+ `apply-7.sql`（其余 7 条），整 payload base64 写回，WHERE 条件用 content 长度做乐观锁
- 回滚：`rollback.sql` + `rollback-7.sql`
- 独立回读校验：8/8 长度符合预期（见上表）

## 坑
- `rules` 表无 version 列，且大部分 payload 也无 version；用 content 字符长度做条件保护。
- SSH 间歇抖动会让 `/tmp/dbq.sh` 的 `$?` 误报失败（管道末尾吞错误），且查询返回空但退出码 0。验证要用直连查询（base64 → ssh → docker exec mysql，2>/dev/null 只丢 warning），不要信 dbq.sh 的空输出。

## 新增规则：COMMON-BACKEND-PENDING（2026-12-11）
- 场景：先开发后对接后端，字段/值未定 → 数据层出口隔离，调用层不改。
- content 444 字，决策矩阵表格（未定项 / 开发期写法 / 后端就绪后）+ 4 条命令式约束；priority 105，global/shared。
- 关键措辞通用：出口写 getter / 计算属性 / 访问器（按语言选），不锁死 Dart getter；占位 TODO 统一 `TODO(backend): ...`，与 COMMON-DOC「不留 TODO 调试残留」共存——明确占位 TODO 是临时契约、对接后必删。
- 归属判断：绑 5 个方案设计 + 5 个开发实现角色（version 各 +1）；**不绑需求定型**——它只管产出 AC/难度，不涉及代码组织策略。implement 必须绑：写占位/TODO 与对接后删 TODO 都在实现阶段，否则 COMMON-DOC 会让 agent 不敢留 TODO。
- 备份/回滚：`loopforge-backup/backend-pending-2026-12-11/`（apply.sql / rollback.sql / agents/ 10 份原 payload）。
- 回读校验：规则 content 表格+TODO 关键字齐全；10 个角色全绑定、version+1、其余字段未变，无误绑。

## TODO 冲突修补与规则精简（2026-12-11）
- 背景：5 个 review 角色都绑了 `COMMON-DOC`（"不留 TODO 等调试残留"），会把开发期合法的 `TODO(backend)` 占位当残留打回；5 个 test 角色无 TODO 约束，不受影响。design.md 的"不留 TODO"约束在 `COMMON-DESIGN-DELIVERABLE`，但新规则要求 TODO 写在代码里，不冲突。
- 修法（最小改动、不动角色绑定）：
  1. `COMMON-DOC` 末行加例外：`（按 COMMON-BACKEND-PENDING 约定标注的 TODO(backend) 占位除外，后端就绪后必删）`——评审本来都绑了 COMMON-DOC，一处改动全局生效。
  2. `COMMON-BACKEND-PENDING` 精简：444 → 388 字，bullet 4 → 3。删"占位 TODO 属临时契约"（例外已由 COMMON-DOC 声明）、"注明待定项、来源与对接动作"（TODO 模板已含）、"（遵守 COMMON-DOC）"（双向引用冗余）；保留决策矩阵表格、TODO 格式、grep 无遗留检查。
- 备份/回滚：`loopforge-backup/backend-pending-2026-12-11/todo-conflict/`（apply.sql / rollback.sql / rules/ 两份原 payload）。
- 回读校验：9 项断言全过（例外引用、表格、TODO 格式、grep 检查、3 处冗余已删、两条 updatedAt 一致）。

## TODO 规则修正 v2：去跨规则引用 + 消除删除时机矛盾（2026-12-11 09:30）
- 问题：v1 在 COMMON-DOC 写了「按 COMMON-BACKEND-PENDING 约定标注的 ... 除外」——违反「规则独立、不在规则里引用另一规则」；且 COMMON-DOC「后端就绪后必删」与 BACKEND-PENDING「交付前 grep 无 TODO 遗留」矛盾（先开发后对接场景下，交付时后端可能还没就绪，合法占位 TODO 被要求删）。
- v2 改法（更短、完全自包含）：
  - COMMON-DOC 末行：`不留 ... TODO 等调试残留（TODO(backend) 占位标记除外）` —— 描述格式+例外条件，不提规则名；评审只看这条就能放行占位 TODO。
  - BACKEND-PENDING 末行：`占位 TODO 就绪前保留、就绪后注销；只改出口与占位常量，调用层零改动` —— 条件式，删掉无条件 grep。
  - 两条各自独立、互不引用；DOC 269→232 字，BP 388→365 字。
- 备份/回滚：`loopforge-backup/backend-pending-2026-12-11/todo-conflict-v2/`（apply.sql / rollback.sql / rules/ 两份 v1 原 payload）。
- 回读校验：7 项断言全过。坑：双层 SSH 抖动导致首次 apply 实际未落库但回显 EXIT=0；重连回读才发现仍是 v1，重放 apply 后独立回读确认。`2>/dev/null` 放在重定向符之后会让输出莫名为空，要放在命令末尾。

## COMMON-DIFFICULTY-TIERING 去判据（2026-12-11）
- 背景：run-1796960095996104957 一个简单跳转需求被原规则"跨 ≥2 模块"判据字面命中判复杂，clarify 写了 15KB requirement.md + 14 条 AC、跑 28 分钟，用户取消。
- 改动：删除全部判复杂判据与分级表格，改为"难度由需求定型自行判断，不设固定判据、宁可判简单、拿不准问用户"；保留"简单从简/复杂写透"的产物详略一句话。
- 原 payload 备份 `loopforge-backup/difficulty-tier-slim-2026-12-11/`（含 8 个 agent before）。

## 调研纪律与架构地图分工（2026-12-11）
- 背景：run-1796960095996104957 实测 clarify 65 次调用中 grep 31+sed 窗口 17、整读仅 6，routes_data.dart 等核心文件被窗口翻 5~8 次；design 85 次把 clarify 读过的文件全部重读。"查案模式"：先收线索→记档→基于记录想→缺哪条再回查，绝不翻旧账。
- 两层文档：调研记录（requirement.md「调研记录」节/design.md 章节，节点级台账）≠ 架构地图 docs/ARCHITECTURE.md（跨 run 稳定机制图）。调研记录中的稳定机制沉淀进地图，一次性逻辑不入图。
- 分工：**建图主责移给需求定型**（第一个读代码的节点，design 从第一次调用就能按图导航；地图随 implement 提交进仓库，解决每 run 重建）；design 删建图职责，只按图读+缺漏≤10 行增量。
- COMMON-CONTEXT 新增：整读优先/同文件至多 1 次整读+1 次窗口补/结论即时入档不回读/地图协议/clarify 预算 25 次到点成稿。
- COMMON-DESIGN-DELIVERABLE：删"地图不存在则建首版"；加"引用上游调研记录、禁止整轮重扫"；预算 20 次从软约束改硬（到点必须先落盘 design.md 才能收尾）。
- 备份/回滚 loopforge-backup/research-map-rules-2026-12-11/。新 run 生效。
- 下游补纪律：review 5 个、test 5 个、ac-coverage 1 个 agent 的 rules 追加 COMMON-CONTEXT（此前仅 clarify/design/implement 绑定，评审测试读代码无纪律）。deliver/mr 为产物汇总类不补。同备份目录 apply-agents.sql / rollback-agents.sql。
- 语义修正（同日）：COMMON-CONTEXT 的调研纪律改写为「读+记」两条习惯化表述——查案模式=读+记习惯本身，与"调研"环节名解耦；凡大量读代码的节点（定型/设计/实现/测试/评审/覆盖核对）都适用；「记」的目标扩展为本节点各自交付文档（评审记录、测试报告等）。备份 context-before2.json + apply/rollback-context-v3.sql。

## 读+记独立成规则 + 线索台账独立成文档（2026-12-11）
- 用户定案：查案模式=读+记习惯，单独成规则便于跨节点复用；线索台账独立成 run 级共享文档，不塞在各交付文档的节里。
- 新规则 COMMON-READ-NOTE（读记纪律）：读（整读优先/同文件 1+1/先查台账与地图/不回读）+ 记（关键线索立即追加 research-notes.md，主题|文件|行号|一句话）+ 边界（台账只记线索不写结论，结论归各交付文档，单一事实来源不变；run 级共享不进仓库不算交付物）+ 地图沉淀（稳定机制由台账入图，建图主责=需求定型）+ clarify 预算 25 次。绑定 24 个读代码节点（定型 3/设计 5/实现 5/评审 5/测试 5/覆盖核对 1）。
- COMMON-CONTEXT 瘦身回 3 条（报错贴全/计划落文档/派子代理）；DESIGN-DELIVERABLE 的「调研记录」引用改为 research-notes.md 台账。
- 备份/回滚 research-map-rules-2026-12-11/（rules-v3-before.tsv、agents-ctx-before.tsv、apply/rollback-read-note.sql）。

## 架构地图独立成规则（2026-12-11）
- 用户定案：地图与台账是两类文档，规则也拆开对齐文档分层。
- 新规则 COMMON-ARCH-MAP（架构地图维护）：读前查图导航不重扫、建图主责=需求定型（≥3 条机制建首版≤300 行）、其他节点缺漏≤10 行/次且图与源码不符以源码为准、维护地图不算编码。绑定同 READ-NOTE 的 24 个节点。
- COMMON-READ-NOTE 移除地图 bullet，保留一句"台账稳定机制沉淀进架构地图"承接两文档关系；其余不变。
- 备份/回滚 readnote-before.tsv + apply/rollback-arch-map.sql。至此规则分层：READ-NOTE（run 级台账）∥ ARCH-MAP（跨 run 地图），各自独立无交叉引用。
- 去重：DESIGN-DELIVERABLE 阶段 2 残留的旧地图句（"ARCHITECTURE.md 存在则作为探索地图…回写增量"）已删——地图协议唯一出处=COMMON-ARCH-MAP；READ-NOTE 仅保留"台账沉淀进地图"衔接句。全库扫描确认：提及地图的规则仅 ARCH-MAP（主体）+ READ-NOTE（衔接）2 处，agent 提示词 0 处。备份 apply/rollback-dd-demap.sql。

## 资产归属迁移：flutter-minimal → flutter-pin-module（2026-12-11）
- 范围：27 条规则（全库）+ 14 个 agent（generic-frontend-delivery-* 7 + issue-fix-production-* 7）payload.projectId 改为 flutter-pin-module。PINMODULE-BASE 归位、generic-* 归位。
- 依据：跨项目引用已被证实可用（flutter-pin-delivery 一直在用 flutter-minimal 名下的 generic-clarify），projectId 只是归属元数据不是解析作用域，迁移不影响 flutter-delivery/common-delivery 对 generic-* 的引用。
- 模板：generic_templates 4 条（generic-{frontend,backend,product}-delivery、issue-fix-production）不带 projectId，平台级通用模板，无需迁移。
- 例外：baseline-align-resolver projectId=None，未动。
- 备份/回滚 project-move-2026-12-11/（rules/agents/templates 全量 tsv + apply/rollback-move.sql）。回读：规则 27 条全部 pin、agent 30 pin + 1 None。

## READ-NOTE v2：点位化改写（2026-12-11）
- 背景：run-1796969522234361463 实测 v1 纪律全部失守——clarify 50 次调用（预算 25）零写入，message_list_page.dart 被碰 6 次；模型在 06:20 专门探测过 research-notes.md/ARCHITECTURE.md 存在性（证明规则已送达），发现不存在后未走创建分支继续裸读，直到 21 分钟后才一次性写台账。根因：弱模型对"频率类/条件分支类"软指令服从性差，天然两段式工作（先采集后产出），上下文即脑内笔记。
- 改写（点位化）：① 开工第一步无条件创建台账（删"检查→条件创建"分支依赖）；② 读写配对——每至多 3 次读取后下一条调用必须是追加台账，禁止连续两批读取之间无写入；③ 预算轮次化——读+记为 1 轮，至多 8 轮满轮强制成稿；④ 只查记录/整读优先/台账边界/沉淀句保留。
- 配套一致性：COMMON-DESIGN-DELIVERABLE 预算句同步从"至多 20 次工具调用"改为"至多 6 轮（读一批+记一条台账为 1 轮）"，避免调用数与轮次两套口径打架；落盘约束保留。
- 备份/回滚 read-note-v2-2026-12-11/（before.tsv + apply/rollback.sql），回读断言全过。新 run 生效。

## 台账引用制（2026-12-11 下午）
- 依据：run-1796969522234361463 design 节点（v1 样本，23min/62 调用/2 写全在最后）重读台账已覆盖文件 10+ 次——模型读台账但不信任台账。用户补充关键背景：网关轮换免费模型，跨请求无 prompt cache、纪律服从性=池中最弱模型，台账是唯一跨模型切换存活的记忆 → 必须成为权威数据源而非背景读物。
- 改动（各一句，按精简规范）：READ-NOTE 读写配对条目加"主题即下游引用键"（505 字）；DD 成稿句改"每条结论标注依据：台账已覆盖写（台账#主题|要点），缺口写（文件|行号/提交号），无依据标注不得入稿"（572 字）。无跨规则引用，回读断言过。
- 备份/回滚 cite-enforce-2026-12-11/。新 run 验证 v2+引用制：预期=开工即建台账、3读1写节奏、design.md 全文带（台账#…）标注。

## DD 三阶段合并版（2026-12-11 傍晚）
- 逐句复查发现设计规则阶段 2 三处瑕疵：双「先」顺序含糊（建骨架 vs 读台账竞争第一动作）；「已有线索逐条引用」无落点；「五章节」定义在阶段 3 造成前向引用。「（带清单读代码）」括号与正文两处清单绑定重复，一并删。
- 改法：阶段 2+3 合并为「一轮调研成稿」——五章名就地定义一次（最先使用处），标注依据随填随标，消灭"前半段闷头读、后半段凭记忆写"的两段式执行形态；四阶段改三阶段，description 同步改并顺带删掉残留的旧地图句（"探索前查 docs/ARCHITECTURE.md 地图…"，地图协议唯一出处=ARCH-MAP 的去重补漏）。
- 精简：删与 READ-NOTE 逐字重复的「禁止重复读已入台账文件」「整读优先…补充窗口」两句（同节点绑定兜底）；预算句四小句并两小句。content 572 字 → 476 字（-17%），priority/projectId/绑定未动。
- 备份/回滚 dd-merge-slim-2026-12-11/（before-raw.tsv + apply/rollback.sql + after-raw.tsv），生成式 SQL 对产物文件断言（新标记 7 项 + 旧句残留 5 项），回读断言全过。

## 简单需求测试用例从简（2026-12-11 傍晚）
- 需求：简单需求的测试用例少一些，无必要的不加。排查绑定后确定改 2 条规则（DIFFICULTY-TIERING 不绑 test/implement，不动）：COMMON-ACCEPT 的边界组合句原为无条件"审查边界组合"，改为按 requirement.md 顶部难度等级取舍——简单只写关键 AC 主路径用例与直接改动面（防御性用例/罕见边界枚举不加），复杂才审查边界组合；COMMON-IMPLEMENT-DELIVERABLE 阶段 3 的"覆盖…边界组合"同步改按难度取舍，避免实现期与测试期口径打架。难度等级随 requirement.md 产物走，不构成跨规则引用。
- 备份/回滚 testcase-tier-2026-12-11/（before/after-raw.tsv + apply/rollback.sql），回读断言全过。注意：IMPLEMENT 原句为"新增或修改分支"（无"的"），匹配需以回读原文为准。

## 查案笔记本 notebook.md 全 loop 贯彻（2026-12-11 下午）
- 演进：台账 research-notes.md → run 级笔记本 notebook.md（「## 节点名」章节制）。用户定调：①每一步都记录并起作用（不只改名）；②断点续作（章节最后一条=接续点）；③及时记/及时纠偏/及时用；④优先级调高；⑤覆盖所有自定义 loop。
- 落库（8 规则 + 6 agent，备份 notebook-loop-2026-12-11/）：READ-NOTE 章节制重写+priority 100→118（仅低于 SAFETY）+name 改「查案笔记本」；DD 引用改 notebook 上游章节、标注格式（笔记#主题|要点）；IMPLEMENT 四阶段→三阶段（逐条实现并验证，每条 AC 验证过即记章节「AC 编号|改动文件|命令|退出码」禁止攒批，成稿=章节提炼+禁止批量回读代码）；ACCEPT test 句改即时记章节+test-report 由章节提炼；REVIEW-FEEDBACK 加第 4 条（审查输入优先笔记章节、证据记章节、reason 由章节提炼）；LOOP-REVIEW 复盘素材从章节提炼；ARCH-MAP 分工句改笔记；STATIC-GATE-RESPONSE 重跑句加"先读章节接进度"；mr/deliver 6 agent 补绑 READ-NOTE+version+1（此前收尾两步不受笔记本约束）。
- 踩坑：agent prompt 含 ASCII 单引号，SQL 转义须 .replace("'","''")，否则 "Unknown command '\'"；grep -v 无匹配返回 exit 1 误判 mysql 失败（文档已有此坑记录，仍犯）——落库判定永远只看回读。
- 回读断言全过：27 规则+31 agent，无 research-notes 残留。

## 交付文档薄化：implementation/test-report 只写 AC 状态清单（2026-12-11 下午）
- 背景：notebook 落地后 implementation.md/test-report.md 的叙述内容与笔记章节完全重复。物理删除不可行——4 条 workflow 的 artifactOutputs required:true 锁死文件名 + 13 处引用，故走薄化路线。
- 落库（2 规则 + 9 agent + 3 模板，备份 thin-docs-2026-12-11/）：IMPLEMENT 阶段 3 改"implementation.md 只写 AC 状态清单（编号|状态|一句话），事实以笔记章节为准"；IMPLEMENT 阶段 2 删与 ACCEPT 逐字重复的难度取舍长句（保留短语，定义归 ACCEPT）；ACCEPT implement/test 两句同步改状态清单；8 个 loop implement/test agent 提示词同步（含 pin-implement/pin-test 附加句），ac-coverage 核对依据改为笔记章节+状态清单；3 个 generic 模板同步（generic-product-delivery 为纯文档 loop 无此文件，跳过）。
- 矛盾修复：提示词要求完整映射表 vs 规则要求状态清单——本轮统一为状态清单。
- 回读断言全过。flt-* 3 agent 为孤儿（无 loop 引用）未动。

## READ-NOTE 用户定稿微调（2026-12-11 16:30）
- 用户删两处冗余：①「开工第一步」后的"读任何代码之前"（时序由"开工第一步"字面+只查记录条兜底，同约束说两遍）；②提炼成稿句的交付文档名单括注（各节点规则已写明自己的文档名，通用规则列名单属跨规则重复）。其余逐字未动。备份/回滚 readnote-slim-2026-12-11/，回读断言过。

## 笔记规则名与文件名指称（2026-12-11 16:30）
- READ-NOTE name 改「run 级笔记本（读+记）」，首句去「（查案笔记本）」括注——查案是对话里的比喻，规则名用行为定义。备份 readnote-rename-2026-12-11/。首次 apply 静默未生效，重放后回读过（教训：apply 后必须立刻回读，不能靠 exit code）。
- 指称规则：每条规则独立注入，规则内首处「笔记」必须带 notebook.md 文件名，后文才可简写。据此修 3 条裸写规则（note-filename-2026-12-11/）：STATIC-GATE-RESPONSE「先读笔记自己章节」→「先读 notebook.md 自己章节」；REVIEW-FEEDBACK「优先笔记章节」→「优先 notebook.md 上游章节」+「证据记入自己章节」；ACCEPT「记入笔记章节」→「记入 notebook.md 章节」。DESIGN/IMPLEMENT/LOOP-REVIEW/ARCH-MAP 首处已带文件名未动。断点续作条款在位两处：READ-NOTE 开工第一步（全节点通用）+ STATIC-GATE-RESPONSE 第 4 条（attempt>1 专用）。

## COMMON-CONTEXT 加产物落盘条（2026-12-11 16:37）
- 新坑：run-...4361463 test 节点模型在回复正文里贴整篇 test-report.md，单轮输出超 max_output_tokens 截断（Codex turn failed: Incomplete response returned），平台自动重试。非测试失败，纯行为问题。
- 加第 4 条：「产物一律用写文件工具落盘，回复正文不贴整篇文档，防单轮输出截断」。原 3 条未动。备份 context-stdout-2026-12-11/，回读断言过。该 run 为旧规则快照，新规则对其不生效。

## 新规则 COMMON-GATE-SUBMIT 门禁提交纪律（2026-12-11 16:48）
- 背景：run-...4361463 test 节点连续 4 次 attempt 失败——codex+免费模型"叙述完计划就停"，从未调用 submit_gate_result；平台恢复 session 要求重提也只列了下工具就退出，run 终止时 test 没交门禁结果。查实 4 个 test agent 提示词均未提 submit_gate_result，弱模型不知道收尾要调它。
- 新规则「门禁提交纪律」priority 117（READ-NOTE 118 之下）：「节点收尾必须调用 agentflow-gate 的 submit_gate_result 提交结果，未调用即结束回合=任务未完成；提交内容如实——真实执行的命令与退出码，失败如实标注不虚报。」
- 绑定 14 agent（用户拍板 test 之外 review/mr/deliver 一并绑）：test×4、review×4、mr+deliver×6，version+1。备份 gate-submit-2026-12-11/（INSERT+UPDATE / DELETE+还原），回读断言过（rules 总数 28）。
- 残余风险：纯 prompt 治不了"模型停止生成"，免费池弱模型仍可能收工——网关侧给 gate 类任务固定强模型是用户决策。
- 用户要求再精简：GATE-SUBMIT content 95→69 字（-28%）定稿「节点收尾必须调用 agentflow-gate 的 submit_gate_result，未调用即结束=任务未完成；结果如实，失败不虚报。」备份 apply2/rollback2，回读过。

## ARCH-MAP 硬动作建图 + DIFFICULTY 业内判据门槛（2026-12-11 17:30）
- 背景：新 run（run-1796979772596346904）docs/ARCHITECTURE.md 未写——①旧地图只提交在 feature 分支未进 master ②ARCH-MAP 建图句是软表述（"已沉淀≥3 条机制时创建首版"条件分支）；同需求难度评价从简单漂成复杂（clarify 把"多文件多页面"当复杂依据）。
- ARCH-MAP 改法：建图 bullet 改硬动作+交付锚——「需求定型交付 requirement.md 前必须先完成建图：地图不存在就用 notebook.md 已沉淀机制建首版（≤300 行，不为此新扫源码），调研新增机制随手回写；建图未完成不算交付」。三个关键点：①无条件动作（弱模型对条件分支服从差，点位化教训）；②建图素材限定 notebook.md 已沉淀机制、禁止现场重扫源码（否则与 8 轮预算打架）；③末条加「随本 run 提交进仓库，保证下个 run 能查到」（堵 feature 分支滞留根因）。首版 AI 草案「查无或机制少于 3 条则建」被否——数已有地图条目当触发条件语义错。
- DIFFICULTY 改法（业内判据调研后定稿）：首段改「难度默认判简单；仅命中其一判复杂：跨业务域契约耦合、数据迁移或数据模型变更、对外接口契约变更、权限/安全/支付逻辑。多文件/多页面/多 AC 属规模不构成判复杂依据；判复杂理由须落到对应 AC 编号」，删「不设固定判据」。判据来源：Claude spec-driven-development skill 任务分级表（cross-domain/new entities/auth/billing）、AI Change Risk Matrix（blast radius & reversibility，one-way door：数据迁移/公开契约/权限边界）、ONES 变更风险分级（数据模型迁移/对外接口/权限安全为红线；跨模块机械改动≠高风险）——共识=复杂看耦合与不可逆，不看规模。判复杂须落 AC 编号防拍脑袋。
- 备份/回滚 loopforge-backup/mapdiff-v2-2026-12-11/（before.tsv + apply/rollback.sql），独立重连回读断言全过（新标记 12 项+旧句残留 2 项）。ARCH-MAP content 335 字、DIFFICULTY 369 字。

## 地图维护改 mr 收尾统一提炼（2026-12-11 17:54）
- 用户重议建图时机：每步维护/最后提交步维护/挑节点维护三选。分析后定案=**发起 MR 节点提交前统一提炼**——单点可审计（弱模型服从性）、run 结束才判得出"跨 run 复用 vs 一次性逻辑"、mr 本来就做 git 提交地图随 MR 进仓库天然闭环。每步维护被否：24 节点各加收尾动作必漏 + 中途判稳定过早 + 抢预算。
- ARCH-MAP v3：分工句改分层表述（笔记=本次 run 实时记忆，地图=跨 run 冷启动缓存，新 run 开工笔记为空先查图）；使用条保留（读前查图+失真当场修正≤10 行）；维护条=「发起 MR 节点提交前，根据 notebook.md 各章节把本 run 新增稳定机制提炼回写——不存在建首版（≤300 行），已存在增量合并；不为此重扫源码；未完成不算提交完成」；clarify 建图锚（上一轮刚加的）移除。
- READ-NOTE 边界句对齐：「跨 run 稳定机制随手沉淀进架构地图」→「跨 run 稳定机制由发起 MR 节点从章节统一提炼进架构地图，笔记只记线索」（description 同步）；其余逐字未动。
- 分工答用户疑问：地图使用模式与 notebook 相似（先查缓存再读码）但分层互补——notebook=run 内实时记忆（run 开工为空、不进仓库），地图=跨 run 历史缓存（进仓库长期存活）。
- 备份/回滚 loopforge-backup/map-mr-distill-2026-12-11/（before.tsv + apply/rollback.sql），独立回读断言全过（ARCH-MAP 334 字、READ-NOTE 628 字）。
- 注意：地图跨 run 生效前提=run 的 MR 合入 master（checkout 按 master）；分支不合并则下个 run 仍查无地图、由其 mr 重建。

## 地图规则拆分：使用 / 维护两条（2026-12-11 18:09）
- 用户拍板：①notebook 规则不再提地图文件；②地图拆两规则——使用规则绑提交步之前的所有步骤（即原 24 个读码节点，绑定不变），维护规则只绑发起 MR 节点；③维护内容=从 notebook.md 各章节提炼稳定机制沉淀进地图；④维护规则优先级设高。
- 拆分结果：
  - COMMON-ARCH-MAP 改名「架构地图使用」（content 211 字）：分工分层句+读前查图+失真当场修正≤10 行+维护属文档改动；绑定 24 节点不变。
  - 新建 COMMON-ARCH-MAP-MAINTAIN「架构地图维护」（content 185 字，priority 116）：「发起 MR 提交前，必须根据 notebook.md 各章节把本 run 新增的跨 run 稳定机制提炼回写地图——不存在建首版（≤300 行），已存在增量合并；不为此重扫源码，一次性逻辑不入图；未完成不算提交完成」；绑 3 个 mr agent（generic-frontend-delivery-mr / issue-fix-production-mr / pin-issue-fix-mr，version+1）。
  - READ-NOTE 边界句回归纯笔记边界：「跨 run 稳定机制由发起 MR 节点从章节统一提炼进架构地图，笔记只记线索」→「笔记是 run 级共享工作文件，不进仓库、不算交付物」，description 同步去地图句；616 字。
- 验证：独立回读断言全过——使用规则无提炼职责、维护规则 7 项标记齐全、3 个 mr agent 绑维护规则且无误绑使用规则、READ-NOTE 无任何「地图」残留。规则总数 29。
- 备份/回滚 loopforge-backup/map-split-2026-12-11/（before.tsv 含 2 规则+3 agent 原始 payload + apply/rollback.sql 含 DELETE 还原）。

## 地图使用并入 READ-NOTE + push 措辞 + 指称收紧（2026-12-11 18:15）
- 用户三选一分析后定案：**使用动作并入 READ-NOTE 开工点位**，删除独立的 COMMON-ARCH-MAP 使用规则。三方案对比：A 只绑 clarify=单点搬运可能漏；B 每步绑使用规则=动作知识在上下文里、网关轮换模型即蒸发（引用制初衷：只有写进 notebook.md 的才跨模型存活）；C 并入 READ-NOTE=挂"开工第一步"已验证点位+地图知识进权威数据源，最优。
- 落库（备份 map-split-2026-12-11/，apply-c2/rollback-c2）：
  - READ-NOTE 新增 bullet（边干边记前）：「建章节后整读一次 docs/ARCHITECTURE.md（读不到即跳过）：把与本次需求相关的机制以「机制名|关键路径|一句话」追加进自己章节，机制名即引用键；docs/ARCHITECTURE.md 与源码不符以源码为准并当场修正（≤10 行/次）」。745 字。description 同步。
  - COMMON-ARCH-MAP 使用规则 DELETE；24 个读码 agent 解绑（version+1）。规则总数 29→28。
  - COMMON-ARCH-MAP-MAINTAIN 216 字，措辞修正：用户指出 4 个自定义 loop 没有 MR 步只有 push——「发起 MR 提交前」→「push 提交前」，「未完成不算提交完成」→「未完成不得 push」。
- 指称收紧（用户再次强调）：规则正文不写裸「笔记/地图/图」，一律具体文件名（notebook.md / docs/ARCHITECTURE.md）；承前省略不算裸称。坑：生成脚本两次被自己的产物断言拦下（bullet 标签「- 读图：」、漏替换「地图不存在则建首版」）——断言生效是好事，产物断言必须包含裸称扫描。
- 最终分层：notebook.md=run 内实时记忆（READ-NOTE 绑 24 读码节点+3 push 节点）；docs/ARCHITECTURE.md 读入=READ-NOTE 开工点位（随 READ-NOTE 生效）；docs/ARCHITECTURE.md 维护=COMMON-ARCH-MAP-MAINTAIN（priority 116，只绑 3 个 push 节点）。地图知识链：push 步从 notebook.md 章节提炼入图 → 下个 run 开工从图摘相关机制进 notebook.md 章节 → 下游全走笔记引用键。
- 回读断言全过：仅 3 个 push 节点引用地图规则、24 节点已解绑、READ-NOTE 读图 bullet 在位且无裸称、维护规则无 MR 无裸地图。

## 地图维护点从 push 前移到人工审核前（2026-12-11 18:18）
- 用户指出：维护放在最后 push 步，写错了没人知道——人工审核（accept 节点）在 push 之前，地图必须先于人工审核产出。查 4 loop 节点顺序：accept 前最后一个自动节点=ac-coverage（common-delivery/flutter-pin-delivery）或 test（issue-fix-production：test→accept；flutter-pin-issue-fix：test→gate→accept）。
- 迁移（备份 map-split-2026-12-11/，apply-c3/rollback-c3）：COMMON-ARCH-MAP-MAINTAIN 从 3 个 push agent 解绑，改绑 ac-coverage + issue-fix-production-test + pin-issue-fix-test（各 version+1）——每 loop 恰好一个维护点、紧贴 accept 之前；accept 通过后 push 时地图随代码进仓库。
- 措辞：「push 提交前……未完成不得 push」→「进入人工审核前……未完成不得进入人工审核」。
- 冲突修复：ac-coverage 提示词「不要改业务代码，只写 ac-coverage-report.md」与维护职责打架，改为「只写 ac-coverage-report.md（docs/ARCHITECTURE.md 的提炼回写除外）」；2 个 test agent 提示词无禁写条款无需动。
- 回读断言全过：维护规则绑定面=3 个新 agent、措辞无 push 无裸地图、ac-coverage 提示词例外句在位。

## READ-NOTE 整读优先加尺寸闸门 + 修边界句重复 bug（2026-12-11 21:06）
- 背景：559KB 大请求解剖（另一 CLI 出的分析）——user 消息 442KB 占 79%，最大块=ls 目录列表 57KB、任务设计文档 57KB、单次 dart 整读 31KB；真正放大器是 agentic 循环逐轮重发全量历史。用户提议去掉整读优先让 CLI 自选。
- 分析结论：不删。碎片读更贵——每多一次调用=全量历史多付一遍，v1 翻车样本（65 调用 grep31+sed17、同文件翻 5~8 次）就是无整读优先时的形态；整读优先本质省 token，只在超大文件反向。改法=保留原则+加尺寸闸门。
- 改动（备份 note-sizegate-2026-12-11/，apply/rollback）：只查记录条改「整读优先，单文件 >2000 行或 >50KB 改为先 grep 定位再按需窗口读；同一文件至多 1 次整读 + 1 次补充窗口；列目录只列目标子目录，不整列大目录」。同时修掉 C2 修改引入的 bug：边界句「笔记是 run 级共享工作文件…」重复了两遍（replace 只换了前半段、原尾句残留），断言只查了"新句在/旧句不在"没查重复——教训：replace 类改动断言要加唯一性计数。READ-NOTE 773 字。
- 403 根因是网关侧（用户确认），本改动收益=延迟/压缩 CPU/免费池 token 消耗，非修复 403。

## 规则瘦身第一批：Flutter 四合一 + STATIC-GATE 去重（2026-12-11 21:33）
- 背景：559KB 大请求剖析后讨论规则精简——28 条/8641 字，单节点注入最重 implement 22 条/7104 字；结论=省 token 收益小（system 仅占 2.3%），收益在注意力（弱模型指令遵循）。分批推进，第一批先攻 implement 重灾区。
- 先行改动：COMMON-CONTEXT 加第 5 条「长输出命令（构建/测试/批量搜索）先重定向落盘到文件再按需读片段」（备份 context-longout-2026-12-11/）。查重确认不与「产物落盘」（模型产出）、「报错贴全」（报错记录）重复，管的是命令返回大段输出；gate 流程 analyze-current.txt/test-new.txt 本就是此模式，推广为通用规则。
- 合并：FLUTTER-DI(93)/FLUTTER-ROUTE(219)/FLUTTER-DATA(176)/FLUTTER-EVENTBUS(233) 四条并入 FLUTTER-ARCH 作【分层】【路由】【网络与数据】【依赖注入】【事件总线】【代码生成】六节（1143 字，原 5 条合计 1126 字——查重发现四条几乎无重复，仅 codegen 句跨两条，合并收益在条数 5→1 不在字数 -2%）。用户确认保留「否则拦截器、token 刷新不一致」理由句。
- 去重：STATIC-GATE-RESPONSE 第 4 条「先读 notebook.md 自己章节最后一条记录接进度（已完成条目不重做）」与 READ-NOTE 断点续作条款完全重复，收成「进度续接按 notebook.md 章节制执行」一句指路（607→592 字）。
- 绑定面：6 个 agent（flt/pin implement×3 + review×3）解绑四条小规则；FLUTTER-ARCH/WIDGET 本就绑着无需加。规则总数 28→24（净减 4）；implement 节点 22 条→18 条。
- 踩坑：①两列 TSV 与单列 TSV 解析格式不同；②agents pickle 存的是解析后 dict 不是原始字符串；③review agent 未绑 FLUTTER-DATA，remove 需条件判断；④ssh 两次超时重试；⑤规则总数断言自摆乌龙（28-4=24 写成 27）。独立回读断言全过。
- 备份/回滚 loopforge-backup/flutter-merge-2026-12-11/（before.tsv + apply/rollback.sql，rollback 含 4 条规则 INSERT 还原+6 agent 原始 payload）。
- 第二批候选：review 16 条与其余节点，视第一批观察效果再定。

## 规则瘦身第二批取消 + 术语锚化（2026-12-11 21:51）
- 第二批评估后取消：合并收益判据被用户问穿——「字数持平的合并不创造价值」（注意力稀释的载体是字数不是条数；DOC/UI-COMPONENT/CODE-QUALITY 三条绑定集合完全相同但合并只省条数不省字，代价是模块化损失；SINGLE-SOURCE 并入 CONTEXT 会让 9 个 clarify/test 节点吃 116 字编码噪音）。第一批 Flutter 四合一不回滚（已落库、节标题更清晰、回滚成本大于收益）。精简判据修正为：**找到真实重复文本才动手**，当前 24 条规则无明显跨条重复，规则库停在 24 条。
- 用户提议专业术语替换白话+删括号列举。定稿原则：①术语做句首锚（SRP/DRY/YAGNI/低耦合/高内聚低耦合），判据句保留不换——术语抽象、弱模型需要可执行判据；②括号列举分两类，防歧义枚举（可变部分枚举/测试枚举/:///）保留，纯注释型（YAGNI）删；③语义对位修正：复用优先↔DRY 不是高内聚低耦合，后者对应「状态归属/组件只依赖入参」与 ARCH 三层分离。
- 落库（备份 term-anchor-2026-12-11/，4 条规则 UPDATE，绑定不动）：CQ 333→~310（SRP/DRY/YAGNI/低耦合锚+删重复引用句）、UIC 271→~262（低耦合锚+微缩）、DOC 169→~118（前两条重复表述收一条）、ARCH 1143+8（【分层】加「三层分离（高内聚、低耦合）」锚）。四条合计 1916→1874 字，省 42 字（口头估 90 过于乐观，以落库实测为准）。
- 产物断言含裸称扫描（笔记/地图全零）、术语锚在位、防歧义枚举保留；独立回读断言全过。

## 全库术语锚推广 + READ-NOTE 换行 bug 修复（2026-12-11 21:58）
- 用户要求术语锚方法推广全库。全部 24 条逐条扫描结论：能自然落锚仅 3 处（SINGLE-SOURCE→SSOT、GIT 小块提交→原子提交、BACKEND-PENDING 隔离约定→防腐层 ACL），其余规则内容全是可执行判据/防歧义枚举，无对位教科书词，硬塞=抽象倒退（术语做锚判据保留原则）。术语锚是加字（净 +30 字）换精确性，不是省字手段。
- **发现并修复 READ-NOTE 存储 bug**：content 里 0 个真实换行、10 个字面 `\n` 文本（base64 取回精确判定；某次早前 SQL 更新双重转义所致）——注入模型时渲染成一行带 \n 字样的长文，notebook 机制实战仍生效说明模型容忍了。replace('\\n','\n') 修复，回读 10 真实换行。其余 19 条换行全部正常（base64 法全量分类）。
- LOOP-REVIEW 裸称清零：「地图遗漏」→「docs/ARCHITECTURE.md 遗漏」、「从笔记 notebook.md」→「从 notebook.md」——此前裸称扫描漏了这条，教训：裸称扫描须全库覆盖而非只查当次改动规则。
- 备份/回滚 term-anchor3-2026-12-11/（before.tsv 为 base64 还原的原始 payload）。独立回读断言全过。
- 排查方法沉淀：mysql TSV 转义层数（\\n vs \\\\n）肉眼难辨，TO_BASE64+REPLACE 压平取回是唯一可靠判别法。
