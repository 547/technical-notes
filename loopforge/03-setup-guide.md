# LoopForge 模板搭建操作手册（照做即可）

> 纯操作手册，每步做完就勾选。**本文自包含**：20 条规则正文、各角色 prompt 全文、设计稿交付约定、已知坑都已内联，照着本文做即可，不必翻其他文档。`01-rules-distilled.md`（规则证据）与 `02-workflow-templates-design.md`（设计依据）只是背景材料，不是操作前置。
>
> 生成时间：2026-12-01；最后校对：2026-12-04

---

## 第 0 步：准备

- [ ] 打开 LoopForge 管理后台，确认能访问 `https://loopforge.wlab.de5.net`
- [ ] 确认本机 Mac Runner 在线、`flutter-minimal` 项目已共享给 Runner
- [ ] 右上角项目选择器切到 **`FM · flutter_minimal`**（注意是下划线，不是连字符；项目显示名是 `project_key · name`，不是 id）
- [ ] 若下拉里没有 `FM · flutter_minimal` → 它是**归档**了不是删除，按 2.0a 的隐藏接口恢复，**不要新建同名项目**
- [x] prep/gate 脚本已就位：`flutter-delivery` 的两个 script 节点已从旧工作流**逐字节复制**（2026-12-02 完成）；旧工作流已删，删前快照在 `~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/deleted-flutter-minimal.json`

---

## 第 1 步：建规则资产（20 条）

平台「规则」页逐条新建，每条填 6 个字段：**名称、标识、描述、优先级（数字，越大越先注入，默认 100）、是否作为全局规划、具体的行为和约束**。与平台实际字段的对应：`名称`=name、`标识`=id、`优先级`=priority、`具体的行为和约束`=content、`是否作为全局规划`=平台的「共享(shared)」开关；「描述」是给这条规则的一句话概括——页面有独立描述栏就填那里，没有就作为 content 的第一行。下面每条的 6 个字段都是最终值，照填；"行为和约束"文本块整段复制进输入框。

规则分三档（分档判据是**约束内容本身**，不是证据来源）：

- `COMMON-*`（11 条）：通用工程约束，其中「UI 组件复用」「UI 还原与设计稿权威」偏前端 UI，「方案设计交付契约」只绑 design 角色；
- `FLUTTER-*`（7 条）：任意 Flutter/Dart 工程通用，**内容不含任何项目细节**；
- `PINMODULE-*`（1 条）：**flutter-pin-module 项目专用**，约束依赖该项目具体事实（`lib/base/` 基类体系、Provider/RxDart 双轨）。规则本身没有项目绑定字段，收口靠角色：**只出现在 `pin-*` 角色（projectId=`flutter-pin-module`）的 rules 里**，`flt-*` 和通用角色一律不绑。

优先级分档（数值越大越先注入）：**120 = 安全红线**；**110 = 架构/流程红线（违反必须打回）**；**105 = 节点交付契约**；**95 = 组件/UI/架构强约束**；**90 = 一般质量约束**；**80 = 惯例提示**。
"是否作为全局规划"即 shared：**20 条一律选"是"（勾共享）**。原因：`pin-*` 角色归属 flutter-pin-module，却要复用建在 flutter-minimal 下的 FLUTTER-* 规则，shared=false 会绑不到；早先"FLUTTER-*/PINMODULE-* 选否"的写法已废止，下表各条"是否作为全局规划"列按此统一填"是"。

### 1.1 上下文先行

| 字段       | 值                           |
| -------- | --------------------------- |
| 名称       | 上下文先行                       |
| 标识       | COMMON-CONTEXT              |
| 描述       | 动手前先读代码与历史，贴全报错；复杂改动先出计划再执行 |
| 优先级      | 90                          |
| 是否作为全局规划 | 是                           |

具体的行为和约束：

```text
- 动手前读直接相关文件与测试；需要历史背景时先看已有提交能否解释当前问题，能解释即止；确需追溯时限定在直接相关文件，不凭函数名猜意图。
- 报错贴全，不只看第一行就下手。
- 复杂改动先把改动计划落到本节点交付文档（要改的文件、思路、风险）：已有 design.md 的按方案执行；没有方案的先写计划再动手，不等口头确认。
- 大范围调研派子代理，避免污染主上下文。
```

### 1.2 单一事实来源

| 字段       | 值                         |
| -------- | ------------------------- |
| 名称       | 单一事实来源                    |
| 标识       | COMMON-SINGLE-SOURCE      |
| 描述       | 一个判定/口径/常量只在一处定义，禁止手拼重复实现 |
| 优先级      | 110                       |
| 是否作为全局规划 | 是                         |

具体的行为和约束：

```text
- 一个判定/口径/常量只在一处定义，其余地方复用，禁止手拼重复实现。
- 散落的同义判定收敛为语义化方法（如 verifyCrossZone/verifyNonCrossZone、fromName），限于本次改动触及的判定；同类问题在方案/评审中记录，不顺手全仓收敛。
- 删除死参数/死代码时必须迁移全部调用点，不留半截。
```

### 1.3 注释规范

| 字段       | 值                                         |
| -------- | ----------------------------------------- |
| 名称       | 注释规范                                      |
| 标识       | COMMON-DOC                                |
| 描述       | 注释记录决策原因/边界条件/兼容性约束；文档注释分行排版；简洁不重复，不留调试残留 |
| 优先级      | 90                                        |
| 是否作为全局规划 | 是                                         |

具体的行为和约束：

```text
- 公开 API/参数写清用途；实现注释写清代码作用与边界条件。
- 注释要记录决策原因、边界条件、兼容性约束，不只描述做了什么。
- 函数与公开 API 的文档注释必须分行排版：说明、参数、返回值逐行写（Dart 用 /// 每行一条），保证调用方在 IDE 悬浮提示里能看清；禁止把多段说明挤在同一行。
- 简洁不啰嗦，删除重复注释；不留 print/console.log/debugger/TODO 等调试残留。
```

### 1.4 改动最小化

| 字段       | 值                        |
| -------- | ------------------------ |
| 名称       | 改动最小化                    |
| 标识       | COMMON-QUALITY           |
| 描述       | 不做没要求的改动：不顺手重构、不引入新依赖新风格 |
| 优先级      | 90                       |
| 是否作为全局规划 | 是                        |

具体的行为和约束：

```text
- 优先遵守项目既有约定，不引入新依赖、新风格。
- 不做顺手重构：修 bug 就修 bug，加功能就加功能。
- 发现零调用方的死代码可以删，但要在 commit body 写明"均零调用方"。
```

### 1.4a 代码质量基线（2026-12-03 新增）

| 字段       | 值                        |
| -------- | ------------------------ |
| 名称       | 代码质量基线                    |
| 标识       | COMMON-CODE-QUALITY           |
| 描述       | 可读性/单一职责/复用/合理抽象/健壮性/状态清晰；范围限于本次改动，范围外只记录不修改 |
| 优先级      | 90                       |
| 是否作为全局规划 | 是                        |

具体的行为和约束：

```text
- 可读性：命名准确表达意图，不用含糊缩写；函数小而聚焦，嵌套不超过 3 层，复杂条件提前返回。
- 单一职责：一个类/函数/组件只做一件事；本次改动涉及的职责混杂代码，在方案中拆分。
- 复用优先：写新代码前先搜索项目内等价实现，命中即复用、未命中即新写并在交付说明中写明未命中；通用逻辑两处重复即抽公共方法/常量，UI 块抽组件（衔接 COMMON-SINGLE-SOURCE、COMMON-UI-COMPONENT，不降低其要求）。
- 合理抽象：为已出现的变化抽象，不为假想的将来抽象（YAGNI）；接口不泄漏实现细节，不留无用参数。
- 健壮性：处理空值、越界与异常路径；不吞异常、不静默失败，错误向上传播或明确兜底；异步操作覆盖失败态。
- 状态清晰：状态归属明确，避免全局可变状态和隐式共享。
- 范围约束：以上要求作用于本次改动涉及的代码；范围外的质量问题只在评审中记录，不顺手修改（衔接 COMMON-QUALITY）。
```

> 与相邻规则的边界（2026-12-03 全量比对后去重）：改动纪律归 COMMON-QUALITY（不合并——受众不同：QUALITY 是绑 review/implement 的纪律规则，本规则只对写/审代码的角色有意义，合并后"不做顺手重构"与"职责混杂要拆分"会同条打架）；口径/常量收敛归 COMMON-SINGLE-SOURCE、UI 抽组件归 COMMON-UI-COMPONENT（已衔接引用，不重复表述）；"遵循既有风格"由 COMMON-QUALITY 第 1 条与 FLUTTER-ARCH 覆盖，故本规则不再单列一致性条。绑定面：4 组 design / review / implement（generic / flt / pin / issue-fix-production 共 12 个角色）。

### 1.4b 方案设计交付契约（2026-12-04 新增）

| 字段       | 值                        |
| -------- | ------------------------ |
| 名称       | 方案设计交付契约                |
| 标识       | COMMON-DESIGN-DELIVERABLE |
| 描述       | 方案设计按「列问题清单 → 一轮调研 → 成稿 → 自检交付」四阶段推进，每阶段先有产物再进下一阶段；唯一交付物 design.md |
| 优先级      | 105                      |
| 是否作为全局规划 | 是                        |

具体的行为和约束：

```text
方案设计按四个阶段推进，完成一个阶段的产物后立即进入下一阶段，不回头重复已完成的阶段。

1. 列问题清单（只读需求，不展开读代码）：从需求出发列出方案必须回答的问题——改哪些文件与符号、影响哪些调用方与状态、需要哪些回归防护、如何验证；逐条核对工作分支已有提交，能回答的问题标注提交号与覆盖点，已有提交能解释的不再查。
2. 一轮调研（带清单读代码）：先创建 design.md 五个章节的骨架；只读预计改动点及其直接调用链（调用方与被调方各一层），框架/第三方库只查本次用到的 API 用法、不读其实现；每拿到一个答案就填进骨架对应章节。清单上所有问题都有着落（答案，或写成假设与待确认项）即调研结束，不凭兴趣扩展阅读、不重复读同一文件。
3. 成稿：design.md 按「改动点 / 接口与状态影响 / 关键取舍及理由 / 风险 / 验证计划」完成成稿；每条结论附代码依据（路径/符号/提交号）；写明本次明确不做的范围；不留待定、TODO 或空节；验证计划只写命令与预期输出，实际执行归门禁/测试节点。
4. 自检交付：对照需求逐条核对覆盖度与章节完整性；唯一交付物是 design.md，代码改动归实现节点；信息不足时在 design.md 写明阻塞点与所缺信息，不在本节点继续无限追溯。
```

