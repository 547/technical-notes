# LoopForge 规则提炼：通用 / Flutter 专属

> 提炼来源（按证据权重）：
> 1. 你本人在 `flutter-pin-module` 的最近提交（`git log --author=A80741@gree.com.cn`，5853 条；重点读了需求 A「省内跨区」11/23–11/30、需求 B「购物车响应收敛」11/16–11/18、需求 C「工程卡片组件化」10 月底–11 月初的真实 diff）
> 2. `~/.codebuddy/CODEBUDDY.md`
> 3. CodeBuddy 记忆 `memery/a3062dce-..._memery.md`
> 4. 项目内 `rules/*.md`、`AGENTS.md`、`analysis_options.yaml`（注意：这几份是 10/29 的旧版，部分与 11 月代码冲突，已按代码修正）
> 5. Flutter 官方 skill 仓库 `flutter/agent-plugins`(11 个) 与 `dart-lang/skills`(15 个)
>
> 生成时间：2026-12-01

---

## 怎么读这份文档

规则分三档，判据是**行为约束内容本身**：

- **通用规则**（`COMMON-*`，第 2 节）：任何语言/工程都成立，**可绑到任意角色**（不像 `FLUTTER-*` 只绑 Flutter 角色），按角色职能选择子集，不是每条都绑给所有角色。
- **Flutter 语言级规则**（`FLUTTER-*`，3.1 节）：适用于**任意 Flutter/Dart 工程**，只含语言/工具链层面的约束，不含任何项目细节。
- **flutter-pin-module 项目专用规则**（`PINMODULE-*`，3.2 节）：行为约束依赖 flutter-pin-module 的具体事实（`lib/base/` 基类体系、Provider/RxDart 双轨），**只适用这个项目**，标识直接带项目指向，换项目不绑。
- 每条都标了**证据来源**，方便你核对；标了 **→ 放哪**，告诉你在 LoopForge 里是进 rule、skill 还是 gate 脚本。

一个关键判断：**能从代码静态判定或机器验证的，进 gate 脚本；需要模型理解判断的，进 rule；有现成官方分步指导的，进 skill。** 三者不要混。

---

## 1. 提炼自你真实提交的核心手法（先看这个）

这是最有价值的部分——不是通用理论，而是你 11 月这两个需求里反复出现、可以固化成 AI 约束的**个人工程习惯**。

### 需求 A：省内跨区销售管控（11/23–11/30，约 30 个 commit）

| 手法 | 证据（commit） | 提炼出的规则 |
|---|---|---|
| **提交器/数据层抽类** | `c343df87b` 新增 `CrossZoneApplicationCommitter`（数据层，只组装请求发请求），注释明写"toast、跳转、错误弹窗由交互层处理，canCommit 校验在各页面 VM"；配套统一提交交互 mixin 持有 UI 上下文处理反馈（注："交互层"是提交注释里的个人说法，实指页面侧 State/mixin） | 数据/逻辑/UI 三层分离（交互必要时再抽），写进 FLUTTER-ARCH |
| **part 文件拆分** | `c343df87b` 申请页拆公共主体 + 省内/省外差异 part（`cross_zone_application_page_scope_difference.dart`） | 大文件按差异维度拆 part，写进 FLUTTER-ARCH |
| **枚举收口** | `8403dd342` 跨区范围名称解析收口到 `CrossZoneScopeEnum.fromName`，带兜底 | 魔法字符串/散落判定收口到枚举或单一方法，写进 COMMON-SINGLE-SOURCE |
| **方法归并+语义化** | `b983b9292` 4 个校验方法归并为 `verifyCrossZone`/`verifyNonCrossZone`，删死参数 orgId/promotionId 并迁移 9 处调用 | 同类判定收敛为语义化方法，删死参数要迁移全部调用点，写进 COMMON-SINGLE-SOURCE |
| **注释写"为什么"** | `c343df87b`："首次提交保持 null（与原版一致），空串可能被后端误判为已传申请 id"；`cross_zone_scope_enum.dart`："路由参数可能为 null 或非法值，匹配不到时按省外处理" | 注释记录边界条件与决策原因，不只描述做了什么，写进 COMMON-DOC |
| **逐条列改动** | 每个 commit body 都是 `* 属于：...` + `* 改动：` 多条，细到"暴露 getter""加占位 getter（后端未定）" | 提交信息模板（项目 workflow.md 已有），写进 COMMON-GIT |
| **历史快照兼容** | `edc5f918b`/`9c3d348d7` "兼容历史快照发货方式并兜底省内标识""恢复发货仓分组 Bean 兼容历史审批快照" | 改数据结构要考虑历史数据兼容，写进 FLUTTER-DATA |

### 需求 B：购物车响应处理收敛（11/16–11/18，约 15 个 commit）

| 手法 | 证据（commit） | 提炼出的规则 |
|---|---|---|
| **单一事实来源** | `1b81390b3` 静默口径收敛到 `_shouldHandleResponseSilently`，原话"避免两处口径漂移" | 一个判定只在一处定义，写进 COMMON-SINGLE-SOURCE（最高优先级） |
| **审查发现回归主动修** | 同一 commit："修复跨区申请 + data 为空 + 集合码时被静默导致零反馈中断的口径漏洞（审查发现的回归）" | 写完要审查自己改动的边界组合，写进 COMMON-ACCEPT |
| **大文件拆 extension part** | `0853e401e` `shopping_cart_center.dart` 676 行 → 拆出两个 `.part.dart`（408+344 行） | 职责按 extension 拆 part，写进 FLUTTER-ARCH |
| **错误码常量化+排序** | `ab0912e83` 3014 改用 `ApiResponseCode` 常量；`32b1fe4d2` 按 code 数值排序 | 魔法数字收口常量，写进 FLUTTER-DATA |
| **死代码清理** | `c154e637e`/`d2f58e097`/`e3c59863b` 多笔"移除死代码（均零调用方）" | 发现零调用方就删，写进 COMMON-QUALITY |
| **注释精简去重** | `e9987b666` "精简响应处理四处注释，消除重复" | 注释也怕重复，写进 COMMON-DOC |