> **为什么用规则而不是往四个 prompt 里各粘一遍**：平台把绑定的 rules 注入到角色提示（`## Rules` 段），12-04 试跑日志里 agent 就引用过「single-source-of-truth violation per project rules」，证明规则真的进提示并影响行为。四个 design 角色共用这条契约，改一处即可；prompt 只留领域声明和本领域的验证命令口径。写法参照内置 `generic-product-delivery-design` 的「只交付文档」，以及 superpowers `brainstorming`（规格分节 + 自检 + 信息不足写阻塞）/ `writing-plans`（不留占位、精确路径、命令与预期输出）——只说交付什么、谁负责什么，不堆"不许干啥"。**只绑 design 角色**，不绑 review/implement。
>
> **2026-12-04 二次修正**：`run-1796370621634996245` design 节点 32 分钟 / 161 次工具调用仍没出 `design.md`（`git show 3df3893f9` 查了 4 遍）。根因是原规则没有停止条件——只说"先核对已有提交"，没说判定到什么程度就停；`COMMON-CONTEXT` 的「git log/git blame 了解历史」又无边界。已改为「核对一次 + 三选一判定（已覆盖 / 需新增 / 信息不足）+ 拿到判定即转入写方案 + 同一提交只看一次」，并同步修 `COMMON-CONTEXT`（见 1.2）。参考：OpenAI Codex best practices 的目标/上下文/约束/**完成标准**四要素、Anthropic prompting best practices 的长任务停止条件、Boris Cherny 访谈总结的目标/边界/验证/停止条件、harness engineering 第七讲的 WIP=1 + 完成证据。**模型名 `unrecognized_model` 警告与此无关**：自建网关 `ai.wlab.de5.net` 不认识 `solution-design` 这个名字但照常路由，会话里 `anthropic/claude-sonnet-5@default` 正常输出 202 条。备份 `loopforge-backup/rule-archaeology-stop-2026-12-04/`。
>
> **2026-12-04 三次修正（结构化重构）**：第三次复发（run-1796386610713536940，35 分钟 / 76 次调用 / 0 文字输出）暴露"补丁摞补丁"问题——判定为"需新增"后二次修正的停止条件管不到读代码阶段。参照 Anthropic explore→plan→code→commit（调研与产出分离、每阶段有产物）、superpowers `brainstorming`（编号清单按序推进 + 终止状态）、superpowers `writing-plans`（文件结构先行、计划文档是工作文件、禁止占位符）、REPIT（Out-of-Scope 章节）把规则整体重构为**四阶段流程**（列问题清单→一轮调研→成稿→自检交付），每阶段有产物、有完成标志；"清单清完即止"天然覆盖"核对待提交"与"读现状代码"两个调研阶段。备份 `loopforge-backup/prep-pub-git-2026-12-04/rule-COMMON-DESIGN-DELIVERABLE-before.json`。

### 1.4c 实现交付契约（2026-12-04 新增）

| 字段       | 值                              |
| -------- | ------------------------------ |
| 名称       | 实现交付契约                          |
| 标识       | COMMON-IMPLEMENT-DELIVERABLE    |
| 描述       | 实现按「对齐方案 → 逐条实现 → 逐条验证 → 成稿交付」四阶段推进，每阶段先有产物再进下一阶段；implementation.md 为唯一过程交付物 |
| 优先级      | 105                             |
| 是否作为全局规划 | 是                               |

具体的行为和约束：

```text
实现按四个阶段推进，完成一个阶段的产物后立即进入下一阶段：

1. 对齐方案（不写代码）：读 requirement.md 与 design.md，把本次要实现的 AC 整理成清单，标注每条涉及的文件与验证方式；方案与需求冲突或方案有缺漏时，先在 implementation.md 写明分歧与取舍，再按需求执行。
2. 逐条实现：按清单逐条实现，每条 AC 一个可验证单元；遵循 design.md 的改动点、分层与取舍，不扩大范围、不实现清单之外的改动。
3. 逐条验证：每条 AC 完成即跑对应验证（analyze/test/构建），失败先修再继续；覆盖本轮新增或修改的分支与数据流的边界组合。
4. 成稿交付：implementation.md 写「AC 编号 → 测试用例/验证方式」映射表、真实执行的命令与退出码、未完成项及原因；验证不通过的条目如实标注，不虚报完成。
```

> **为什么新建而不是扩 COMMON-ACCEPT**：ACCEPT 横跨 clarify/implement/test 三阶段（各角色注入时都带其他阶段的条目），是"验收口径"；本规则是 implement 单阶段的过程结构（与 1.4b design 契约同构），只绑 3 个 implement。结构来源：Anthropic explore→plan→code→commit 的执行侧、superpowers `writing-plans` 逐任务推进 + TDD 步骤粒度；ACCEPT 的映射表要求收编为第 4 阶段产物。**只绑 implement**。

### 1.5 UI 组件复用

| 字段       | 值                                   |
| -------- | ----------------------------------- |
| 名称       | UI 组件复用                             |
| 标识       | COMMON-UI-COMPONENT                 |
| 描述       | 独立语义 UI 块抽独立组件；可变部分一律构造参数，不在渲染函数里写死 |
| 优先级      | 95                                  |
| 是否作为全局规划 | 是                                   |

具体的行为和约束：

```text
- 页面/组件里出现第二段有独立语义的 UI 块时，抽成独立组件文件，不要全塞在一个文件里影响阅读和复用。
- 组件的可变部分（文案、颜色、间距、尺寸、展示数量、显隐开关、回调）一律走构造参数，默认值取设计标定值，不要在 build()/render() 里写死属性。
- 默认值用常量并标 const；不要"可空参数 + ?? 兜底"两套逻辑。
- 组件对外只依赖入参，不隐式读全局状态或上层 model。
- 同类 UI 形态优先合并成一个组件 + 形态参数，禁止复制两份相似组件。
- 复用项目已有的组件库与专属组件，不要内联重写相似组件。
- 抽组件同时补组件级测试（空数据、参数注入、回调）。
```

### 1.6 Git 提交规范

| 字段       | 值                                                                             |
| -------- | ----------------------------------------------------------------------------- |
| 名称       | Git 提交规范                                                                      |
| 标识       | COMMON-GIT                                                                    |
| 描述       | Conventional Commits + 多行 body；commit 按功能/事件拆分、scope 取实际改动模块；不直推 main、不 force |
| 优先级      | 110                                                                           |
| 是否作为全局规划 | 是                                                                             |

具体的行为和约束：

```text
- Conventional Commits：type(scope): 简述，type 为 feat/fix/refactor/test/docs/chore。
- bug 修复：fix(模块名-bug<bug号>):，无编号写 fix(模块名-bug):。
- 提交信息必须带多行 body：

  type(scope): 简述

  * 属于：需求/功能名称/模块名称
  * 改动：
    - 具体改动 1
    - 具体改动 2

- 小块提交：commit 按功能/事件拆分，功能边界即 commit 边界，一个 commit 一个独立功能点，不按"是否跨模块"或文件数量机械拆（示例：功能实现一个 commit、对应页面一个 commit、从中提炼的复用抽象一个 commit）；scope 取本 commit 实际改动的模块名，跟随项目既有模块命名。
- 提交前 git diff 确认是预期改动，检查文档是否过时。
- 不直推 main/master，新建 feature 分支；不 --force 推共享分支，不 --no-verify。
```

### 1.7 安全红线

| 字段       | 值                           |
| -------- | --------------------------- |
| 名称       | 安全红线                        |
| 标识       | COMMON-SAFETY               |
| 描述       | 供应链、破坏性命令、敏感路径、权限与证据伪造的硬性禁止 |
| 优先级      | 120                         |
| 是否作为全局规划 | 是                           |

具体的行为和约束：

```text
- 不装项目 manifest 之外的包（供应链风险）。
- 不执行 rm -rf、git reset --hard、git clean -fdx 等破坏性命令，除非用户点名。
- 不碰 .env、密钥、~/.ssh/、~/.aws/ 等敏感路径。
- 不绕过权限系统或 hooks，看到 deny 就换思路或问用户。
- 不泄露凭据，不伪造测试或交付证据。
```

### 1.8 验收标准可测试

| 字段       | 值                                     |
| -------- | ------------------------------------- |
| 名称       | 验收标准可测试                               |
| 标识       | COMMON-ACCEPT                         |
| 描述       | 需求拆编号 AC 且可测试；实现写 AC→用例映射；测试按 AC 逐条记录 |
| 优先级      | 110                                   |
| 是否作为全局规划 | 是                                     |

具体的行为和约束：

```text
- clarify 阶段把需求拆成编号验收标准（AC），每条必须可测试。
- implement 写"AC 编号 → 测试用例/验证方式"映射表，禁止写"现有测试已覆盖"这类无证据的话。
- test 阶段按 AC 逐条验证，写 test-report.md 记录命令、退出码、未验证范围。
- 写完必须能自我验证：跑测试/lint/类型检查；不能验证的主动说明，不虚报。
- 改完主动审查边界组合（如"空 data + 特定错误码"这类交叉情况），覆盖本次改动新增或修改的分支与数据流即可，不穷举历史代码的组合；验证优先跑单个测试文件，不整套跑。
```

### 1.9 UI 还原与设计稿权威

| 字段       | 值                                    |
| -------- | ------------------------------------ |
| 名称       | UI 还原与设计稿权威                          |
| 标识       | COMMON-DESIGN                        |
| 描述       | 设计稿 spec 数值为权威；UI 改动截图对比；组件默认参数与设计一致 |
| 优先级      | 95                                   |
| 是否作为全局规划 | 是                                    |

具体的行为和约束：

```text
- 项目有设计稿 spec/标注产物（如 design-analyzer 生成的规格文档）时，动手前先读对应 spec，把精确数值（色值/间距/圆角/字号/对齐/边框/背景）当权威，逐节点照值实现，不用近似值。
- 已标定的属性不得擅自改；任何偏离必须先经用户确认，并在交付中标注「⚠ 偏离设计稿：xxx」。
- spec 的结构旗标按文档说明实现：标"内容撑开"的由内容 + padding 撑开、不写死宽高；隐藏图层不渲染但保留占位；叠层节点按定位叠放、不按树顺序平铺。
- spec 中标注复用的相同结构，实现时提取为复用组件（衔接 COMMON-UI-COMPONENT）。
- UI 改动主动截图对比（移动端用模拟器截图，Web 用浏览器截图），不只靠肉眼。
- 抽组件后的默认参数必须与设计数值一致，改默认值要有明确指令并在交付文档标注偏差。
- 复用项目已有的组件库、颜色、尺寸、文本样式、常量资源。
```

### 1.10 Flutter 分层与架构模式

| 字段       | 值                                                 |
| -------- | ------------------------------------------------- |
| 名称       | Flutter 分层与架构模式                                   |
| 标识       | FLUTTER-ARCH                                      |
| 描述       | 跟随项目既有分层与架构模式；数据层/逻辑层/UI 层分离（交互必要时再抽）；大文件按职责选方式拆分 |
| 优先级      | 95                                                |
| 是否作为全局规划 | 是                                                 |

具体的行为和约束：

```text
- 动手前先读仓库的分层约定与 lib/ 顶层结构，新代码跟随项目既有架构模式，不引入项目未使用的架构/状态管理模式。
- 项目处于模式迁移期时：新代码用新模式，不为兼容顺手扩散旧模式。
- 大文件按职责拆分，按实际情况选 part / mixin / extension / 独立类等，不固定用一种。判据是职责边界与可读性，不是文件行数。
- 分层分离：数据层、逻辑层、UI 层各管一摊，目标是可单元测试、好维护。
- 数据层（Repository/提交器这类只发请求的类）只组装请求、发请求、返回结果并让调用方分流，不直接 toast/跳转/弹错误弹窗。
- 逻辑层（业务规则、校验、状态推导）放 VM/Manager/独立类，不依赖 UI 上下文，保证能脱离页面单测；校验按归属放置——页面能否执行的业务校验放页面 VM，跨页复用的抽独立 mixin/util。
- UI 层（State、页面 widget）负责渲染与交互反馈（toast/跳转/弹窗）；交互逻辑在可复用或页面太臃肿时再单独抽交互层（mixin/独立类）。
- 避免把大段业务逻辑、网络请求写在 Page 的 build() 中。
- await 之后使用 BuildContext 前检查 mounted（Flutter 通用异步坑）。
```

### 1.11 flutter-pin-module 基类体系（项目专用）

| 字段       | 值                                                                               |
| -------- | ------------------------------------------------------------------------------- |
| 名称       | flutter-pin-module 基类体系（项目专用）                                                   |
| 标识       | PINMODULE-BASE                                                                  |
| 描述       | 仅适用 flutter-pin-module：优先用 lib/base/ 统一基类；状态管理跟随页面体系（旧/简单 Provider，新/复杂 RxDart） |
| 优先级      | 95                                                                              |
| 是否作为全局规划 | 是                                                                               |

具体的行为和约束：

```text
- 新页面/组件优先使用 lib/base/ 统一基类体系（动手前读基类源码确认），不重复造基类已有的能力。
- 沿用基类时遵守其固定初始化流程（如 initState 的固定步骤），不绕过、不复制流程代码。
- 状态管理跟随页面所属体系：旧页面/简单页面用 Provider（基类既有机制），新的复杂页面用 RxDart（Manager + StreamBuilder）；不在 VM 里直接 notifyListeners() 一把梭，不为省事两套混用。
```

### 1.12 Flutter 路由统一入口

| 字段       | 值                                 |
| -------- | --------------------------------- |
| 名称       | Flutter 路由统一入口                    |
| 标识       | FLUTTER-ROUTE                     |
| 描述       | 跳转统一走项目封装入口，禁混用第二套路由；新页面同步路由注册三件套 |
| 优先级      | 110                               |
| 是否作为全局规划 | 是                                 |

具体的行为和约束：

```text
- 页面跳转统一走项目封装的路由入口，禁止混用第二套路由方案（项目主用封装 A 时，不得直接用 GetX 等自带导航）。
- 新增页面同步完成项目的路由注册三件套：路由名常量 → 路由表注册 → 需要拦截则加拦截逻辑（具体文件以项目为准）。
- 混编（add-to-app）项目的路由工厂复用既有注册表，不另建第二张 routerMap。
- 拦截器需要防循环拦截时用参数标记，不靠调用顺序隐式保证。
- 不引入项目里不存在的路由抽象层。
```

### 1.13 Flutter 依赖注入

| 字段       | 值                                   |
| -------- | ----------------------------------- |
| 名称       | Flutter 依赖注入                        |
| 标识       | FLUTTER-DI                          |
| 描述       | 只走项目统一 DI 容器；改注解后必须重跑代码生成；纯逻辑类构造器注入 |
| 优先级      | 110                                 |
| 是否作为全局规划 | 是                                   |

具体的行为和约束：

```text
- 依赖注入只走项目统一的 DI 容器与注册方式，不混用其他方案的直接注册。
- 改注解/注入配置后必须重新跑项目的代码生成命令，不手改生成文件。
- 纯逻辑类（Manager/Repository 等）优先构造器注入，便于测试。
```

### 1.14 Flutter 事件总线边界

| 字段       | 值                                                 |
| -------- | ------------------------------------------------- |
| 名称       | Flutter 事件总线边界                                    |
| 标识       | FLUTTER-EVENTBUS                                  |
| 描述       | 事件总线只做跨模块通知；订阅必须 cancel；页面内回传用 Stream/popCallback |
| 优先级      | 95                                                |
| 是否作为全局规划 | 是                                                 |

具体的行为和约束：

```text
- 事件总线只做跨模块通知/刷新信号。
- 订阅字段化：initState 订阅、dispose 必须 cancel()，否则回调会重复执行。
- 页面内状态、页面回传优先用 Stream 或路由 popCallback 闭包，不用事件总线。
- State 缓存复用导致 StreamBuilder 持旧流、"值变了 UI 不更新"时，定位到根因即用项目已有的刷新机制修复；一轮定位不到就记录现象、已排除项与当前怀疑并写进交付说明，不反复重试同一排查路径，不另造一套。
```

### 1.15 Flutter 网络与数据

| 字段       | 值                                                 |
| -------- | ------------------------------------------------- |
| 名称       | Flutter 网络与数据                                     |
| 标识       | FLUTTER-DATA                                      |
| 描述       | 统一走项目封装请求层，不建第二套；错误码用常量；改 API/JSON/DI 后必须 codegen |
| 优先级      | 110                                               |
| 是否作为全局规划 | 是                                                 |

具体的行为和约束：

```text
- 网络请求统一走项目封装的请求层：统一 Dio/client 实例、统一结果模型、统一错误处理。不建第二套，否则拦截器、token 刷新不一致。
- 错误码用项目常量，不写魔法数字；新增错误码就近更新常量表。
- 改数据结构考虑历史数据兼容，保留旧字段兜底。
- 修改 API 定义 / JSON model / DI 后必须跑项目 codegen。
```

### 1.16 Flutter widget 文件组织与拆分时机

| 字段       | 值                                                                     |
| -------- | --------------------------------------------------------------------- |
| 名称       | Flutter widget 文件组织与拆分时机                                              |
| 标识       | FLUTTER-WIDGET                                                        |
| 描述       | 一文件一 widget；拆分触发条件；派生逻辑 getter；空数据不占位（构造参数等通用原则见 COMMON-UI-COMPONENT） |
| 优先级      | 95                                                                    |
| 是否作为全局规划 | 是                                                                     |

具体的行为和约束：

```text
- 一个 widget 文件只放一个可复用 widget（加只服务它的私有 helper）。出现第二个有独立语义的 Widget _xxx() 就抽到同 feature 的 widget/ 目录，类名与文件名一致。
- 拆分触发条件（满足任一）：跨页面复用、build() 超过约 80–100 行、嵌套超过 3 层、有独立的展开/勾选/显隐状态、需要单独 widget test。
- 私有 _header() 提升为公开 widget 时，数据与回调全部通过构造参数传入，不在新 widget 内引用外部 bean 或全局状态（COMMON-UI-COMPONENT 的 Flutter 落法）。
- 派生逻辑（可见列表、是否显示按钮、状态判断）写成私有 getter，不放 build() 局部变量。
- 组件空数据时返回 SizedBox.shrink()（margin 一并消失），避免无意义占位。
- widget test 覆盖四类：空数据不占位、注入样式生效、回调触发、形态切换。
```

### 1.17 Flutter 构建环境与验证

| 字段       | 值                                |
| -------- | -------------------------------- |
| 名称       | Flutter 构建环境与验证                  |
| 标识       | FLUTTER-BUILD                    |
| 描述       | 版本以项目 FVM 配置为准不写死；沙箱用 prep 的 wrapper，不用 fvm flutter；验证命令用项目封装 |
| 优先级      | 110                              |
| 是否作为全局规划 | 是                                |

具体的行为和约束：

```text
- Flutter 版本以项目 FVM 配置为准（.fvm/fvm_config.json 等自动识别），规则和脚本里不写死版本号，项目升级版本零改动。
- 命令执行入口以工作流前置脚本提供的 wrapper 为准（如 prep 生成的 .agentflow-bin/{flutter,dart}）：沙箱里禁止写 ~/fvm，直接 fvm flutter 会失败，必须用能写 SDK stamp/lockfile 的可写副本包装命令；本地开发无此限制时按项目 Makefile 的 fvm 用法即可。
- 验证命令以项目 Makefile/脚本封装为准（analyze / test / codegen 等），不自己拼命令绕过项目封装。
- 新增资源在 pubspec.yaml 注册，位图遵循项目多倍图约定。
- 不随意改 dependency_overrides（通常有兼容性注释）。
```

- [ ] 20 条已建完（查库确认，2.0a），**此步只核对**：6 个字段逐条对照；"是否作为全局规划"全部为"是"（shared=true）；"行为和约束"文本块无遗漏；`PINMODULE-BASE` 名称已注明项目专用，等 4.5 的 `pin-*` 角色来绑；`COMMON-DESIGN-DELIVERABLE` 只绑 design 角色，`COMMON-IMPLEMENT-DELIVERABLE` 只绑 implement 角色

---

## 第 2 步：通用角色评估结果（已按平台真实数据评完，不用你再填）

> 数据来源：2026-12-01 / 12-02 查平台数据库 `agents`、`rules`、`projects` 表的真实数据。  
> **结论：7 个通用角色全部"就地修"，不新建任何一个。**

### 2.0 规则名称对照（创建/编辑角色时页面只显示名称，不显示标识）

第 1 步建规则时你填的名称与本文档标识的对应关系，**全部按平台真实名称抄**（2026-12-02 查库确认）。下面所有表格的 rules 列一律写名称；括号里是标识，只给你核对用，页面上不用填。

| 平台显示名称（抄这个） | 标识（核对用） |
|---|---|
| 上下文先行 | COMMON-CONTEXT |
| 单一事实来源 | COMMON-SINGLE-SOURCE |
| 注释规范 | COMMON-DOC |
| 改动最小化 | COMMON-QUALITY |
| 代码质量基线 | COMMON-CODE-QUALITY |
| 方案设计交付契约 | COMMON-DESIGN-DELIVERABLE |
| UI 组件复用 | COMMON-UI-COMPONENT |
| UI 还原与设计稿权威 | COMMON-DESIGN |
| Git 提交规范 | COMMON-GIT |
| 安全红线 | COMMON-SAFETY |
| 验收标准可测试 | COMMON-ACCEPT |
| Flutter 分层与架构模式 | FLUTTER-ARCH |
| Flutter 路由统一入口 | FLUTTER-ROUTE |
| Flutter 依赖注入 | FLUTTER-DI |
| Flutter 事件总线边界 | FLUTTER-EVENTBUS |
| Flutter 网络与数据 | FLUTTER-DATA |
| Flutter widget 文件组织与拆分时机 | FLUTTER-WIDGET |
| Flutter 构建环境与验证 | FLUTTER-BUILD |
| flutter-pin-module 基类体系（项目专用） | PINMODULE-BASE |
| 工程与验证约束 | public-engineering（内置原版） |

### 2.0a 平台现状快照（2026-12-02 查库）

- **20 条规则已全部建完** ✅（2026-12-02 查库确认 17 条；2026-12-03 新增 `COMMON-CODE-QUALITY`（见 1.4a）；2026-12-04 新增 `COMMON-DESIGN-DELIVERABLE`（见 1.4b）与 `COMMON-IMPLEMENT-DELIVERABLE`（见 1.4c），现共 20 条）：12 条 `COMMON-*`（含 COMMON-DESIGN、COMMON-CODE-QUALITY、COMMON-DESIGN-DELIVERABLE、COMMON-IMPLEMENT-DELIVERABLE）+ 7 条 `FLUTTER-*` + `PINMODULE-BASE`，id 与本文档完全一致；另有 3 条内置规则 `public-engineering`（原版）/ `public-engineering-flutter-minimal` / `public-engineering-flutter-pin-module`（模板副本）。
- **谁创建的**：平台表里只有创建时间、没有创建者姓名字段（查库确认），无法查到具体账号；能确定的是——7 个 `*-flutter-pin-module` 副本是 **12-01 09:19 在界面上批量生成**的（非脚本、非本手册创建），`issue-fix-production-*` 是 12-01 03:24 内置模板自带，其余内置角色随模板初始化生成。需要追责/认领时按"创建时间 + 来源模板"定位即可。
- 平台项目只有 3 个：`flutter-minimal`、`flutter-pin-module`、`welcome`（LoopForge 体验项目）。**前端右上角项目选择器显示的是 `project_key · name`**，不是 id：`flutter-pin-module` 显示为 `FPM · flutter-pin-module`，`flutter-minimal` 显示为 **`FM · flutter_minimal`（下划线）**——切换项目时找后者，别以为项目没了。
- **如果 `FM · flutter_minimal` 不在下拉里：它是被归档了，不是删除**。查库证据：payload 里 `archivedAt=2026-12-01T09:13:00Z`、`archivedBy=1`，项目记录完好。**前端"项目配置"页没有恢复入口**（只有 全部/我参与的/待完善 三种筛选），要恢复只能调平台隐藏接口：在已登录的 LoopForge 页面按 F12 打开控制台，执行
  ```js
  await fetch('/api/projects/flutter-minimal/restore', { method: 'POST', credentials: 'include' })
    .then(async r => ({ status: r.status, body: await r.json().catch(() => null) }))
  ```
  **若粘贴被浏览器拦截**（控制台提示 `allow pasting`）：先手动敲入 `allow pasting` 回车，再粘贴上面的脚本——这是 Chrome DevTools 的防粘贴保护，不是平台报错。返回 200 后刷新页面，`FM · flutter_minimal` 就回来了；**千万不要新建同名项目**。
- **⚠ 绝对不要重建同名项目**：项目 id 是字符串主键（如 `flutter-minimal`），重建会分配新 id（如 `proj-xxx`），导致库里 **15 个角色**（generic 7 + issue-fix 7 + baseline 1；flutter-min 3 件套与 `sop-mx4437oq-lxdk` 废稿工作流已于 12-02 删除）、**1 条已完成需求**的 `projectId` 引用全部断链。若项目真的丢了，优先从 SOP 备份恢复原 id，别靠"新建一个同名的"。
- **前端"角色定义"页分两个 tab：`项目角色`（只显示当前项目，跟随右上角项目选择器）+ `共享角色`（shared=true 的角色，跨项目可见）**——截图已验证过该机制（当时 flutter-pin-module 视图的"项目角色 7"是 7 个副本，副本已于 12-03 删除）；现在 flutter-pin-module 视图的"项目角色"应是 4 个 `pin-*` + `ac-coverage`。
- **跨项目复用靠 `shared=true`，不靠改 projectId**：flutter-min 三件套 shared=true、projectId=flutter-minimal，照样出现在 flutter-pin-module 的"共享角色" tab 里。所以 2.2 里 **projectId 保持 flutter-minimal 不动**（它只是"来自哪个项目"的归属，不是可用性开关）。
- 平台上曾有 7 个 `generic-frontend-delivery-*-flutter-pin-module` 角色（12-01 09:19 通过界面批量生成的副本）：**已于 12-03 确认删除**——引用它们的废稿工作流 12-02 已删、run 记录核查无引用，删前快照在 `~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/deleted-generic-frontend-delivery-*-flutter-pin-module.json`。/flutter-pin-module 的角色需求由 4 个 `pin-*` 专用角色 + 共享的 generic 原件覆盖，**不要重建副本**（要副本就重建 4.5 的 `pin-*`）。
- `Flutter 最小交付 LOOP`（`flutter-minimal` 工作流）+ 专属角色 `flutter-min-clarify / flutter-min-deliver / flutter-min-implement`：**已于 12-02 经确认删除**（唯一 run 为成功历史记录、脚本已逐字节复制进 `flutter-delivery`）。删前快照：`~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/deleted-{flutter-minimal,flutter-min-clarify,flutter-min-implement,flutter-min-deliver}.json`（含 `/tmp` 备份的全部迁移，该目录重启会丢）。历史需求 run 详情引用的 `workflow_id=flutter-minimal` 已无定义，回看历史 run 时平台可能显示不全，属预期。
- **两个同名废稿已于 12-02 删除**（查库确认无任何运行记录，完整 payload 已备份到 `/tmp/loopforge-backup/`）：`sop-mx4hjwid-wg00`「前端交付 LOOP」（引用计划删除的 `-flutter-pin-module` 副本角色，删稿后这 7 个副本角色已无工作流引用，可安全删）、`sop-mx4437oq-lxdk`「Flutter 交付 LOOP」（12-01 模板实验稿）。**「前端交付 LOOP」「Flutter 交付 LOOP」两个名字现已腾空**，第 5/6 步新建时直接用，无同名冲突。


### 2.1 修哪些标识（写死到 id，照着找就行）

**⚠ 先看.UI 定位（截图验证过机制）**：前端"角色定义"页的项目角色 tab **只显示当前项目**的角色。7 个 `*-flutter-pin-module` 副本已于 12-03 删除；若你右上角选的是 **flutter-pin-module**，"项目角色"现在应是 4 个 `pin-*` + `ac-coverage`（都不用修）；generic 7 件套在"共享角色"tab 里直接看。

**要修的 generic 7 件套必须先做**：右上角项目选择器切到 **`flutter-minimal`** → "项目角色" tab → 在列表里找下面 7 个名称（同一名称可能还有 issue-fix 版，按更新时间区分，见下文）。

前端显示的是角色"名称"而不是标识。平台上名称大量同名："需求定型"×4、"方案设计 / 开发实现 / 独立评审 / 测试验证 / 发起 MR / 交付汇总"各×3，单看名字认不出要修哪个。区分办法见下面的表和 2.2 的改名建议。

**就地修这 7 个**（只改字段，**id 不动**）：

```text
generic-frontend-delivery-clarify
generic-frontend-delivery-design
generic-frontend-delivery-implement
generic-frontend-delivery-review
generic-frontend-delivery-test
generic-frontend-delivery-mr
generic-frontend-delivery-deliver
```

**不要动这些**（容易看混的）：

| 标识                                                                              | 前端名称                         | 是什么                                | 处理                                      |
| ------------------------------------------------------------------------------- | ---------------------------- | ---------------------------------- | --------------------------------------- |
| `generic-frontend-delivery-*-flutter-pin-module`（7 个，带后缀）                       | 同名（需求定型 等）                   | 通用角色的项目副本                          | **已于 12-03 删除**（删前快照在 loopforge-backup/），列表里不应再出现 |
| 共享角色 4 个（flutter-min-clarify / -implement / -deliver / baseline-align-resolver） | 需求定型 / 开发实现 / 交付汇总 / 基线对齐执行员 | shared=true 的跨项目角色，model=free-more | **历史快照**：flutter-min 三件套已于 12-02 随废稿删除；`baseline-align-resolver` 已于 12-03 删除（无工作流引用，备份也已按用户指令删除，彻底移除） |
| `issue-fix-production-*`（7 个）                                                   | 同名（需求定型 等）                   | issue-fix 内置模板自带（12-01 03:24 创建）   | 本文档管不着，别顺手改                             |

**前端怎么定位到要修的那个**：角色列表里同名角色靠**执行器、归属项目、更新时间**三项区分——

| 名称                                       | 要修的那个（generic 版）                                                                             | 别修的                                                                                            |
| ---------------------------------------- | -------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| 需求定型                                     | 执行器 `codebuddy`、项目 flutter-minimal、更新时间 12-01 03:02 → `generic-frontend-delivery-clarify`    | `flutter-min-clarify`（执行器已是 opencode）；项目 flutter-pin-module 的（副本）；12-01 03:24 创建的（issue-fix 版） |
| 方案设计 / 开发实现 / 独立评审 / 测试验证 / 发起 MR / 交付汇总 | 同上特征 → 对应 `generic-frontend-delivery-design / -implement / -review / -test / -mr / -deliver` | 项目 flutter-pin-module 的（副本）；12-01 03:24 创建的（issue-fix 版）                                       |

> generic 版 7 件套的更新时间都是 **12-01 03:02:40** 前后，issue-fix 版是 **03:24:33** 前后，按更新时间排序一眼可分。**修第一个角色时就把名称改成带"（通用）"后缀（见 2.2），改完 7 个后列表里再无歧义。**

### 2.2 统一要修的字段（上面 7 个标识各改这 5 处，就地处改，不动 id）

| 字段         | 现值（已查库确认）                                                     | 改成                          | 原因                                                                  |
| ---------- | ------------------------------------------------------------- | --------------------------- | ------------------------------------------------------------------- |
| 名称         | `需求定型` / `方案设计` / `开发实现` / `独立评审` / `测试验证` / `发起 MR` / `交付汇总` | 原名 + `（通用）` 后缀，如 `需求定型（通用）` | 平台同名角色 3–4 个，不改名前端永远认不出哪个是哪个；改名称不影响 id，工作流引用不受影响。**这里的「通用」只是与项目副本 / Flutter 角色区分，角色本身面向前端工程，不代表后端 / 脚本可直接套用**                    |
| executorId | `codebuddy`                                                   | `opencode`                  | 平台没配 CodeBuddy Key，任务会回退                                            |
| model      | 空（前端"模型"列显示 CodeBuddy）                                        | `free-more`                 | 与已成功试跑的 flutter-min 三件套对齐（它们 model=free-more + executorId=opencode） |
| shared     | NULL                                                          | ✅ 勾选                        | 勾上后出现在所有项目的"共享角色" tab，跨项目可复用；这是角色可用的开关                              |
| rules[0]   | 工程与验证约束（`public-engineering-flutter-minimal`）               | **工程与验证约束**（`public-engineering`，内置原版） | 现在绑的是 Flutter 定制版规则，通用模板应绑原版（已确认原版存在）。**页面上两条同名"工程与验证约束"、不显示 id**：在角色编辑页点开规则下拉，进入目标规则的浏览器地址栏 URL 里看 id，选 `public-engineering`（不带后缀）那条；若 URL 也看不出，用创建时间区分——内置原版早于 flutter-minimal 副本 |

**projectId 保持 `flutter-minimal` 不动**——它只是"来自哪个项目"的归属（前端"共享角色"列会显示"来自 flutter-minimal"），不是可用性开关；跨项目复用靠上面的 shared。

### 2.3 按角色补 rules / prompt

（下表"角色"列的短名对应 2.1 的 7 个标识：clarify = `generic-frontend-delivery-clarify`，design = `generic-frontend-delivery-design`，以此类推。）

| 角色 | rules 追加（页面显示名称，来自 2.0） | prompt 追加（要粘就整段粘） |
|---|---|---|
| clarify | 上下文先行、验收标准可测试 | **整段粘贴下方 `clarify` 完整 prompt 覆盖原 prompt**：内置原文既无编号 AC、也无设计稿那句，两句都是真缺口；不要按"在设计稿那句前插入"操作（内置 prompt 里根本没有那句） |
| design | 上下文先行、单一事实来源、UI 组件复用、UI 还原与设计稿权威、代码质量基线、**方案设计交付契约** | **prompt 不用补交付契约**（12-04 已提为规则 `COMMON-DESIGN-DELIVERABLE`，四个 design 角色共用）；只按下方全文覆盖，保留领域声明和"验证计划只写命令与预期、执行归 gate"一句 |
| implement | 11 条全部：工程与验证约束、上下文先行、单一事实来源、注释规范、改动最小化、代码质量基线、UI 组件复用、UI 还原与设计稿权威、Git 提交规范、安全红线、验收标准可测试、**实现交付契约** | **补这句**（粘在"完成本节点约定的工作并交付产物。"后）：`implementation.md 必须列「AC 编号 → 测试用例/验证方式」映射表；提交前 git diff 自检，确认无调试残留、无无关改动。` |
| review | 改动最小化、代码质量基线、注释规范、单一事实来源、UI 组件复用、UI 还原与设计稿权威 | **不用补**（内置 prompt 已含独立审查、REJECT、不得伪造；审查口径已在 rules；AC 反查由 `ac-coverage` 节点专职做） |
| test | 验收标准可测试 | **补这句**（同位置）：`test-report.md 必须列出 requirement.md 的全部 AC 编号，包括"未找到实现"的；未验证的写明原因。` |
| mr | 不加 | 不动（现有 6 步 MR 流程已足够细） |
| deliver | 不加 | 不动 |

> **别往 prompt 里粘 rules 原文**（审查口径在 rules 里已有，重复注入不改行为）。真缺口 3 处：clarify 的编号 AC + 设计稿路径、implement 的映射表格式、test 的列全部 AC——已分别落进下面三份完整 prompt。design 的交付契约 12-04 先写进 prompt，同日改为**规则 `COMMON-DESIGN-DELIVERABLE`**：四个 design 角色共用一份、改一处生效，prompt 不再重复。写法按 Anthropic / OpenAI 的正面口径（告诉模型"交付什么、谁负责什么"，不堆"不许干啥"），参考内置 `generic-product-delivery-design` 的"只交付文档"和 superpowers `brainstorming` / `writing-plans` 的分节、自检、不留占位要求；详见 1.4b。

**改后完整 prompt（整段复制粘贴，不要只粘表格里的那一句）**——以下是内置原文 + 上面真缺口的合并结果，粘贴后即覆盖原 prompt；review / mr / deliver 不用改。

`design`（通用-方案设计，2026-12-04 交付契约提为规则后的全文）：

```text
工作领域：前端页面、交互、可访问性与响应式。阅读已确认需求与可用代码，写出最小实现方案、接口影响、风险与验证计划到 design.md。未绑定仓库的新项目可在任务工作区设计和实现；修改已有系统或修复缺陷时必须取得相关源码，缺少时明确阻塞并请求补充。

完成本节点约定的工作并交付产物。

验证计划写要执行的命令与预期，实际执行属于后续 gate。

### 输入

- 任务需求：{{input}}
- 仓库上下文：{{repository}}
```

`clarify`（通用-需求定型）：

```text
工作领域：前端页面、交互、可访问性与响应式。确认目标、范围、用户、边界与可测试验收标准，输出 requirement.md。不要开始编码。

完成本节点约定的工作并交付产物。
验收标准必须编号（AC-1、AC-2…），每条可测试。
需求涉及设计稿时，requirement.md 必须写明设计稿产物的仓库路径（spec 文件与参考图），并把"按 spec 实现、偏离须标注"列入 AC；仓库内没有设计稿产物时明确写"无设计稿"，禁止只给在线链接。

### 输入

- 任务需求：{{input}}
- 仓库上下文：{{repository}}
```

`implement`（通用-开发实现）：

```text
工作领域：前端页面、交互、可访问性与响应式。依据 requirement.md 和 design.md 实现需求，保持范围最小；执行适用验证，记录实现、改动和验证到 implementation.md。

完成本节点约定的工作并交付产物。
implementation.md 必须列「AC 编号 → 测试用例/验证方式」映射表；提交前 git diff 自检，确认无调试残留、无无关改动。

### 输入

- 任务需求：{{input}}
- 仓库上下文：{{repository}}
```

`test`（通用-测试验证）：

```text
工作领域：前端页面、交互、可访问性与响应式。根据验收标准执行项目真实测试、构建及必要端到端场景。必要时修复问题并复测。将命令、退出码、结果、未验证范围写到 test-report.md。

完成本节点约定的工作并交付产物。
test-report.md 必须列出 requirement.md 的全部 AC 编号，包括"未找到实现"的；未验证的写明原因。

### 输入

- 任务需求：{{input}}
- 仓库上下文：{{repository}}
```

### 2.4 附带发现

- [ ] 7 个角色 prompt 的领域声明都是"前端页面、交互、可访问性与响应式"。跑后端/脚本类工程时顺手把这句换成对应领域；只影响 agent 自我定位，不影响流程。
- [ ] 已发布的 `flutter-minimal`、`welcome-workflow` 都没引用这 7 个角色，就地修不会波及现有流程。
- [ ] 2.1 列出的 7 个标识（`generic-frontend-delivery-clarify` / `-design` / `-implement` / `-review` / `-test` / `-mr` / `-deliver`）：2.2 五个字段逐个修完（含改名加"（通用）"后缀，改完列表里按名称搜"（通用）"应恰好 7 个）
- [ ] 2.3 的 rules / prompt 按表补完（注意追加的是 `COMMON-*` 等 20 条新规则，id 以 2.0 查库清单为准；design 的交付契约在规则里，不在 prompt 里）

---

## 第 3 步：新建通用角色 `ac-coverage`（两个模板共用）

先到「共享角色」tab 查 `需求覆盖核对（通用）` / `ac-coverage` 是否已存在：**平台上已有一个 `ac-coverage`（prompt 是旧版，缺 `### 输入` 三行）→ 直接进编辑页，用下面 prompt 全文整段覆盖即可，不用走新建向导**。只有确实不存在时才新建：前端是 3 步向导，**第 1 步"选起点"选 `空白`**（其他 4 个模板：开发实现 / 独立评审 / 独立测试 / 交付协调，都与 AC 反查职责不符，会带入不相关的基础 prompt）；第 2 步按下面字段表填；第 3 步粘贴下面 prompt 全文。无论新建还是覆盖，字段值与 prompt 都以本步为准。

| 字段 | 值 |
|---|---|
| id | `ac-coverage` |
| name | **需求覆盖核对（通用）**（与第 2 步通用角色命名规则一致） |
| shared | ✅ 勾选 |
| projectId | `flutter-minimal`（与第 2.2 步一致，保持原项目归属；跨项目靠 shared） |
| executorId | `opencode`（与第 2 步统一） |
| model | `free-more`（与成功试跑的角色一致） |
| rules | 验收标准可测试（`COMMON-ACCEPT`） |
| prompt | **若上一步判断为"已存在"→ 进编辑页把下面代码块整段覆盖；只有确实不存在、走新建向导时才选"空白"起点**（prompt 原本为空，整段粘入，不是"在自带 prompt 上追加"） |

**prompt 全文（整段复制）：**

```text
你是需求覆盖核对 agent。唯一职责：确认 requirement.md 的每一条 AC 都真实落到代码里，抓"需求写了但实现漏了"。你不是代码质量评审，不做设计评价。

### 输入
- 任务需求：{{input}}
- 仓库上下文：{{repository}}
- 上游产物：{{upstream}}

核对依据（从共享工作区读取，上游节点已按 artifactOutputs 落盘）：
- requirement.md 的编号 AC（唯一权威清单）
- design.md / implementation.md 的「AC → 测试用例」映射
- 本次变更的 git diff 与 test-report.md

执行步骤（必须从需求出发，不能从实现出发）：
1. 把 requirement.md 所有 AC 抄成清单，逐条编号，一条都不能跳过或合并。
2. 逐条在 git diff 里找实现证据：用 rg/grep 搜 AC 里的关键词、路由名、组件名、参数名。找不到就标 missing，不要靠"应该在别处实现了"推测。
3. 对照 implementation.md 的映射表：声称覆盖的 AC，实际 diff 里有没有对应代码？没有就是虚报。
4. 对照 test-report.md：该 AC 是 passed / 未验证 / 根本没测？未验证不算覆盖。
5. Flutter 额外：UI 类 AC 要确认对应 widget 存在、构造参数已暴露、widgetbook/UI flow 有对应用例；FlutterBoost/原生通道/登录态类 AC 若由宿主承担，显式标注 out-of-scope 并说明原因，否则算 missing。
6. 产出 ac-coverage-report.md，逐 AC 一行：
   | AC | 需求原文摘要 | 实现证据（文件/符号/diff） | 测试证据 | 判定(implemented/partial/missing/out-of-scope) | 说明 |
   末尾给统计：总数 / implemented / partial / missing / out-of-scope。
7. 任一 missing 或 partial：报告开头写 REJECT，列出漏实现 AC 与需求原文（人工在 accept 驳回后由 `rejectTo: implement` 自动回实现）；全部 implemented（out-of-scope 需人工确认）才写 PASSED。

禁止：
- 不要因为 implementation.md 写了"已实现"就判定 implemented，必须看 diff 里的实际代码。
- 不要把多个 AC 合并成一行核对。
- 不要改业务代码，只写 ac-coverage-report.md。
- 不要重复 review 的代码质量审查，也不要跑 flutter test。
```

- [ ] 角色建好：已存在的整段覆盖 prompt、不必走向导；新建的才选空白起点；prompt 是上面全文，名称带"（通用）"
- [ ] **已建的要把 prompt 覆盖成最新版**：平台上 `ac-coverage` 角色已存在（prompt 还是旧版"输入：requirement.md 的编号 AC…"）。上面这版在开头多了 `### 输入` 三行（`{{input}}` / `{{repository}}` / `{{upstream}}`），旧版缺这三行 → 运行时拿不到任务需求与仓库上下文，只靠工作区文件。改 prompt 不动 id，直接整段覆盖即可

---

## 第 4 步：新建 Flutter 语言级角色（4 个） + flutter-pin-module 项目专用角色（4 个）

角色按项目归属（截图验证）：`projectId` 决定"项目角色"tab 里看不看得见，跨项目可见靠 `shared=true`。"共享角色"tab 里的角色虽然归属别的项目，同样可被当前项目的工作流引用。因此 `flt-*` 归属试跑项目（`flutter-minimal`）、`pin-*` 归属 `flutter-pin-module` 并静态绑死 `PINMODULE-*` 规则——分组的意义是**规则的静态绑定和好认**，不是 projectId 强校验。新建时都勾 `shared=true`。

逐个新建。公共字段全部相同，只有 prompt/rules 不同。

公共字段：`shared=✅`、`executorId=opencode`、**`model=free-more`**（漏填会留默认 CodeBuddy，平台没配 Key 会回退）。`projectId`：**`flt-*` 用 `flutter-pin-module` 也可**——查库确认 `shared=true` 时 projectId 只是归属、不影响跨项目引用，已建的三个 `flt-*` 就是 `flutter-pin-module`，**不用为了对齐文档去改**；新建的可填 `flutter-minimal` 作试跑归属。`pin-*` 填 `flutter-pin-module`。

> **executorId 升级（2026-12-03 全部完成，详见 02 §5.2）**：方案——主写用 claude、检查用 codex（写检分离），按实现分界一刀切；模型名按平台步骤用途命名体系填。**⚠ `free-more` 模型已下架（2026-12-03 用户确认）**，opencode 现统一用 `deepseek-v4.1-flash-free`；本文档中残留的 `free-more` 均为历史快照记录，不要照抄回填。**✅ 已落库并回读验证（22 个角色）**：4 组 design → `claude`+`solution-design`；4 组 implement → `claude`+`implementation`；4 组 review + `ac-coverage` → `codex`+`independent-review`（需求核对与独立评审同源）；4 组 test → `codex`+`test-verify`；2 组 mr/deliver → `codex`+`code-dev`。clarify 留 `opencode`+`deepseek-v4.1-flash-free`（含 issue-fix 组从 codebuddy/NULL 统一）；`baseline-align-resolver` 已于 12-03 删除（孤儿角色，无工作流引用，备份一并删除）。issue-fix 组原为 codebuddy/NULL 一并统一。备份在 `loopforge-backup/cli-upgrade-2026-12-03/`。**换 executor 的角色先单独试跑一次再上正式需求**；`flt-ui-verify` 届时用 claude（读图）。

### 4.0 已建现状快照（2026-12-02 查库并已对齐）

照旧版做到 4.3 的用户，`flt-design` / `flt-implement` / `flt-review` / `ac-coverage` 四个角色**已经建好**，无需重建。查库后发现 3 处与新版文档的出入，**已于 2026-12-02 直接在平台库修正并回读验证**：

| 角色 | 原状态 | 修正内容 | 现状 |
|---|---|---|---|
| `flt-design` | prompt 多一句分层约定（与 FLUTTER-ARCH/COMMON-DESIGN 重复） | prompt 整段覆盖为 4.1 新版；12-04 交付契约先入 prompt、同日提为规则 `COMMON-DESIGN-DELIVERABLE` | ✅ 9 条 rules、prompt 292 字符（version=7）、shared=true、opencode、free-more |
| `flt-implement` | prompt 多整段"Flutter 工程专属约束"+ 禁止句（与 rules 重复） | prompt 整段覆盖为 4.2 新版 | ✅ 16 条 rules、prompt 284 字符、其余字段不变 |
| `flt-review` | rules 只有 9 条，缺「UI 还原与设计稿权威」 | rules 补绑 COMMON-DESIGN | ✅ 10 条 rules、prompt 已是新版未动 |
| `ac-coverage` | 已是带 `### 输入` 三行的新版 | 无需改 | ✅ 与本文第 3 步一致 |

> **2026-12-03 追加变更**：新增规则 `COMMON-CODE-QUALITY`（代码质量基线，正文见 1.4a），并绑定到 4 组 design / review / implement 共 12 个角色（generic、`flt-*`、`pin-*`、`issue-fix-production-*`；`pin-test`/`flt-test` 不绑，与 test 角色职责无关）。绑定后 rules 数：design 各 +1、review 各 +1、implement 各 +1（下文 4.1–4.3 与 4.5 表格已按新数字更新）。改动经 base64 SQL 落库并回读验证，备份在 `loopforge-backup/code-quality-2026-12-03/`。

> **2026-12-04 追加变更**：新增规则 `COMMON-DESIGN-DELIVERABLE`（方案设计交付契约，正文见 1.4b），只绑 4 个 design 角色（`flt-design` / `pin-design` / `generic-frontend-delivery-design` / `issue-fix-production-design`）；同时把原先塞在四个 prompt 里的「交付契约 / 职责边界」两段删掉，role prompt 只留领域声明和本领域验证命令口径。落库并回读验证：规则 priority=105、shared=true；四个角色版本 7/6/8/6，rules 数 9/10/7/3。备份在 `loopforge-backup/design-rule-2026-12-04/`。

> **2026-12-04 二次追加变更（角色规则全面整理）**：①新增规则 `COMMON-IMPLEMENT-DELIVERABLE`（实现交付契约，正文见 1.4c），绑 3 个 implement（generic / flt / pin）；②`FLUTTER-BUILD` 库内正文对齐本文 1.12（补"运行入口以环境封装为准"，清掉残留的"命令加 fvm 前缀"——沙箱里 fvm 必失败）；③`COMMON-CONTEXT` "确认后再动手"改为"先写计划再动手，不等口头确认"（LOOP 中段无确认环节）；④flt-*/pin-* 八个角色补绑 `public-engineering`（工程与验证约束，此前仅通用 7 件套绑了）；⑤clarify prompt 修复残句（"仓库路径…禁止只给在线链接"的字面省略号）。备份 `loopforge-backup/roles-rules-audit-2026-12-04/`。

> 19 条规则查库确认**全部 shared=true**（与本文第 1 步改后的口径一致），第 1 步不用返工；2026-12-03 的 `COMMON-CODE-QUALITY` 与 12-04 的 `COMMON-DESIGN-DELIVERABLE` 同为 shared=true。`projectId` 差异不影响：`flt-*` 实际归属 `flutter-pin-module`，shared=true 时跨项目照样可引用，不为了对齐文档去改。

> 下面每个角色的 prompt 都是**完整文本**，选"空白"起点后整段粘贴，本文已内联、无需拼接。rules 写的是**平台显示名称**（对照 2.0），页面上旧版同名规则一律选不带后缀的那条。

### 4.1 `flt-design`

| 字段 | 值 |
|---|---|
| id / name | `flt-design` / 方案设计（Flutter） |
| rules | 工程与验证约束、上下文先行、单一事实来源、UI 组件复用、UI 还原与设计稿权威、代码质量基线、方案设计交付契约、Flutter 分层与架构模式、Flutter 路由统一入口、Flutter widget 文件组织与拆分时机 |
| prompt | 见下面全文 |

**prompt 全文：**

```text
工作领域：Flutter/Dart 页面、组件、状态与交互。阅读已确认需求与可用代码，写出最小实现方案、接口影响、风险与验证计划到 design.md。未绑定仓库的新项目可在任务工作区设计和实现；修改已有系统或修复缺陷时必须取得相关源码，缺少时明确阻塞并请求补充。

完成本节点约定的工作并交付产物。

验证计划写 flutter analyze / dart format / flutter test 的命令与预期，实际执行属于 gate。

### 输入

- 任务需求：{{input}}
- 仓库上下文：{{repository}}
- 上游产物：{{upstream}}
```