### 需求 C：工程卡片组件化（10 月底–11 月初，约 20+ commit）

这是你 UI 习惯最密集的一批提交，原始动机是"卡片文件太大、改一处样式要翻半天"，最后沉淀出一套很明确的组件化手法。这批提交直接回答了你这次补的两个问题。

| 手法 | 证据（commit） | 提炼出的规则 |
|---|---|---|
| **私有 build 方法 → 独立 widget 文件** | `4f23a9e224` 把 `project_info_section.dart` 里 6 个有独立语义的 widget 拆成 `project_badge_row.dart` / `project_big_board_row.dart` / `project_card_header.dart` / `project_order_title_row.dart` / `project_product_item.dart` / `project_warning_banner.dart`；`bill_project_card.dart` 的 `_header()` 提升为 `ProjectCardHeader` | 写进 FLUTTER-WIDGET |
| **写死样式 → 构造默认参数** | `6d45fd270c`（padding/decoration/height）、`4d1a22ef23`（图标 size，注释"设计标定 20×20"）、`702600517d`（`style` 从可空 `??` 改成非空 `= TextStyles.medium14_409eff`）、`e58aef24d0`（私有常量 `_defaultShowingOrderCount` → `defaultShowingOrderCount` 构造参数）、`cecdfd957d`（展开按钮与底部按钮栏样式） | 写进 COMMON-UI-COMPONENT |
| **build 内派生逻辑 → 私有 getter** | `e0ff294afe` 把 `_showingOrders` / `_showExpandButton` / `_products` / `_showingProducts` 从 `build()` 局部变量提升为 getter；`a2ab48269e` 派生字段提升 getter 并规范空值展示 | 写进 FLUTTER-WIDGET |
| **两页复用而非复制** | `d9ae4ed421` `ProjectBigBoardSection` 两页复用；`fe52a63216` `ProjectInfoRow` 两页复用且配套 `project_info_row_test.dart`（108 行）；`8c5ee6b85a` 抽出 `ProjectInfoSection` | 写进 FLUTTER-WIDGET |
| **相似形态合并成开关参数** | `8e29a1f21c` 合并 `ShoppingCartBar` 与 `CustomOrderCart`，用 `showCartIcon` / `rightTxt` / `deletePrice` 区分商品库形态与开单页形态；删掉 313 行旧 `custom_cart.dart`，同步改 3 处页面 + widgetbook 用例 | 写进 COMMON-UI-COMPONENT |
| **重复样式收敛到专属组件** | `1314810565` 四处警告横幅统一改用 `ProjectWarningBanner`；`c2833fe579` 大盘优惠徽章改专属组件并修复占满整行 | 写进 COMMON-UI-COMPONENT |
| **去掉冗余嵌套** | `43aad44b20` `Padding→Container` 合并、多个 `SizedBox` 间距合并进 `Padding`、用 `Divider` 替手写阴影 `Container` | 写进 FLUTTER-WIDGET |
| **拆完配套 widget test** | `fe52a63216` 新增 `project_info_row_test.dart`；`d9ae4ed421` 同步改 3 个 widget test | 写进 COMMON-ACCEPT / FLUTTER-WIDGET |

---

## 2. 通用规则清单（COMMON-*）

> 这些不含 Flutter 概念，两个流程模板（通用 + Flutter）都能用。
> 全部来自 CODEBUDDY.md、你的提交习惯、官方 rules 通用部分。

### COMMON-CONTEXT — 先理解再改
- 动手前读直接相关文件与测试；需要历史背景时先看已有提交能否解释当前问题，能解释即止；确需追溯时限定在直接相关文件，不凭函数名猜意图。
- 报错贴全，不只看第一行就下手。
- 复杂改动先把改动计划落到本节点交付文档（要改的文件、思路、风险）：已有 design.md 的按方案执行；没有方案的先写计划再动手，不等口头确认。
- 大范围调研派子代理，避免污染主上下文。

**证据**：CODEBUDDY.md「通用工作流」；项目 rules/workflow.md「探索→规划」。

### COMMON-SINGLE-SOURCE — 单一事实来源（你的高频手法）
- 一个判定/口径/常量只在一处定义，其余地方复用，禁止手拼重复实现。
- 散落的同义判定收敛为语义化方法（如 `verifyCrossZone`/`verifyNonCrossZone`、`fromName`），限于本次改动触及的判定；同类问题在方案/评审中记录，不顺手全仓收敛。
- 删除死参数/死代码时必须迁移全部调用点，不留半截。

**证据**：`1b81390b3`（"单一事实来源""避免口径漂移"）、`b983b9292`、`8403dd342`、`32b1fe4d2`。

> **2026-12-04 全量规则审计**：按"无边界授权 / 缺停止条件"标准逐条过了全部 22 条规则，共修 6 条（含上文 COMMON-CONTEXT、COMMON-DESIGN-DELIVERABLE）。本轮另修 4 条：`COMMON-CODE-QUALITY` 复用优先补"命中即复用、未命中即新写"；`COMMON-SINGLE-SOURCE` 收敛限本次改动触及；`COMMON-ACCEPT` 边界组合限本次改动分支；`FLUTTER-EVENTBUS` 排查一轮不到即记录升级。参考口径同前：superpowers 终止状态 + OpenAI/Anthropic 完成标准 + `FLUTTER-WIDGET` 触发条件写法。其余规则无此类问题（`COMMON-SAFETY`/`COMMON-GIT` 为负面红线，`FLUTTER-WIDGET` 自带触发条件是好范例）。