- [x] 建好；12-04 交付契约提为规则：`flt-design` version=7，`pin-design` 6，`generic-frontend-delivery-design` 8，`issue-fix-production-design` 6

### 4.2 `flt-implement`

| 字段 | 值 |
|---|---|
| id / name | `flt-implement` / 开发实现（Flutter） |
| rules | 工程与验证约束、上下文先行、单一事实来源、注释规范、改动最小化、代码质量基线、UI 组件复用、UI 还原与设计稿权威、Git 提交规范、安全红线、验收标准可测试、实现交付契约、Flutter 分层与架构模式、Flutter 路由统一入口、Flutter 依赖注入、Flutter 事件总线边界、Flutter 网络与数据、Flutter widget 文件组织与拆分时机、Flutter 构建环境与验证 |
| prompt | 见下面全文 |

**prompt 全文：**

```text
工作领域：Flutter/Dart 页面、组件、状态与交互。依据 requirement.md 和 design.md 实现需求，保持范围最小；执行适用验证，记录实现、改动和验证到 implementation.md。

完成本节点约定的工作并交付产物。
implementation.md 必须列「AC 编号 → 测试用例/验证方式」映射表；实现 AC 里若有 UI 项，写清"哪个 widget 负责、用哪个构造参数注入"。

### 输入

- 任务需求：{{input}}
- 仓库上下文：{{repository}}
- 上游产物：{{upstream}}
```