### COMMON-DOC — 注释写"为什么"且排版工整
- 公开 API/参数写清用途；实现注释写清代码作用与边界条件。
- 注释要记录**决策原因、边界条件、兼容性约束**，不只描述做了什么。
- 函数与公开 API 的**文档注释必须分行排版**：说明、参数、返回值逐行写（Dart 用 `///` 每行一条），保证调用方在 IDE 悬浮提示里能看清；禁止把多段说明挤在同一行。
- 简洁不啰嗦，删除重复注释；不留 `print`/`console.log`/`debugger`/TODO 等调试残留。

**证据**：CODEBUDDY.md「代码风格」；`c343df87b`、`8403dd342`、`e9987b666`。

### COMMON-QUALITY — 不做没要求的改动
- 优先遵守项目既有约定，不引入新依赖、新风格。
- 不做顺手重构：修 bug 就修 bug，加功能就加功能。
- 发现零调用方的死代码可以删（这是你明确会做的），但要在 commit body 写明"均零调用方"。

**证据**：CODEBUDDY.md「代码风格」；`c154e637e`、`d2f58e097`。

### COMMON-UI-COMPONENT — UI 可复用性（通用模板也绑）
- 页面/组件里出现第二段有独立语义的 UI 块时，抽成独立组件文件，不要全塞在一个文件里影响阅读和复用。
- 组件的可变部分（文案、颜色、间距、尺寸、展示数量、显隐开关、回调）一律走构造参数，默认值取设计标定值，不要在 `build()` / `render()` 里写死属性；默认值来源注释写清（如"设计标定 20×20"）。
- 默认值用常量并标 `const`；不要"可空参数 + `??` 兜底"两套逻辑。
- 组件对外只依赖入参，不隐式读全局状态或上层 model。
- 同类 UI 形态优先合并成一个组件 + 形态参数，禁止复制两份相似组件。
- 复用项目已有的组件库与专属组件，不要内联重写相似组件。
- 抽组件同时补组件级测试（空数据、参数注入、回调）。

**证据**：需求 C 全部提交；你本次明确要求"能抽成独立 widget 的就抽成独立 widget，不要全塞在一个文件里面影响阅读，也不容易复用；多设置构造函数，尽量不要在内部实现中写死属性"。

**→ 放哪**：rule（design / implement / review）。通用模板绑 design、implement、review。

### COMMON-DESIGN — UI 还原与设计稿权威（通用模板也绑）
> 约束口径与自研 skill `design-analyzer`（摹客 JSON → 规格文档）的核对清单一致；skill 可导入时绑 design/implement，导入前靠本规则兜底。

- 项目有设计稿 spec/标注产物（如 design-analyzer 生成的规格文档）时，动手前先读对应 spec，把精确数值（色值/间距/圆角/字号/对齐/边框/背景）当权威，逐节点照值实现，不用近似值。
- 已标定的属性不得擅自改；**任何偏离必须先经用户确认，并在交付中标注「⚠ 偏离设计稿：xxx」**。
- spec 的结构旗标按文档说明实现：标"内容撑开"的由内容 + padding 撑开、不写死宽高；隐藏图层不渲染但保留占位；叠层节点按定位叠放、不按树顺序平铺。
- spec 中标注复用的相同结构，实现时提取为复用组件（衔接 COMMON-UI-COMPONENT）。
- UI 改动主动截图对比（移动端用模拟器截图，Web 用浏览器截图），不只靠肉眼。
- 抽组件后的默认参数必须与设计数值一致，改默认值要有明确指令并在交付文档标注偏差。
- 复用项目已有的组件库、颜色、尺寸、文本样式、常量资源。

**证据**：CODEBUDDY.md 第 8 行；"对齐设计稿"提交（`647dc43cf`、`7be2d23c5` 等）；design-analyzer SKILL.md 核对清单。

**→ 放哪**：rule（design / implement / review / UI 验收）。

### COMMON-DESIGN-DELIVERABLE — 方案设计交付契约（2026-12-04 新增）
> 节点交付契约类规则，**只绑 design 角色**（generic / flt / pin / issue-fix-production 四个），不进 review/implement。平台会把绑定的 rules 注入角色提示的 `## Rules` 段，12-04 试跑日志里 agent 直接引用过「single-source-of-truth violation per project rules」，证明规则确实生效，因此共用契约放规则比在四份 prompt 里各粘一遍更稳、更好维护。

- 方案设计按四个阶段推进，完成一个阶段的产物后立即进入下一阶段，不回头重复已完成的阶段。

1. 列问题清单（只读需求，不展开读代码）：从需求出发列出方案必须回答的问题——改哪些文件与符号、影响哪些调用方与状态、需要哪些回归防护、如何验证；逐条核对工作分支已有提交，能回答的问题标注提交号与覆盖点，已有提交能解释的不再查。
2. 一轮调研（带清单读代码）：先创建 design.md 五个章节的骨架；只读预计改动点及其直接调用链（调用方与被调方各一层），框架/第三方库只查本次用到的 API 用法、不读其实现；每拿到一个答案就填进骨架对应章节。清单上所有问题都有着落（答案，或写成假设与待确认项）即调研结束，不凭兴趣扩展阅读、不重复读同一文件。
3. 成稿：design.md 按「改动点 / 接口与状态影响 / 关键取舍及理由 / 风险 / 验证计划」完成成稿；每条结论附代码依据（路径/符号/提交号）；写明本次明确不做的范围；不留待定、TODO 或空节；验证计划只写命令与预期输出，实际执行归门禁/测试节点。
4. 自检交付：对照需求逐条核对覆盖度与章节完整性；唯一交付物是 design.md，代码改动归实现节点；信息不足时在 design.md 写明阻塞点与所缺信息，不在本节点继续无限追溯。

**证据**：12-04 `run-1796363918237705237` 的 design 节点越界跑 `flutter pub get/analyze`、写临时 Dart 实验脚本 14+ 分钟不出方案；平台内置 `generic-product-delivery-design` 的「只交付文档，无需代码仓库，不执行编码或 Git 操作」；本机 superpowers skills `brainstorming`（规格分节、自检、信息不足写阻塞）与 `writing-plans`（精确路径、不留占位、命令 + 预期输出）。写法刻意只说「交付什么、谁负责什么」，不逐条堆禁令。

**2026-12-04 二次修正（加停止条件）**：`run-1796370621634996245` 的 design 节点跑了 32 分钟、161 次工具调用仍没出 `design.md`，其中 `git show 3df3893f9` 查了 4 遍。根因不是模型名告警（`[claude-code:unrecognized_model] solution-design` 只是自建网关的提示，会话里 `anthropic/claude-sonnet-5@default` 正常输出 202 条），而是原规则只写「先核对已有提交」、没写**核对到什么程度可以停**——`COMMON-CONTEXT` 那句「git log/git blame 了解历史」又给了无边界授权，agent 严格执行规则，于是陷入考古。修正依据：OpenAI Codex 官方 best practices 的提示词四要素（目标 / 上下文 / 约束 / **完成标准**）、Anthropic prompting best practices 关于长任务应明确何时可停的说明、Boris Cherny 访谈总结的「目标 / 边界 / 验证 / 停止条件」四件套、以及 harness engineering 第七讲的 WIP=1 + 完成证据。落到写法上：三选一判定（已覆盖 / 需新增 / 信息不足）+ 拿到判定即转入写方案 + 同一提交只看一次；`COMMON-CONTEXT` 改为「先看已有提交能否解释当前问题，能解释即止，追溯限于直接相关文件」。备份 `loopforge-backup/rule-archaeology-stop-2026-12-04/`。

**2026-12-04 三次修正（结构化重构，不再是打补丁）**：第三次复发（`run-1796386610713536940`，35 分钟 / 76 次调用 / 0 段文字输出 / 无 design.md）暴露了"补丁摞补丁"的问题——二次修正后规则已是 7 条碎约束堆叠，二次修正的停止条件只管"核对已有提交"阶段，需求一半是"需新增"时 agent 又拿到无边界读代码的许可证。**这次参照范本把规则整体重构为四阶段流程**，不再逐条加约束：①Anthropic 官方 best practices 的 explore→plan→code→commit——调研与产出分离、每阶段有明确产物、探索只读；②superpowers `brainstorming` 的编号检查清单按序推进 + 终止状态写死；③superpowers `writing-plans` 的"文件结构先行（锁定分解决策的地方）""计划文档从第一步就是工作文件""禁止占位符"；④REPIT 工作流的"计划中价值最高的章节是本次绝对不做什么"。四阶段各自吸收原散点：问题清单（从需求出发、防 diff 驱动漫游 + 提交核对）、一轮调研（骨架先行 + 边界 + 查完即填，"清单清完即止"天然覆盖两个调研阶段）、成稿（章节 + 依据 + Out-of-Scope）、自检交付。备份 `loopforge-backup/prep-pub-git-2026-12-04/rule-COMMON-DESIGN-DELIVERABLE-before.json`。

**→ 放哪**：rule（仅 design）；对应 prompt 只保留领域声明和本领域验证命令口径，完整正文内联在 03 §1.4b。

### COMMON-IMPLEMENT-DELIVERABLE — 实现交付契约（2026-12-04 新增）
> 与 `COMMON-DESIGN-DELIVERABLE` 同构的过程契约，**只绑 implement 角色**（generic / flt / pin 三个）。design 三次复发的教训同样适用于实现阶段：implement 绑了 17 条碎约束却没有"从哪开始、到哪算完"的过程结构。结构来源同 1.4b：Anthropic explore→plan→code→commit 的执行侧、superpowers `writing-plans` 的逐任务推进 + TDD 步骤粒度、COMMON-ACCEPT 的映射表要求收编为第 4 阶段产物。

- 实现按四个阶段推进，完成一个阶段的产物后立即进入下一阶段：

1. 对齐方案（不写代码）：读 requirement.md 与 design.md，把本次要实现的 AC 整理成清单，标注每条涉及的文件与验证方式；方案与需求冲突或方案有缺漏时，先在 implementation.md 写明分歧与取舍，再按需求执行。
2. 逐条实现：按清单逐条实现，每条 AC 一个可验证单元；遵循 design.md 的改动点、分层与取舍，不扩大范围、不实现清单之外的改动。
3. 逐条验证：每条 AC 完成即跑对应验证（analyze/test/构建），失败先修再继续；覆盖本轮新增或修改的分支与数据流的边界组合。
4. 成稿交付：implementation.md 写「AC 编号 → 测试用例/验证方式」映射表、真实执行的命令与退出码、未完成项及原因；验证不通过的条目如实标注，不虚报完成。

**→ 放哪**：rule（仅 implement）；implement prompt 保留领域声明和映射表格式一句（与规则第 4 阶段呼应），其余行为约束全在 rules。落库 priority=105，规则总数 19→20。同日审计另修：`FLUTTER-BUILD` 库内正文与本文档对齐（补"运行入口以环境封装为准"一条，此前库内残留"命令加 fvm 前缀"旧版）；`COMMON-CONTEXT` "确认后再动手"改为"先写计划再动手，不等口头确认"（LOOP 中段无确认环节，原句在 pipeline 里是死锁）；flt-\*/pin-\* 八个角色补绑 `public-engineering`（通用 7 件套都绑了，专用角色漏了）。备份 `loopforge-backup/roles-rules-audit-2026-12-04/`。