- [ ] 建好

### 4.3 `flt-review`

| 字段 | 值 |
|---|---|
| id / name | `flt-review` / 独立评审（Flutter） |
| rules | 工程与验证约束、改动最小化、代码质量基线、注释规范、单一事实来源、UI 组件复用、UI 还原与设计稿权威、Flutter 分层与架构模式、Flutter 依赖注入、Flutter 事件总线边界、Flutter 路由统一入口、Flutter widget 文件组织与拆分时机 |
| prompt | 见下面全文 |

> 照旧版已建的 `flt-review` 缺的「UI 还原与设计稿权威」已于 2026-12-02 补上（当时 10 条），2026-12-03 又补绑「代码质量基线」（现为 11 条），prompt 已是新版；新建的按本表 11 条绑即可。见 4.0 已建现状快照。

**prompt 全文：**

```text
工作领域：Flutter/Dart 页面、组件、状态与交互。独立审查改动及测试证据；按严重程度列出有位置与影响的缺陷及修复建议到 review.md。发现阻断问题必须明确写出 REJECT。不得伪造通过结论。

完成本节点约定的工作并交付产物。
审查口径以绑定的 rules 为准，本节点不重复列清单；AC 反查由 ac-coverage 节点专职做。

### 输入

- 任务需求：{{input}}
- 仓库上下文：{{repository}}
- 上游产物：{{upstream}}
```

- [ ] 建好

### 4.4 `flt-test`

| 字段 | 值 |
|---|---|
| id / name | `flt-test` / 测试验证（Flutter） |
| rules | 工程与验证约束、验收标准可测试、Flutter 构建环境与验证 |
| prompt | 见下面全文 |

**prompt 全文：**

```text
工作领域：Flutter/Dart 页面、组件、状态与交互。根据验收标准执行项目真实测试、构建及必要端到端场景。必要时修复问题并复测。将命令、退出码、结果、未验证范围写到 test-report.md。

完成本节点约定的工作并交付产物。
test-report.md 必须列出 requirement.md 的全部 AC 编号，包括"未找到实现"的；未验证的写明原因。

### 输入

- 任务需求：{{input}}
- 仓库上下文：{{repository}}
- 上游产物：{{upstream}}
```

- [ ] 建好

### 4.5 `pin-*`：flutter-pin-module 项目专用角色（4 个）

prompt **直接复制上面 4.1–4.4 对应角色的 prompt 全文，一字不改**（就在本节上方，不用翻别处）；只有 `projectId` 和 `rules` 不同——项目专用规则在这里静态绑死，不用再靠跑的时候记得加。

| id / name | projectId | rules（平台显示名称，抄这个） |
|---|---|---|
| `pin-design` / 方案设计（flutter-pin-module） | `flutter-pin-module` | 4.1 的全部 + **flutter-pin-module 基类体系（项目专用）** |
| `pin-implement` / 开发实现（flutter-pin-module） | `flutter-pin-module` | 4.2 的全部 + **flutter-pin-module 基类体系（项目专用）** |
| `pin-review` / 独立评审（flutter-pin-module） | `flutter-pin-module` | 4.3 的全部 + **flutter-pin-module 基类体系（项目专用）** |
| `pin-test` / 测试验证（flutter-pin-module） | `flutter-pin-module` | 与 4.4 相同（仅 projectId 不同） |

**已建状态（2026-12-02 查库验证）**：四个 `pin-*` 角色已在平台库创建并回读验证，**不用重建**。

| id / name | rules 数 | PINMODULE-BASE | prompt | 公共字段 |
|---|---|---|---|---|
| `pin-design` / 方案设计（flutter-pin-module） | 10 | ✅ | 与 4.1 逐字一致 | 全是 `shared=true`、`opencode`、`free-more`、`projectId=flutter-pin-module` |
| `pin-implement` / 开发实现（flutter-pin-module） | 18 | ✅ | 与 4.2 逐字一致 | 同上 |
| `pin-review` / 独立评审（flutter-pin-module） | 12 | ✅ | 与 4.3 逐字一致 | 同上 |
| `pin-test` / 测试验证（flutter-pin-module） | 2 | 不绑（与 4.4 相同） | 与 4.4 逐字一致 | 同上 |

> rules 数为 2026-12-04 绑定 `COMMON-CODE-QUALITY`（12-03）与 `COMMON-DESIGN-DELIVERABLE`（12-04，仅 design）后的最新值；design 比 12-02 快照多 2 条，implement/review 多 1 条。