> **COMMON-VERIFY 已取消，不建为规则**：流程的独立 review 节点已硬性保证"写与检分属不同 Agent"，规则再写一遍是冗余。有价值的两条（自我验证、边界组合）已并入下方 COMMON-ACCEPT。证据：CODEBUDDY.md「验证要求」第 39 行；`1b81390b3`（审查发现回归）。

### COMMON-GIT — 提交规范
- Conventional Commits：`type(scope): 简述`，type 为 `feat`/`fix`/`refactor`/`test`/`docs`/`chore`。
- bug 修复：`fix(模块名-bug<bug号>):`，无编号写 `fix(模块名-bug):`。
- 提交信息必须带多行 body：

```
type(scope): 简述

* 属于：需求/功能名称/模块名称
* 改动：
  - 具体改动 1
  - 具体改动 2
```

- 小块提交：**commit 按功能/事件拆分，功能边界即 commit 边界**，一个 commit 一个独立功能点，不按"是否跨模块"或文件数量机械拆（示例：功能实现一个 commit、对应页面一个 commit、从中提炼的复用抽象一个 commit）；scope 取本 commit 实际改动的模块名，跟随项目既有模块命名。
- 提交前 `git diff` 确认是预期改动，检查文档是否过时。
- 不直推 main/master，新建 feature 分支；不 `--force` 推共享分支，不 `--no-verify`。

**证据**：CODEBUDDY.md「Git 工作流」；项目 rules/workflow.md；你全部 5853 条提交的格式与拆分粒度。

### COMMON-SAFETY — 禁止事项
- 不装项目 manifest 之外的包（供应链风险）。
- 不执行 `rm -rf`、`git reset --hard`、`git clean -fdx` 等破坏性命令，除非用户点名。
- 不碰 `.env`、密钥、`~/.ssh/`、`~/.aws/` 等敏感路径。
- 不绕过权限系统或 hooks，看到 deny 就换思路或问用户。
- 不泄露凭据，不伪造测试或交付证据。

**证据**：CODEBUDDY.md「不要做的事」；平台自带 `public-engineering` 规则。

### COMMON-ACCEPT — 验收标准可测试 + 自我验证
- clarify 阶段把需求拆成编号验收标准（AC），每条必须可测试。
- implement 写"AC 编号 → 测试用例/验证方式"映射表，禁止写"现有测试已覆盖"这类无证据的话。
- test 阶段按 AC 逐条验证，写 test-report.md 记录命令、退出码、未验证范围。
- 写完必须能自我验证：跑测试/lint/类型检查；不能验证的主动说明，不虚报（原 COMMON-VERIFY）。
- 改完主动审查边界组合（如"空 data + 特定错误码"这类交叉情况），覆盖本次改动新增或修改的分支与数据流即可，不穷举历史代码的组合；验证优先跑单个测试文件，不整套跑（原 COMMON-VERIFY）。

**证据**：本次 Flutter LOOP 首跑的教训（测试只测 0→1、`implementation.md` 虚报覆盖）；平台自带模板 test 节点 design。

---

## 3. Flutter 规则清单

分档判据是**行为约束内容本身**，不是证据来源——证据都来自 flutter-pin-module 的提交，但只有内容依赖该项目具体事实的才进 3.2。

### 3.1 Flutter 语言级规则（FLUTTER-*）

> 适用于**任意 Flutter/Dart 工程**，是语言与工具链级规则，**不绑定某个项目**。
> 项目具体事实（目录名、封装类名、make 目标、FVM 版本号等）**不写进规则**，统一以目标仓库的 `rules/`、`Makefile`、`CODEBUDDY.md` 和实际代码为准——换项目、升版本都不用改规则。
> 证据来自你在 `flutter-pin-module` 的提交，只说明这些手法的来源，不是适用范围的限定。

### FLUTTER-ARCH — 分层与架构模式
- 动手前先读仓库的分层约定与 `lib/` 顶层结构，新代码跟随项目既有架构模式，**不引入项目未使用的架构/状态管理模式**。
- 项目处于模式迁移期时：新代码用新模式，不为兼容顺手扩散旧模式。
- 大文件按职责拆分，**按实际情况选 `part` / `mixin` / `extension` / 独立类等，不固定用一种**。判据是职责边界与可读性，不是文件行数。
- **分层分离：数据层、逻辑层、UI 层各管一摊，目标是可单元测试、好维护。**
- 数据层（Repository/提交器这类只发请求的类）只组装请求、发请求、返回结果并让调用方分流，不直接 toast/跳转/弹错误弹窗。
- 逻辑层（业务规则、校验、状态推导）放 VM/Manager/独立类，不依赖 UI 上下文，保证能脱离页面单测；校验按归属放置——页面能否执行的业务校验放页面 VM，跨页复用的抽独立 mixin/util。
- UI 层（State、页面 widget）负责渲染与交互反馈（toast/跳转/弹窗）；交互逻辑在**可复用或页面太臃肿**时再单独抽交互层（mixin/独立类）。
- 避免把大段业务逻辑、网络请求写在 Page 的 `build()` 中。
- `await` 之后使用 `BuildContext` 前检查 `mounted`（Flutter 通用异步坑）。

**证据**：需求 A/B 的 diff；`project` feature 三件套；项目 rules/architecture.md。

### FLUTTER-ROUTE — 路由统一入口
- 页面跳转统一走项目封装的路由入口，**禁止混用第二套路由方案**（项目主用封装 A 时，不得直接用 GetX 等自带导航）。
- 新增页面同步完成项目的路由注册三件套：路由名常量 → 路由表注册 → 需要拦截则加拦截逻辑（具体文件以项目为准）。
- 混编（add-to-app）项目的路由工厂复用既有注册表，**不另建第二张 routerMap**。
- 拦截器需要防循环拦截时用参数标记，不靠调用顺序隐式保证。
- 不引入项目里不存在的路由抽象层。

**证据**：代码实测 `Get.toNamed` 0 命中、封装入口 257 个文件在用；`route_factory.dart`、`route_interceptor.dart`。

### FLUTTER-DI — 依赖注入
- 依赖注入只走项目统一的 DI 容器与注册方式，不混用其他方案的直接注册。
- 改注解/注入配置后必须重新跑项目的代码生成命令，**不手改生成文件**。
- 纯逻辑类（Manager/Repository 等）优先构造器注入，便于测试。

**证据**：`injector.dart`、`injector.config.dart`；项目 rules/pitfalls.md。

### FLUTTER-EVENTBUS — 事件边界
- 事件总线只做**跨模块**通知/刷新信号。
- 订阅字段化：initState 订阅、`dispose` 必须 `cancel()`，否则回调会重复执行。
- 页面内状态、页面回传优先用 Stream 或路由 popCallback 闭包，不用事件总线。
- State 缓存复用导致 StreamBuilder 持旧流、"值变了 UI 不更新"时，定位到根因即用项目已有的刷新机制修复；一轮定位不到就记录现象、已排除项与当前怀疑并写进交付说明，不反复重试同一排查路径，不另造一套。

**证据**：`base/event_bus/`、`event/`、`base/state_management/mixins/rebuild_*`。

### FLUTTER-DATA — 网络与数据
- 网络请求统一走项目封装的请求层：统一 Dio/client 实例、统一结果模型、统一错误处理。**不建第二套**，否则拦截器、token 刷新不一致。
- 错误码用项目常量，不写魔法数字；新增错误码就近更新常量表。
- 改数据结构考虑历史数据兼容，保留旧字段兜底。
- 修改 API 定义 / JSON model / DI 后必须跑项目 codegen。

**证据**：`net/README.md`、`rest_client.dart`、`models/abstract_response.dart`；`ab0912e83`、`edc5f918b`、`9c3d348d7`；项目 rules/pitfalls.md。

### FLUTTER-WIDGET — widget 文件组织与拆分时机
> 构造参数化、默认值、形态合并、组件测试等**通用原则在 COMMON-UI-COMPONENT**，本条只补 Flutter 特有机制，不重复。

- 一个 widget 文件只放**一个可复用 widget**（加只服务它的私有 helper）。出现第二个有独立语义的 `Widget _xxx()` 就抽到同 feature 的 `widget/` 目录，类名与文件名一致。
- 拆分触发条件（满足任一）：跨页面复用、`build()` 超过约 80–100 行、嵌套超过 3 层、有独立的展开/勾选/显隐状态、需要单独 widget test。
- 私有 `_header()` 提升为公开 widget 时，数据与回调全部通过构造参数传入，不在新 widget 内引用外部 bean 或全局状态（COMMON-UI-COMPONENT 的 Flutter 落法）。
- 派生逻辑（可见列表、是否显示按钮、状态判断）写成私有 getter，不放 `build()` 局部变量。
- 组件空数据时返回 `SizedBox.shrink()`（margin 一并消失），避免无意义占位。
- widget test 覆盖四类：空数据不占位、注入样式生效、回调触发、形态切换。

**证据**：`4f23a9e224`、`6d45fd270c`、`4d1a22ef23`、`702600517d`、`e58aef24d0`、`e0ff294afe`、`d9ae4ed421`、`fe52a63216`、`8e29a1f21c` 等。

**→ 放哪**：rule（design / implement / review）。静态 gate 可做轻量告警（widget 文件 > 200 行提示），**不要硬阻塞**——阈值会误伤大骨架页。

### FLUTTER-BUILD — 构建环境与验证
- **Flutter 版本以项目 FVM 配置为准**（`.fvm/fvm_config.json` 等自动识别），**规则和脚本里不写死版本号**，项目升级版本零改动。
- 命令执行入口以工作流前置脚本提供的 wrapper 为准（如 prep 生成的 `.agentflow-bin/{flutter,dart}`）：**沙箱里禁止写 `~/fvm`，直接 `fvm flutter` 会失败**，必须用能写 SDK stamp/lockfile 的可写副本包装命令；本地开发无此限制时按项目 Makefile 的 fvm 用法即可。
- 验证命令以项目 Makefile/脚本封装为准（analyze / test / codegen 等），不自己拼命令绕过项目封装。
- 新增资源在 `pubspec.yaml` 注册，位图遵循项目多倍图约定。
- 不随意改 `dependency_overrides`（通常有兼容性注释）。
- add-to-app module 的构建事实（runner 生成机制、混编宿主验证边界）**不进规则**：由 prep 脚本与节点 prompt（ac-coverage 5.4.2 / ui-sim-verify 7.6）承载，项目仓库 `rules/` 为准；agent 真踩坑再按证据补。

**证据**：项目 rules/commands.md、pitfalls.md、Makefile。

---

### 3.2 flutter-pin-module 项目专用规则（PINMODULE-*）

> 行为约束依赖 flutter-pin-module 的具体事实，**只适用这个项目**，标识带 `PINMODULE-` 前缀、名称注明项目专用。
> 只绑到跑 flutter-pin-module 的角色（`pin-*`）；换其他 Flutter 项目时不绑，别照抄。