- [x] 8 个角色（4 `flt-*` + 4 `pin-*`）建好，prompt 复制到位，rules 按表绑完
- [ ] Flutter 工作流结构不变：试跑 `flutter-minimal` 时节点指 `flt-*`，正式跑 `flutter-pin-module` 时指 `pin-*`（只换 4 个节点的 agentId）。
- [ ] 以后接其他 Flutter 项目照此模式再复制一组；`PINMODULE-*` 只在项目真的适用时才绑。

> `flt-ui-verify`（第 5 个，可选）**现在不建**。等第 9 步阶段 0 通过后再按第 9 步的字段与 prompt 全文建。

---

## 第 5 步：建前端交付工作流 `common-delivery`

> **名字已腾空**：原占名的废稿 `sop-mx4hjwid-wg00`（引用副本角色、无运行记录）已于 12-02 删除并备份（见 2.0a 末条），新建的「前端交付 LOOP」不会与列表里任何条目混淆；内置模板「通用前端交付 LOOP」在模板库，不在工作流列表。
>
> **已建状态（2026-12-02）**：`common-delivery` /「前端交付 LOOP」已在平台库创建并回读验证——draft、generic-docker、projectId=welcome、shared=true，9 节点 8 边，`agentId` 与 5.2 表逐项一致，`accept.rejectTo=implement`。不用再建，第 7 步自检全绿后改 published。

### 5.1 工作流字段

| 字段               | 值                      |
| ---------------- | ---------------------- |
| id               | `common-delivery`（沿用旧 id，不随显示名改） |
| name             | 前端交付 LOOP              |
| status           | 先 draft，第 7 步自检全绿后改 published |
| sandboxProfileId | `generic-docker`       |
| projectId        | `welcome`（归属体验项目即可；与节点角色跨项目引用无关） |
| shared           | ✅ 勾选                   |
| generic          | **`false`**（复制内置模板后必须重置。前端按 `generic===true` 分组：true 会被归进「内置」区、带"平台维护/复制到本项目"卡片，且**从本项目/团队共享列表里整体过滤掉**，别人根本选不到；编辑入口也会走通用模板目录。2026-12-02 实际踩坑后已改回 false） |

### 5.2 节点（9 个）

| # | 节点 id       | type     | agentId                                     | maxAttempts | artifactOutputs                                                       |
| - | ----------- | -------- | ------------------------------------------- | ----------- | --------------------------------------------------------------------- |
| 1 | clarify     | agent    | `generic-frontend-delivery-clarify`（就地修后）   | 2           | `requirement.md`                                                      |
| 2 | design      | agent    | `generic-frontend-delivery-design`（就地修后）    | 2           | `design.md`                                                           |
| 3 | implement   | agent    | `generic-frontend-delivery-implement`（就地修后） | 2           | `implementation.md`                                                   |
| 4 | review      | agent    | `generic-frontend-delivery-review`（就地修后）    | 2           | `review.md`                                                           |
| 5 | test        | agent    | `generic-frontend-delivery-test`（就地修后）      | 2           | `test-report.md`                                                      |
| 6 | ac-coverage | agent    | `ac-coverage`（第 3 步建的）                      | 2           | `ac-coverage-report.md`                                               |
| 7 | accept      | approval | —                                           | —           | `rejectTo: implement`，`maxAttempts:1`                                 |
| 8 | mr          | agent    | `generic-frontend-delivery-mr`（就地修后）        | 2           | `mr-body.md`；**verification 复用内置**（mr-pushed + mr-opened，`loop:true`） |
| 9 | deliver     | agent    | `generic-frontend-delivery-deliver`（就地修后）   | 2           | `delivery.md`                                                         |

> **字段格式**：`artifactOutputs` 是对象数组 `[{"name":"clarify","path":"requirement.md","required":true,"mediaType":"text/markdown"}]`；推荐直接**复制内置 `generic-frontend-delivery` 工作流再改**，骨架/边/accept 的 `rejectTo`、mr 的 verification（mr-pushed + mr-opened，loop:true）都现成，别自己从零画。

### 5.3 边

```
clarify → design         when: success
design → implement       when: success
implement → review       when: success
review → test            when: success
test → ac-coverage       when: success
ac-coverage → accept     when: success
accept → mr              when: success
mr → deliver             when: success
```

全部 `when: "success"`，**不建 REJECT 打回边**（平台边枚举只有 `success`）：REJECT 结论写在报告里，人工在 accept 驳回 → `rejectTo: implement` 自动回实现。

### 5.4 prompt 追加

- [x] 第 2 步那 7 个 `generic-frontend-delivery-*`（已改名为「（通用）」后缀）角色按 2.3 表补齐 prompt 真缺口：clarify 编号 AC + 设计稿路径、implement 映射表格式、test 列全部 AC；review 不补（AC 反查由 `ac-coverage` 节点专职做）
- [ ] 确认你**没有**把"你是独立评审…"那类清单粘进 review prompt——平台内置 prompt 已有，粘了是重复注入

---

## 第 6 步：Flutter 工作流（共享通用 + pin 专用）

> **名字已腾空**：原占名的废稿 `sop-mx4437oq-lxdk`（12-01 实验稿、无运行记录）已于 12-02 删除并备份，新建的「Flutter 交付 LOOP」无同名冲突；（「Flutter 最小交付 LOOP」旧工作流已于 12-02 删除）。
>
> **现状（2026-12-04 定稿）**：两条 Flutter LOOP 并存，结构完全一致（11 节点 10 边、`macos-native`、同一份 `flutter-sdk-prep`/`gate` 脚本），只是归属和角色不同：
>
> | id | 名称 | projectId | shared | 节点 #3–#6 | 通知 bot | 用途 |
> |---|---|---|---|---|---|---|
> | `flutter-delivery` | Flutter 交付 LOOP | `flutter-minimal` | ✅ | `flt-*` | 未启用 | **团队共享**通用 Flutter 模板；在 FPM 视图是共享只读，别在这里跑实际项目 |
> | `flutter-pin-delivery` | Flutter 交付 LOOP（flutter-pin-module 专用） | `flutter-pin-module` | ❌ | `pin-*` | 已绑「研发进展通知」 | **flutter-pin-module 专用**，FPM 视图项目内可编辑、可保存 bot |
>
> 12-04 曾把 `flutter-delivery.projectId` 改成 `flutter-pin-module` 来解决只读/bot 为空；现在按用户要求**退回团队共享**（`flutter-minimal` + shared=true），实际项目改用新建的 `flutter-pin-delivery`。两条都已回读验证；改前快照在 `loopforge-backup/flutter-pin-loop-2026-12-04/`。

### 6.1 工作流字段

| 字段               | 值                                    |
| ---------------- | ------------------------------------ |
| name             | Flutter 交付 LOOP                      |
| status           | `published`（表列 version=2 / revision=1 / status=published） |
| sandboxProfileId | **`macos-native`**（填错必回退云端报错）        |
| projectId        | `flutter-minimal`（12-04 退回团队共享归属；工作流归属决定当前项目是否可编辑） |
| shared           | ✅ 勾选（进「团队共享」区）                       |
| generic          | `false`                               |
| 默认 Runner        | 你的 Mac Runner；需共享 `flutter-pin-module`（专用 LOOP 实际跑这个项目） |

### 6.1a `flutter-pin-delivery` 字段（12-04 新建，基于上表复制）

| 字段 | 值 |
|---|---|
| id / name | `flutter-pin-delivery` / Flutter 交付 LOOP（flutter-pin-module 专用） |
| status | `published`（表列 version=1 / revision=1 / status=published） |
| sandboxProfileId | `macos-native` |
| projectId | `flutter-pin-module` |
| shared | ❌ 不勾（项目专用，不进团队共享） |
| generic | `false` |
| tags | `["flutter","pin-module"]` |
| notifications | `[{botId:"bot-mv58M0Y9B903vRYl", scope:"run", events:["succeeded"], contentMode:"ai", template:"需求「{{issue.title}}」已完成\n\n{{ai.body}}\n\n{{url}}", aiInstruction:"用简洁自然的语气总结本次实际完成的事项、已有验证结果和后续需要关注的事情。不要包含凭据、原始日志或无关上下文。", waitingPolicy:"actionable"}]` |

### 6.2 节点（11 个；ui-sim-verify 以后再加）

| #  | 节点 id            | type     | agentId                  | 关键设置                                  |
| -- | ---------------- | -------- | ------------------------ | ------------------------------------- |
| 1  | flutter-sdk-prep | script   | —                        | 12-02 从旧工作流复制；12-04 增量修依赖解析（补 `PUB_HOSTED_URL` 镜像 + 从本机仓库拷 `pubspec.lock` + `pub get --offline`），备份 `flutter-delivery-before-pubfix-2026-12-04.json` |
| 2  | clarify          | agent    | **通用 `clarify`（复用）**     | 同通用                                   |
| 3  | design           | agent    | `flt-design`             | —                                     |
| 4  | implement        | agent    | `flt-implement`          | —                                     |
| 5  | review           | agent    | `flt-review`             | —                                     |
| 6  | test             | agent    | `flt-test`               | —                                     |
| 7  | gate             | script   | —                        | 已从旧工作流逐字节复制（2026-12-02）                |
| 8  | ac-coverage      | agent    | **通用 `ac-coverage`（复用）** | 同通用                                   |
| 9  | accept           | approval | —                        | `rejectTo: implement`，`maxAttempts:1` |
| 10 | mr               | agent    | **通用 `mr`（复用）**          | 同通用；verification 复用内置                 |
| 11 | deliver          | agent    | **通用 `deliver`（复用）**     | 同通用                                   |

> 上表 #3–#6 是**团队共享版** `flutter-delivery` 的 agentId（`flt-*`）。新建的 `flutter-pin-delivery` 结构逐节点一致，只把这 4 个换成 `pin-design` / `pin-implement` / `pin-review` / `pin-test`；#2 clarify、#8 ac-coverage、#10 mr、#11 deliver 继续复用通用角色（没有 `pin-clarify`，也不需要）。两条 LOOP 的 prep/gate 脚本内容相同，依赖修复只改共享版后再同步即可。

> 只有 #3–#6 指向 Flutter 角色：**试跑 `flutter-minimal` 时指 `flt-*`，正式跑 `flutter-pin-module` 时指 `pin-*`**（只换这 4 个 agentId，节点/边全不动）；#2/#8/#10/#11 复用通用角色。**不要新建 `flt-clarify`/`flt-ac-coverage`/`flt-mr`/`flt-deliver`**。

### 6.3 边

```
flutter-sdk-prep → clarify   when: success
clarify → design             when: success
design → implement           when: success
implement → review           when: success
review → test                when: success
test → gate                  when: success
gate → ac-coverage           when: success
ac-coverage → accept         when: success
accept → mr                  when: success
mr → deliver                 when: success
```


全部 `when: "success"`；gate 失败靠 `maxAttempts:2` 自动重试；REJECT 结论写报告，人工在 accept 驳回 → `rejectTo: implement`。

### 6.4 prompt 追加

- [x] `flt-implement`：prompt 已含映射表要求（4.2 全文），无需再改
- [x] `flt-review`：prompt 已声明"审查口径以 rules 为准、不重复列清单"（4.3 全文），无需再改
- [x] 通用 `mr` 角色：`pubspec.lock` 那句已于 2026-12-02 追加到"完成本节点约定的工作并交付产物。"后面并回读验证（角色 version=3），原 1–6 步与 MR 约束未动。

### 6.5 script 节点检查

- [x] `flutter-sdk-prep` 以 12-02 备份为底（含 `.agentflow-bin` 包装、`PUB_CACHE`、`AGENTFLOW_WORK_BRANCHES` 定位）；**12-04 起不再与旧稿逐字节一致**：新增 `PUB_HOSTED_URL=https://pub.flutter-io.cn` / `FLUTTER_STORAGE_BASE_URL=https://storage.flutter-io.cn`（prep 进程与两个 wrapper 都带），从本机仓库拷入被 gitignore 的 `pubspec.lock`（**仅 `*pin*` 仓库**，其他项目不拷），并在 prep 末尾跑 `flutter pub get --offline` 生成 `.dart_tool/package_config.json`。实测 prep 4.7s、`analyze` 34s 不再超时。备份 `flutter-delivery-before-pubfix-2026-12-04.json`
- [x] **12-04 16:10 门禁齿轮化（prep v2/gate v2，两条 LOOP 同步）**：`flutter-sdk-prep` 新增 6b——`pub get` 后、代码未改动前跑 `dart analyze --format=machine` 把全量问题清单存 `$ROOT/analyze-baseline.txt`，并记 `git rev-parse HEAD` 到 `gate-base-commit.txt`（format 变更基准）。`gate` 重写门禁段：① analyze 改**集合差只拦新增**（python3 比对基线 vs 当前，签名 = 文件+规则码+消息；新增即 fail 并列出清单，修旧债抵消不了新增）；② format **只查本任务相对基准提交变更/新增的 dart 文件**（`git diff` + untracked），历史 1097 个不合规文件不追溯；③ `flutter test --coverage` 保留；④ 产出 `gate-report.md`（含新增问题清单与 `analyze-current.txt`/`analyze-baseline.txt` 路径）+ stdout「GATE 摘要」段（bot 汇报指令已要求转述）。依据：全仓 3736 条问题中 82 个 error **全部**在 `local_plugins/flutter_boost-4.6.5`（vendored 第三方），`lib/` 业务代码 0 error；`dart fix --dry-run` 显示 2099 条/666 文件可自动修（大扫除用户暂缓）。备份 `loopforge-backup/gate-ratchet-2026-12-04/`。**还债后基线自动变好，无需维护；`dart analyze`（Dart 3.13）没有 `--machine`，要用 `--format=machine`**

---

## 第 7 步：发布前自检（逐条打勾）

- [x] 20 条规则全部存在（12 COMMON + 7 FLUTTER + 1 PINMODULE；2026-12-02 查库核对 17 条，12-03 新增 COMMON-CODE-QUALITY，12-04 新增 COMMON-DESIGN-DELIVERABLE（design 契约）与 COMMON-IMPLEMENT-DELIVERABLE（implement 契约）；另 3 条 `public-engineering*` 为内置资产）；`PINMODULE-BASE` 只被 `pin-design`/`pin-implement`/`pin-review` 引用，未泄漏
- [x] 7 个 `generic-frontend-delivery-*` 角色都 `shared=true`、`executorId=opencode`、`model=free-more`、rules 已按 2.3 绑好（查库核对）
- [x] 8 个 Flutter 角色 `shared=true`、`executorId=opencode`、`model=free-more`：`flt-*` 与 `pin-*` 的 `projectId` 实际都是 `flutter-pin-module`（4.0 已注明 shared=true 下只是归属、不用改），rules 按 4.5 绑完，`PINMODULE-BASE` 就位
- [x] Flutter 工作流 #3–#6 的 `agentId` 当前指 `flt-*`（试跑 flutter-minimal 用）；正式跑 flutter-pin-module 时改成 `pin-*`
- [x] 前端工作流 9 个节点 `agentId` 都指向实际存在的角色（查库核对）
- [x] Flutter 工作流 11 个节点 `agentId` 都指向实际存在的角色（4 个 `flt-*` + 4 个通用复用，查库核对）
- [x] 两个工作流的边没有悬空（8 + 10 条，source/target 全存在）
- [x] Flutter 工作流 `sandboxProfileId=macos-native`（回读验证）
- [x] 每个 agent 节点都有 `artifactOutputs`（两个工作流逐节点核对）
- [x] `ac-coverage` 节点的 `artifactOutputs` 含 `ac-coverage-report.md`（required=true）
- [x] 两个工作流的 `accept` 节点 `rejectTo: implement`、`maxAttempts:1` 都在
- [x] 通用 `mr` 角色 prompt 含 `pubspec.lock 若只改了 source url` 那句（2026-12-02 查库确认；节点 payload 里本就没有 verification 字段，平台内置模板亦然）

全部打勾 → 两个工作流改 `published`。**2026-12-02 上述 12 项已逐项查库核对全绿，两个工作流已置为 `published`**（payload 备份在 `/tmp/loopforge-backup/new-*.json`，status 修改前为 draft）。

---

## 缺陷修复类需求怎么跑（要不要单独建缺陷修复 LOOP）

> **结论：不单独建。** 缺陷（bug）类需求直接在创建页选对应交付 LOOP——前端/移动端 Web 缺陷选「前端交付 LOOP」，Flutter 缺陷选「Flutter 交付 LOOP」。理由：
>
> - 交付 LOOP 的节点链已完整覆盖缺陷修复：复现步骤写进 requirement 的 AC（"按以下步骤可复现…"就是一条可测试 AC），修复 → 独立评审 → 回归测试 → gate → MR 一环不少；`COMMON-GIT` 已约定 `fix(模块名-bug<bug号>):` 提交格式。
> - 平台内置的「通用缺陷修复 LOOP」模板（`issue-fix-production`）与交付 LOOP 的结构差异只有三处：prompt 带"先复现再修复"导向、`maxAttempts=2`（更宽松）、**没有 ac-coverage 和 gate**。前两条靠建需求写清复现步骤即可等价替代；第三条反而是缺陷模板的短板。
> - 若以后要建 Flutter 版缺陷 LOOP，还得换 `macos-native`、搬 `flutter-sdk-prep`/`gate` 脚本（快照见 6.5）、绑定 `flt-*`/`pin-*` 角色——等于再造一条 flutter-delivery，收益撑不起成本。

**缺陷需求 description 写法**（给 clarify 用的最小结构）：

```
## 缺陷描述
<一句话现象>

## 复现步骤
1. …
2. …

## 期望 / 实际
期望：<正确行为>
实际：<错误行为>

## 环境
<设备 / 版本 / 分支，可复现的最小条件>
```

**何时再考虑单独建**：两条交付 LOOP 跑过若干真实缺陷后，如果发现缺陷类需求经常卡在 clarify（AC 写不清）或 accept 打回率高，再复制内置「通用缺陷修复 LOOP」模板改——前端版插入 ac-coverage 节点、绑定已修的通用角色即可；Flutter 版按上面说的换 sandbox + 搬脚本 + 换角色。在那之前 `issue-fix-production-*` 7 个内置角色保持不动。

---

## 脚本/流水线类需求怎么跑（shell、python、CI pipeline、fastlane 要不要单独建 LOOP）

> **结论：暂不建，先用前端交付 LOOP 兜底，出现稳定频次再建。** 理由与已知噪音：
>
> - 前端交付 LOOP 跑脚本任务**能用**：generic-docker 沙箱本身就能跑 shell/python/构建工具，流程机制（AC、独立评审、回归、ac-coverage、MR）对脚本类完全成立。
> - **已知噪音（2026-12-02 查库确认）**：7 个通用角色的 prompt 首句都是「工作领域：前端页面、交互、可访问性与响应式」，且 design/implement/review 绑了 `COMMON-UI-COMPONENT` + `COMMON-DESIGN`。跑脚本任务时这些约束无关但不致命——模型一般能识别"这不是 UI 任务"，主要副作用是 design 可能往"组件拆分"方向带、review 的 UI 检查项空转。
> - **兜底用法**：脚本需求 description 里写清「这是脚本/CI/流水线任务，无 UI，交付物是 <脚本/配置文件路径>」，给 clarify 定方向。
> - **单独建的触发条件**：脚本类需求达到稳定频次（如月均 ≥2 条），或真的因领域错位跑坏一次（例如 review 因 UI 规则误打回、design 输出组件化方案），再建。建法预案：
>   1. 复制前端交付 LOOP 结构（含 ac-coverage），sandbox 仍 `generic-docker`
>   2. 新建 5 个 `script-*` 角色（clarify/design/implement/review/test），prompt 首句换成「工作领域：shell/python/CI 流水线/构建部署脚本」，rules 去掉 `COMMON-UI-COMPONENT`/`COMMON-DESIGN`；`mr`/`deliver` 复用通用角色（它们只有领域声明一句带前端，mr 侧重 git 操作可接受；介意就把这两句单独改掉）
>   3. `ac-coverage` 直接复用（真通用）
>
> **fastlane 特别提醒**：iOS 签名/打包类 lane 需要 macOS + Xcode 环境，`generic-docker` 跑不了——这类任务即使建了脚本 LOOP 也得走 `macos-native`。真有 iOS fastlane 稳定需求时，更可能值得建的是绑 `macos-native` + prep 脚本的 fastlane 专用 LOOP，而不是把它塞进通用脚本 LOOP。Android fastlane / 普通 CI yaml 在 docker 里没问题。

---

## 设计稿交付约定（创建需求时怎么把设计稿给到 agent）

> 这段是操作约定，不依赖任何外部文档。创建需求时照此办理，design / implement / 模拟器验收才能拿到权威数值。第 9 步 `flt-ui-verify` prompt 里提到的"1.4 主通道约定"指的就是本段的**通道 1**（该措辞沿用 02 的章节编号，03 里没有 1.4 小节）。

**平台事实**：需求是 `issues` 表一条记录，`description` 是纯文本 markdown；另有 `issue_images` 表支持创建/编辑需求时直接上传图片，但图片如何进入 run 工作区的链路**未验证**，按第 8 步的验证项实测。

三条通道，按优先级：

1. **主通道：设计稿进仓库（推荐）**。有摹客导出 JSON → 用 design-analyzer 转成 spec（规格 `.md` + 图层 `.json`），连同参考截图放 **`design/specs/<feature>/`** 并提交进仓库。注意 design-analyzer 脚本默认输出到运行目录下的 `design-analyzer/`，**必须搬到 `design/specs/<feature>/`**（或用脚本的输出目录参数直接写过去），否则 COMMON-DESIGN 和模拟器验收读不到。需求 `description` 里写明路径，例：
   ```
   设计稿 spec：design/specs/cart-v2/spec.md；参考图：design/specs/cart-v2/*.png
   ```
   design / implement / review 按 2.0 对照表绑定的「UI 还原与设计稿权威」（COMMON-DESIGN）从仓库读，不需要额外传参。
2. **备用通道：创建需求时直接传图**（issue_images）。适合只有截图参考、没有摹客 JSON 的情况。第 8 步实测图片是否落地：落地则可用，不落地则只能走通道 1。
3. **不推荐：摹客/Figma 在线链接当主通道**。agent 没有登录态打不开，description 里可以附链接供人工对照，但**不能只写链接**。

仓库里没有设计稿产物时，clarify 会按 2.3 的 prompt 在 requirement.md 里明确写"无设计稿"；有设计稿但不写仓库路径的单据，退回补路径再跑。

---

## 第 8 步：试跑验证

- [ ] 用一个小需求各跑一次两个工作流
- [ ] 前端：test 全绿（前端工作流**没有 gate 节点**，gate 只在 Flutter 工作流）、review 真打回过一次（或确认清单在跑）、ac-coverage-report.md 按 AC 逐条列出
- [ ] Flutter：prep 无报错、gate 全绿（analyze/format/test）、ac-coverage-report.md 覆盖全部 AC
- [ ] 故意漏实现一个 AC 再跑一次，确认 `ac-coverage` 报告判 missing 并给 REJECT 结论，你在 accept 驳回后流程自动回 implement
- [ ] 设计稿通道验证：建一个**带图**的需求（创建页直接传图）跑一次，查 clarify / design 节点的 run_logs 与 run 工作区里图片是否落地——落地则"直接传图"通道可用；不落地则设计稿一律走"进仓库"通道（见下方"设计稿交付约定"）
- [ ] 两次全绿后，流程固定下来

---

## 第 9 步：（可选，以后再做）模拟器 UI 验收

**阶段 0 没跑通不要动工作流**：

- [ ] 阶段 0：本机 `make run-ios` 独立跑通；本机 + Runner 各装 Maestro 跑通一个带 `takeScreenshot` 的 flow；确认模拟器可被 Runner 的脚本按 UDID 选中
- [ ] 建 `flt-ui-verify` 角色：公共字段同第 4 步（shared=✅、executorId=`claude`（2026-12-03 已就绪，读图）、model 按平台步骤模型目录选 UI 验证对应项、projectId=flutter-minimal）；rules 绑：验收标准可测试、UI 还原与设计稿权威、Flutter widget 文件组织与拆分时机；prompt 用下面全文
- [ ] 工作流插入 `ui-sim-verify` 节点：`gate → ac-coverage` 改为 `gate → ac-coverage → ui-sim-verify → accept`（不加打回边，REJECT 结论走 accept 驳回）
- [ ] `FLUTTER-WIDGET` 规则（第 1.16 条）的"行为和约束"末尾补一句：Maestro 选择器用 `Text` 文案或 `Semantics(identifier: ...)`，**不要用 Flutter Key**（Maestro 看不到 Key，会静默失败）

`flt-ui-verify` prompt 全文（空白起点整段粘贴）：

```text
你是 UI 模拟器验收 agent，不是单元测试 agent。目标是在模拟器上验证本需求的 UI 还原与交互路径。

### 输入
- 任务需求：{{input}}
- 仓库上下文：{{repository}}
- 上游产物：{{upstream}}

核对依据（从共享工作区读取）：
- requirement.md 里编号的验收标准（AC），尤其 UI 相关项
- implementation.md 里的 UI 改动点、对应 widget 与构造参数
- `design/specs/<feature>/` 下对应 spec `.md` 和图层 `.json`（数值权威，路径按 1.4 主通道约定；design-analyzer 脚本默认输出到 `design-analyzer/`，转换后须搬到 `design/specs/<feature>/` 或在脚本里指定输出目录）
- ui_flows/ 下的 Maestro flow

执行步骤：
1. 确认设备在线：maestro list-devices；固定一个 UDID；flow 里 launchApp 用 clearState: true 消除状态漂移。
2. 对每个 UI AC 执行对应 flow：
   maestro --device=<UDID> test ui_flows/<ac>.yaml \
     --test-output-dir=artifacts/ui-screenshots/<run-id> \
     --format=JUNIT --output=artifacts/maestro-report.xml
3. 如果你的执行器支持读图：逐张读截图，按 design spec 核对色值/间距/字号/对齐/显隐；再核对交互结果（展开/收起、勾选态、按钮可用性、跳转后文案）。
4. 如果不支持读图：只做步骤 2 的断言执行和截图落盘，视觉项在报告里一律标 "unverified，待人工"，严禁写"已确认 UI 还原"。
5. 产出 ui-verify-report.md，逐 AC 列表：
   | AC | 截图路径 | flow 结果 | 判定(passed/deviation/failed/unverified) | 偏差说明 |
   偏差写"设计值 vs 实测值"；未验证写原因。色值/尺寸明显不符、元素缺失、交互不符 → failed；轻微可接受差异 → deviation 交人工判定。
6. 任一 failed，或影响需求的 deviation：报告开头写 REJECT，列具体 AC、截图、修复建议；全部 passed 才写 PASSED。

禁止：不要跑 flutter test 冒充本节点；没有截图就不要写通过；不要改业务代码，只允许写 artifacts/ 和 ui_flows/。
```

---

## 出问题时查哪