### PINMODULE-BASE — flutter-pin-module 基类体系（项目专用）
- 新页面/组件优先使用 `lib/base/` 统一基类体系（动手前读基类源码确认），不重复造基类已有的能力。
- 沿用基类时遵守其固定初始化流程（如 initState 的固定步骤），不绕过、不复制流程代码。
- 状态管理跟随页面所属体系：旧页面/简单页面用 Provider（基类既有机制），新的复杂页面用 RxDart（Manager + StreamBuilder）；不在 VM 里直接 `notifyListeners()` 一把梭，不为省事两套混用。

**证据**：`lib/base/base_state.dart` 等；项目 rules/dart-style.md。

> 曾设想的 `PINMODULE-BUILD`（module 独立 runner、FlutterBoost 宿主验证边界）**不建**：构建机制由 prep 脚本固化，验证边界已写进 ac-coverage（5.4.2）与 ui-sim-verify（7.6）的节点 prompt，规则层再写是重复。

---

## 4. 官方 skill 的取舍建议

> 平台 skill 库当前是空的，官方 skill 需要导入才能用。但对 opencode 只有文本注入、效果打折。
> 所以我把 26 个官方 skill 分成三档：**值得导入** / **看场景** / **不建议**。

### 值得导入（4 个：3 个官方 + 1 个自研，绑实现/测试角色）

| skill | 来源仓库 | 为什么 |
|---|---|---|
| `design-analyzer` | **自研**（`~/Documents/work/codes/skills/design-analyzer`，摹客 JSON → 规格文档） | 直接治"设计稿还原不准"：spec 数值权威、偏离必须确认标注、结构旗标按文档实现，与 COMMON-DESIGN 口径一致；绑 design / implement |
| `dart-write-documentation` | dart-lang/skills | 直接治"没注释"，与 COMMON-DOC 呼应，给 Effective Dart 的 `///` 格式细则 |
| `flutter-add-widget-test` | flutter/agent-plugins | 治"测试不覆盖"，给 WidgetTester 的标准写法（你工程 widget test 很薄弱） |
| `dart-run-static-analysis` | dart-lang/skills | 给 `dart analyze` + `dart fix --apply` 的标准流程，与 FLUTTER-BUILD gate 互补 |

### 看场景导入（与你重构方向相关）

| skill | 适配理由 | 风险 |
|---|---|---|
| `flutter-apply-architecture-best-practices` | 讲分层/MVVM/Repository，与 FLUTTER-ARCH 语言一致 | **它推荐 ChangeNotifier + go_router，与你项目的 get_it + RouteUtil + RxDart 冲突**。若要导入，必须同时在 FLUTTER-ARCH 写明"以项目约定为准"，否则 AI 会写出官方但错误的代码 |
| `dart-add-unit-test` | Manager 是纯 Dart，适合单测 | 你工程单测很少，先补基础设施再说 |
| `dart-resolve-package-conflicts` | `dependency_overrides` 多兼容性问题 | 场景低频 |

### 不建议导入
- 其余依赖 Dart MCP server 的（`flutter-fix-layout-issues`、`dart-fix-runtime-errors` 等）：LoopForge 的 opencode 环境没有 Dart MCP，skill 里要求的工具调用做不到。
- 与你技术栈冲突的：`flutter-setup-declarative-routing`（go_router，你用 RouteUtil）、状态管理相关（你用 get_it+RxDart，非官方 ChangeNotifier）。

### 官方 rules 的处理
- 官方 `flutter/agent-plugins/rules/` 目录只有 `flutter-hot-reload.md`（一个规则）。中文文档站提到的 `rules.md`/`rules_10k.md` 是历史版本，GitHub 上已不存在。
- 结论：**官方 rules 对你价值很低**，你的 `~/.codebuddy/CODEBUDDY.md` + 项目 `rules/*.md` 已经比它完整得多，直接用第 2、3 节的提炼即可。

---

## 5. 与项目现有 rules 的差异（必须知道）

你项目 `rules/` 是 10/29 写的，11 月代码已演进。提炼时做了这些修正：

| 项目 rules 说法 | 代码实际 | 处理 |
|---|---|---|
| architecture.md："只有少量页面用 Get.to/Get.back" | `lib/` 中 `Get.toNamed`/`Get.to` **0 命中** | FLUTTER-ROUTE 改为"禁止用 GetX 导航" |
| pitfalls.md：FVM 当前 `3.27.4` | `.fvm/fvm_config.json` 是 `3.47.2` | FLUTTER-BUILD 改为"以项目 FVM 配置为准，不写死版本号" |
| 未提及 RxDart Manager 新架构 | `project` feature 已是 Manager + Repository + StreamBuilder | FLUTTER-ARCH 补入"新架构优先" |
| 未提及"单一事实来源" | 你 11 月高频手法（`1b81390b3` 等） | 新增 COMMON-SINGLE-SOURCE |
| 未提及写检分离 | CODEBUDDY.md 第 39 行明确要求 | 由流程独立 review 节点保证；自我验证两条并入 COMMON-ACCEPT，不设独立规则 |
| 未提及 widget 拆分/构造参数 | 10 月底–11 月初约 20+ commit 的系统性手法（需求 C） | 新增 COMMON-UI-COMPONENT、FLUTTER-WIDGET |
| pitfalls.md："独立运行需注释 module 配置块" | `CompileMode` 按包名自动判定，`make run-ios` / `run-android` 直接跑隐藏 runner | 纠偏由 FLUTTER-BUILD「验证命令以项目 Makefile 封装为准」承载；`PINMODULE-BUILD` 不建（见 3.2 尾注），仅 UI/交互可独立跑、完整功能须混编宿主，写进节点 prompt |

> 建议：你后续可以把这几处差异同步回项目 `rules/*.md`，让 CodeBuddy 本地开发和 LoopForge 规则一致。但那是另一个动作，本清单不替你改。