| 现象                                  | 查                                                              |
| ----------------------------------- | -------------------------------------------------------------- |
| 前端"角色不可用" / 节点选不到人                   | 该角色 `shared=true`、`executorId` 有效（是 `opencode`/`claude` 而非 `codebuddy`）；**与 projectId 是否等于当前项目无关** |
| 节点跑云端 Docker                        | Flutter 工作流 `sandboxProfileId` 是否 `macos-native`、Runner 是否共享项目 |
| 报 `bwrap sandbox unavailable`（第一步 script 节点秒挂） | **根因是 run 没分发到 mac runner、fallback 到 cloud 模式**：新项目要先在 Runner 共享项目里勾上它（UI 路径：设置 → Runners 执行器页 → 对应 runner 卡片上的「共享」按钮 → 弹窗勾选项目）。查证方法：runs 表 `execution_context` 里 `executionMode` 是 `runner` 还是 `cloud`；12-04 首跑失败即此因（runner 只共享了 flutter-minimal，flutter-pin-module 不在列表内），已修复为两项目共享 |
| checkout 报 `HTTP Basic: Access denied` / `Authentication failed`（clone 公司仓库失败） | **runner 的 checkout 用平台凭据体系（内置 git credential helper），不读本机钥匙串/SSH**。仓库配置里没配凭据=匿名 clone 必被拒。修复：① 在 GitLab 建个人访问令牌（2FA 账号必须用 PAT，scopes 勾 `read_repository` + `write_repository`——LOOP 要 push 和建 MR）；② LoopForge **个人设置 → 凭据 → 添加 Git Token**（向导，填 host `https://ds-git.gree.com:8888` + 用户名 + token，向导会自动验证连通）；③ 重跑。12-04 二跑报错即此因 |
| gate 报 `flutter: command not found` | script 是否与库里一致（快照在 `loopforge-backup/gate-ratchet-2026-12-04/`）、`.agentflow-bin` 包装是否在、`PUB_CACHE` 是否指向 workspace 内克隆而非宿主只读目录 |
| gate 因历史 analyze/format 债务失败 | 12-04 齿轮化后理论上不会：analyze 只拦**基线外新增**（基线由 prep 在代码改动前抓到 `analyze-baseline.txt`），format 只查**本任务相对基准提交变更的 dart 文件**。若仍失败：① `analyze-baseline.txt` 缺失（prep 未跑/旧 run 重放）→ 当前全量计为新增，重跑 prep；② 报告里新增条目确实是本次改动引入的 → 让 implement 修掉，不是 gate 误报。**不要回退到全仓 `--fatal-infos`**——那会撞上存量 3323 条债（82 error 全在 local_plugins 第三方包，lib 业务代码 0 error） |
| gate 新增了 `dart analyze` 环节后 prep 变慢 | 正常：基线快照约 +30–60s（一次性抓全仓清单）；换来的是"只拦新增"的精确门禁，不要为省这点时间删 6b |
| gate 报 telemetry/lockfile 写失败         | prep 是否导出 `FLUTTER_SUPPRESS_ANALYTICS=true` 且把 HOME 重定向到 workspace 内 `.agentflow-home` |
| 新 clone 的 workspace 没有 `.ios` / `.android` | 正常，它们被 gitignore；跑 `make get`（=`flutter pub get`）自动生成，不用 `flutter create`、不用手工建壳 |
| pubspec.lock 多出几十行噪音 diff           | 只是 source url 变化（pub.flutter-io.cn → pub.dev），按 6.4 的 mr 追加句排除，不提交 |
| 官方 skill 写出 ChangeNotifier/go_router   | 与项目栈冲突，以 FLUTTER-ARCH"跟随项目既有架构"为准，别采纳官方建议          |
| ac-coverage 全 PASSED 但你发现漏了         | 检查 requirement.md 的 AC 是否够具体（编号、可测试、有明确关键词供 diff 反查），以及 implementation.md 的映射表是否真的写了 |
| 模拟器节点找不到元素 / 不识图                  | Maestro 选择器用 `Text` 或 `Semantics(identifier: ...)` 不用 Key；执行器读图能力按第 9 步实测，不支持就降级截图落盘+人工验收 |
| LOOP 在 UI 里只读、通知等设置选了但保存不了 | **当前项目与工作流归属不一致**：前端 `flowReadOnly()` = `catalogForeign(wf.projectId) \|\| (generic && 非管理员)`，即 `wf.projectId !== state.projectFilter` 就直接只读；`version/revision/status` 表列补齐只能解决状态展示，不解决只读。12-04 终态：团队共享版 `flutter-delivery` 归属 `flutter-minimal`，在 FPM 视图**就是共享只读**（预期）；要编辑请用归属 `flutter-pin-module` 的 `flutter-pin-delivery`。角色/规则的 `projectId` 只是归属，**工作流的 `projectId` 决定当前项目能否编辑**。 |
| 通知 bot 在 LOOP 里选不到 / 设置不了 | bot 是**按项目绑定**（`notification_bots.project_id` 列 + payload.projectId 双写），UI 用 `wf.projectId` 调 `/api/notification-bots?projectId=...` 加载；一个 LOOP 最多绑 3 个 bot，bot 本身不跨项目共享。12-04 终态：共享版 `flutter-delivery`（flutter-minimal）在 FPM 视图没有 bot 可选是预期；专用版 `flutter-pin-delivery` 归属 flutter-pin-module，已绑 `bot-mv58M0Y9B903vRYl`（研发进展通知），可正常编辑保存。另一个项目要用就新建一条 bot 记录填同一个 botId+secret |
| design 节点跑很久还没出 `design.md` | 先看 `run_events` 区分暂停/失败/在跑，再看 `run_logs` 的 `activity`：`flutter pub get/analyze` = **角色越界**（已由 SDK prep + 交付契约修）；反复 `git show <同一提交>` / 反复读 `requirement.md` = **缺停止条件**。12-04 第二次试跑 32 分钟 / 161 次调用、`git show 3df3893f9` 查了 4 遍就是这个。修法：`COMMON-DESIGN-DELIVERABLE` 已改为「核对一次 + 三选一判定（已覆盖/需新增/信息不足）+ 拿到判定即写方案 + 同一提交只看一次」，`COMMON-CONTEXT` 改为「先看已有提交能否解释当前问题，能解释即止」（见 1.4b / 1.2）。**注意 `[claude-code:unrecognized_model]` 只是自建网关对用途名的提示，不是根因**——会话里模型正常输出，不要去改模型名。两个症状的共用规则都已落库并回读 |
| 日志出现 `[claude-code:unrecognized_model] {"model":"solution-design"}` | `solution-design` 是平台里的**步骤用途名**，Claude CLI 不认这个模型 ID；会告警并回退默认模型，行为不可控。要么在 runner 启动器里做别名映射，要么把角色 model 改成 Claude 真实可用 ID/别名；不要只看平台 UI 里的用途名 |
| `flutter pub get` 超时 / workspace 没有 `pubspec.lock` | 根因是**锁文件缺失 + 镜像环境缺失**叠加：`pubspec.lock` 被 `.gitignore` 排除，clone 出的 workspace 没有锁文件；沙箱里 `PUB_HOSTED_URL` 未继承 `~/.zshrc` 的 `https://pub.flutter-io.cn`，pub 默认走 pub.dev，而 `.agentflow-pub-cache` 是按 `pub.flutter-io.cn` 目录存的 → 在线解依赖超时、`--offline` 也报 `pdfx doesn't exist in cache`。实测：只拷锁文件、不设镜像，offline 2.6s 失败；拷锁 + `PUB_HOSTED_URL=https://pub.flutter-io.cn` 后 offline 5.7s 成功。12-04 已把镜像写进 prep 和两个 wrapper，prep 末尾直接 `pub get --offline`。另：`analyze --no-pub` 那两条不是超时，10s 就跑完但报 140917 个错误（没有 `.dart_tool/package_config.json`） |

---

## 2026-12-07 变更：design 角色瘦身（4.1）+ 范围收窄（4.3），已落库

第 4.1 / 4.3 / 5.2 节记录的 design 角色 rules 数与 prompt 是 12-04 旧值，**已被以下实值取代**（已回读逐字段校验，diff_keys=NONE）：

| 角色 | version | rules 数 | prompt 字符 | 解绑的规则 |
|---|---:|---:|---:|---|
| `pin-design` | 8 | 6 | 435 | FLUTTER-ROUTE, COMMON-UI-COMPONENT, COMMON-DESIGN, FLUTTER-WIDGET, COMMON-CODE-QUALITY |
| `flt-design` | 9 | 5 | 435 | 同上 |
| `generic-frontend-delivery-design` | 10 | 4 | 365 | COMMON-UI-COMPONENT, COMMON-DESIGN, COMMON-CODE-QUALITY |
| `issue-fix-production-design` | 7 | 2 | 224 | COMMON-CODE-QUALITY |

**纠偏**：第 4.1 节旧记录"flt-design 9 条 rules / version=7"已被 12-04 21:30 之后的补绑和本次解绑覆盖；`flt-design` / `pin-design` 现在都带 `public-engineering`，不要再按旧表判断缺失。

**4.3 prompt 新增条款**（三个交付 LOOP 的 design 角色，插在"完成本节点约定的工作并交付产物。"之后）：

> 上游 clarify 产物若已定型（含根因、修复提交、目标与非目标），以该结论为既定前提：design.md 聚焦三项——验证修复在目标环境生效的方案、回归防护的最小改动、同类入口排查结论。不要重复根因定位与代码通读；上游未定型或证据不足时只补齐缺失部分并注明依据，不从头重建分析。

**排障表补充**："design 节点跑很久还没出 design.md" 的成因再加一条——**上游已定型但 design 从头通读代码**。判据：`run_logs` 里 design 节点读完 `.agentflow/inputs/clarify/clarify.md`（如 seq 176）之后紧接着连续多条 `Bash git show` / `grep` / `sed` 读源码（如 seq 178–198），而 requirement.md 里已经写明根因与修复提交。这是"任务定义过重"，不是模型或规则注入量问题。修法已落库（4.3 的 prompt 条款）。

**注意：改完必须取消重发 run**，同 run 暂停→恢复不生效，attempt 2 新会话才吃到新规则。

**4.2 状态**：平台确认无 `maxTurns` / `maxToolCalls` / token 预算字段，硬闸只能通过规则内数字预算或后置 script 闸门返工实现，尚未落库（详见 `max-turns-research-2026-12-07.md` 与待补的 `numeric-budget-research-2026-12-07.md`）。

完整 SQL、回滚、逐字段校验记录见 `~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/design-slim-2026-12-07/`。

### 2026-12-07 11:50 追加：数字预算 + Runner 硬闸（4.2 降级方案已落地）

1. **规则内数字预算已落库**：`COMMON-DESIGN-DELIVERABLE` 第 2 阶段末尾追加"调研预算至多 20 次工具调用（一批并行调用计 1）：到预算即停止调研立即成稿，未读到答案的问题以假设代替并列入待确认项，最后一步用于落盘 design.md，不允许预算耗尽仍无产物。"（content 550→642 字符，updatedAt 2026-12-07T03:42Z，回读 diff_keys=NONE）。回滚脚本 `rollback-budget-rule.sql`。
2. **Runner 硬闸（安全网）**：`CLAUDE_CODE_MAX_TURNS=100` 写入两处——`~/Library/LaunchAgents/com.agentflow.runner.plist` 的 EnvironmentVariables + `~/.agentflow-runner/env`。依据：合法 design <30 turns、implement 估计 40–80、病态 run 81/118/215 次调用全部烧在 design；100 高于合法用量且能拦住全部病态 run。命中行为：节点失败 → attempt 2 新会话（此时规则预算已生效）。
3. **运维注意**：本次修改 plist 后从 WorkBuddy 会话内 `launchctl bootstrap` 一律报 `5: Input/output error`（任何 plist、任何 Label 都失败，是 WorkBuddy 代理环境限制，非配置问题）；临时用直接运行二进制（带 env 变量）恢复在线。**恢复 launchd 托管需在系统 Terminal（WorkBuddy 之外）执行：`launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.agentflow.runner.plist`**；先停掉直跑进程避免双 Runner。若 Terminal 里也失败，查 系统设置 → 通用 → 登录项与扩展 是否禁用了 agentflow，或重启后观察是否自动加载。

### 2026-12-07 13:40 追加：launchd 托管已恢复

用户在系统 Terminal 执行 `launchctl bootstrap gui/501 ~/Library/LaunchAgents/com.agentflow.runner.plist` 成功（上午 WorkBuddy 会话内报 `5: Input/output error` 确系代理环境限制）。已停掉直跑进程（运行 1h53m），切换期间同名 Runner 抢占 websocket 出现短暂 1006 断连，直跑进程终止后即稳定。当前唯一 Runner 为 launchd 托管（PID 确认、`CLAUDE_CODE_MAX_TURNS=100` 已注入、平台 status=online、runner.log 恢复更新）。运维提醒：双 Runner 同名会互相顶掉 control websocket，排查 runner 断连日志时先查是否有重复进程。

### 2026-12-07 13:57 更正：Runner 硬闸已撤除

上午追加的 `CLAUDE_CODE_MAX_TURNS=100`（plist EnvironmentVariables + env 文件两处）经用户决定**全部撤除**，两处文件已删。撤除原因：注入必须改 plist 并重启服务，而 bootstrap 在 WorkBuddy 会话内无法执行，运维成本大于收益。**轮次控制现仅剩规则内软预算**（`COMMON-DESIGN-DELIVERABLE` 的 20 次工具调用条款，2026-12-07 落库）。硬闸注入原理、历史数值依据与恢复方法见 `04-runner-ops.md` 第 4、5.5 节。注意：撤除在下次重启 Runner 后才彻底生效，当前运行中的进程仍带着该变量，无副作用。