---

## 6. 2026-12-07 变更：design 角色规则解绑

四个 design 角色已落库解绑实现侧规则（只动 `rules` 数组，规则正文未改）。本文件第 2、3 节的规则正文全部仍然有效，只是**绑定范围**变了：

| 角色 | 解绑（design 阶段不再注入） | 落库后 rules | version |
|---|---|---:|---:|
| `pin-design` | FLUTTER-ROUTE, COMMON-UI-COMPONENT, COMMON-DESIGN, FLUTTER-WIDGET, COMMON-CODE-QUALITY | 6 | 8 |
| `flt-design` | 同上 | 5 | 9 |
| `generic-frontend-delivery-design` | COMMON-UI-COMPONENT, COMMON-DESIGN, COMMON-CODE-QUALITY | 4 | 10 |
| `issue-fix-production-design` | COMMON-CODE-QUALITY | 2 | 7 |

**为何解绑 `COMMON-CODE-QUALITY`**：其正文含"复用优先：写新代码前先搜索项目内等价实现"，绑在 design 会主动增加读文件轮次；它仍绑在 implement/review 上，代码质量保障不受影响。`COMMON-DESIGN` 解绑后若 UI 还原类需求方案偏航，可单点回绑。

**注意**：`flt-design` / `pin-design` 实时库里**已有 `public-engineering`**（12-04 21:30 之后补绑），不要再按旧文档判断为缺失。

完整审计、SQL、回滚与验证记录在 `~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/design-slim-2026-12-07/`。

### 2026-12-07 追加：`COMMON-DESIGN-DELIVERABLE` 加数字预算

第 1.4b 节的规则正文已在第 2 阶段末尾追加一句（落库验证通过，content 550→642 字符）：

> 调研预算至多 20 次工具调用（一批并行调用计 1）：到预算即停止调研立即成稿，未读到答案的问题以假设代替并列入待确认项，最后一步用于落盘 design.md，不允许预算耗尽仍无产物。

设计依据（详见 `numeric-budget-research-2026-12-07.md`）：主流框架默认共识带 10–25 轮；Anthropic 调研系统披露调研类任务 3–10/10–15 次工具调用；SDK `task_budget` 哲学是"预算告知模型让它自行收敛"。配套 Runner 硬闸 `CLAUDE_CODE_MAX_TURNS=100`（plist EnvironmentVariables + env 文件），安全网与真预算分层，命中后 attempt 2 可恢复。

### 2026-12-07 追加：issue-fix 系列角色规则重绑 + pin-issue-fix 新角色

7 个 `issue-fix-production-*` 角色原绑 `public-engineering-flutter-minimal`（demo 项目残留）已重绑为镜像 `generic-frontend-delivery-*` 的通用集；新建 7 个 `pin-issue-fix-*` 角色镜像 pin 交付 LOOP 绑定（design 6 条含 `COMMON-DESIGN-DELIVERABLE` 软预算、implement 20、review 13、test 3）。详见 `02-workflow-templates-design.md` 第 9 节与备份目录 `pin-issue-fix-2026-12-07/`。

---

## 7. 规则设计约定：正文自包含，不交叉引用规则 ID（2026-12-08）

平台按角色 `payload.rules` 数组逐条注入 `## Rules` 段，**不递归展开规则之间的引用**。所以规则 A 正文里写“衔接规则 B”时，若某角色只绑 A 没绑 B，B 的正文根本没注入，那句话就是悬空引用——模型要么忽略，要么凭猜测补内容。规则绑定关系本来就该只在角色的 `rules` 数组里表达。

约定：

- 规则正文**不写其他规则 ID**；需要协同表达时把约束语义直接写全，每条规则自包含。
- 新增或修改规则时，先检查正文里有没有其他规则 ID，有就改成自包含表述。
- 跨规则的配合关系写在本知识文档里，不要写进规则正文。

2026-12-08 清理：

- `COMMON-SINGLE-SOURCE` 的“……不顺手全仓收敛（衔接 COMMON-CODE-QUALITY 范围约束）”改成“……不顺手全仓收敛。”。原因：12-07 design 瘦身解绑 `COMMON-CODE-QUALITY` 后，5 个 design 角色只剩悬空引用。
- 全库审计 23 条规则：其余 3 处交叉引用（`COMMON-CODE-QUALITY` → 3 条、`COMMON-DESIGN` → `COMMON-UI-COMPONENT`、`FLUTTER-WIDGET` → `COMMON-UI-COMPONENT`）的绑定角色 100% 一致，暂未改；新规则按上述约定不要再写引用。
- `COMMON-ARTIFACT-REUSE` 正文无任何规则 ID 引用，自包含。
- 清理后复核：悬空引用 0 处，规则 23 条、角色 31 个未变。备份与 SQL 在 `~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/rule-selfcontained-2026-12-08/`。

### COMMON-STATIC-GATE-RESPONSE — 静态门禁协作（2026-12-08 新增）

> 绑定 3 个 Flutter LOOP 的 implement 角色（`flt-implement` / `pin-implement` / `pin-issue-fix-implement`），priority 112。背景：gate（静态门禁）script 节点失败时自动打回的 Reason 只有 `Run: exit status 1`，implement 拿不到具体原因；规则要求 implement 先读工作区 `gate-report.md`（含 analyze 新增明细、测试新增失败名单、存量失败名单）再修复。同时固化命名豁免约定：工程存量常量为 SCREAMING_SNAKE_CASE 风格，新常量跟随文件既有风格时必须加 `// ignore: constant_identifier_names` 行级豁免；修复目标只有"基线外新增"，存量 lint / 存量测试失败一律不扩大处理范围。备份与 SQL 在 `loopforge-backup/gate-upgrade-2026-12-08/`。
