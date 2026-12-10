# LoopForge 两个专属流程模板设计：前端 / Flutter

> 配套文档：`01-rules-distilled.md`（规则提炼）。本文只讲**流程模板怎么设**，规则文本从那份文档取。
> 设计依据：平台内置 4 个模板与已跑通 `flutter-minimal` 工作流的**真实 payload 导出**（结构实录见 0.1）+ 你 11 月两个需求的真实提交习惯。
> 生成时间：2026-12-01

---

## 0. 先看两张流程图

### 前端交付 LOOP（`common-delivery`，id 沿用旧值不随显示名改）

```
clarify → design → implement → review → test → ac-coverage → accept(rejectTo: implement) → mr → deliver
```

9 节点，跑在 **generic-docker**（云端容器），适合**前端 / H5 / 移动端 Web 页面**类工程——7 个角色的 prompt 领域声明都是「前端页面、交互、可访问性与响应式」，rules 也含 `COMMON-UI-COMPONENT` / `COMMON-DESIGN`。后端 / 脚本 / 数据类工程不能原样套用，须先替换各角色领域声明（见 03 手册 2.4）。`ac-coverage` 是防"需求写了但实现漏了"的专门节点，设计见**第 5.4 节**。

### Flutter 交付 LOOP（`flutter-delivery`）

```
flutter-sdk-prep → clarify → design → implement → review → test → gate → ac-coverage → (ui-sim-verify 可选) → accept(rejectTo: implement) → mr → deliver
```

11–12 节点（`ui-sim-verify` 可选增强，前提见第 7 节），跑在 **macos-native**（本机 Runner），必须带 `flutter-sdk-prep` 和 `gate` 两个 script 节点——这是你首跑踩坑换来的。

**打回机制（0.1 实录确认，不要再设计"REJECT 边"）**：平台的边枚举只有 `when: "success"`，**不存在自动打回边**。打回的唯一自动路径是 approval 节点的 `rejectTo: implement`：

- review / test / ac-coverage / ui-sim-verify 发现问题 → 各自在报告里写明 REJECT 结论与依据（报告结论驱动，不是边驱动）；
- 人工在 accept 驳回 → 平台按 `rejectTo: implement` 自动回实现节点重跑；
- gate script 失败靠节点 `maxAttempts: 2` 自动重试，仍失败流程停在 gate，人工处理后重跑。

### 0.1 内置模板结构实录（2026-12-01 从平台导出确认，规划以此为准）

平台内置 4 个模板（`generic_templates` 表）：`generic-backend-delivery`、`generic-frontend-delivery`、`generic-product-delivery`、`issue-fix-production`。三个代码类模板共用同一骨架：

```
clarify → design → implement → review → test → accept → mr → deliver
```

> **缺陷修复是否单独建 LOOP**：不单独建（2026-12-02 决策）。`issue-fix-production` 与交付 LOOP 的结构差异只有 prompt 复现导向、`maxAttempts=2`、无 ac-coverage/gate 三处，交付 LOOP 全覆盖缺陷修复流程；缺陷需求直接选对应交付 LOOP，复现步骤写进 AC。操作口径见 03 手册「缺陷修复类需求怎么跑」一节。
>
> **脚本/流水线类（shell/python/pipeline/fastlane）是否单独建 LOOP**：暂不建（2026-12-03 决策）。前端交付 LOOP 的 generic-docker 沙箱能跑，噪音是 7 角色 prompt 领域声明带前端 + 2 条 UI 规则；description 写清"脚本任务无 UI"兜底。触发条件与建法预案（script-* 角色、去 UI 规则、fastlane 需 macos-native）见 03 手册「脚本/流水线类需求怎么跑」一节。

（`generic-product-delivery` 是纯文档模板，没有 implement/review/test/mr。）

逐项确认的 schema 事实——**自定义模板照此对齐，不要发明字段**：

| 项 | 确认值 | 对我们模板的含义 |
|---|---|---|
| 边 | 只有 `when: "success"` 一种，结构 `{id, when, source, target}` | 不存在 REJECT 打回边；打回走 accept 的 `rejectTo` |
| approval 节点 | `{id, name, type:"approval", position, rejectTo:"implement", maxAttempts:1}` | 复制模板自带，保持不动 |
| agent 节点 | `{id, name, type:"agent", agentId, position, maxAttempts:2, artifactOutputs:[{name, path, required:true, mediaType:"text/markdown"}]}` | artifactOutputs 是**对象数组**，不是字符串 |
| script 节点 | agent 节点字段 + `scriptLanguage:"shell"`、`executionScope:"run"`；gate 用 `maxAttempts:2` | prep/gate 从跑通的 `flutter-minimal` 原样复制 |
| mr 角色 | `loop:true` + verification：`mr-pushed`（命令校验工作分支已提交并推送）+ `mr-opened`（校验 MR 已创建），`onFailure:"loop"` 自动重试 | **"提交并推送 + 创建 MR + 失败自动重试"内置已有，直接复用，不要自己写** |
| 角色（agent） | `{id, name, version:1, rules:[], skills:[], mcpServers:[], prompt, executorId, shared, projectId}` | 与 1.1 的字段一致 |
| prompt 变量 | 服务端支持 5 个运行时占位符：`{{input}}`（任务需求）、`{{repository}}`（仓库上下文）、`{{artifacts}}`、`{{feedback}}`（打回意见）、`{{upstream}}`（上游产物清单，展开成 `# Upstream artifacts` 段）。**替换只发生在 prompt 里显式写出这些占位符时**；不写就不会注入 | 内置角色 prompt 末尾都写了 `### 输入` + `{{input}}` / `{{repository}}`；自定义角色若要拿任务需求/仓库上下文，必须自己写这两行。**上游产物还有第二条通道：`artifactOutputs` 把文件写进共享工作区，后续节点直接按路径读**（内置 design/implement 就是靠这条读 requirement.md，prompt 里并没写文件名） |
| 规则（rule） | `{id, name, shared, content, priority}`，priority 数字、内置默认 100 | 对应手册第 1 步的 6 字段；content 只放行为约束正文 |
| 内置规则粒度 | 每个模板只绑 1 条 184 字符的精炼规则 `public-engineering` | 我们拆 20 条细规则（12 COMMON + 7 FLUTTER + 1 PINMODULE）是加强；但每条 content 保持命令式短句，别写成说教长文 |
| workflow 顶层 | `sandboxProfileId`、`projectId`、`shared`、`generic`、`status` | Flutter 模板必须 `macos-native`；**`generic` 必须是 `false`**——前端 `catalogGeneric = !!generic`，true 会被归进「内置」区并从本项目/团队共享列表过滤掉（自建工作流复制内置模板后必须重置这个字段，2026-12-02 踩坑实证）。**与角色不同：工作流的 `projectId` 决定当前项目视图是否可编辑**——`wf.projectId !== state.projectFilter` 时前端 `flowReadOnly()` 直接只读，且通知 bot 列表按 `wf.projectId` 加载；`shared=true` 只保证跨项目可见/可运行，不解锁编辑。12-04 终态：`flutter-delivery` 归属 `flutter-minimal` + shared=true（团队共享、跨项目只读），`flutter-pin-delivery` 归属 `flutter-pin-module` + shared=false（项目专用、可编辑、绑 bot） |

**术语约定**：下文 1.1.1 / 1.2 / 第 4 节 / 第 6 节出现的「通用模板 / 通用版 / 通用角色」均指本节的**前端交付 LOOP（`common-delivery`）**——沿用平台内置模板 `generic-frontend-delivery` 的历史叫法，不是指后端 / 脚本工程通用。

**规划含义（三个落地路径都从这里出发）**：

1. **通用模板：直接复制 `generic-frontend-delivery` 改，不从零画。** 骨架、边、`accept.rejectTo`、mr 的 verification 全部现成；要做的事只有：插 `ac-coverage` 节点、按 2.3 换绑定角色、按 2.4 补 prompt、绑我们的 rules。
2. **Flutter 模板：复制通用版**，再插 `flutter-sdk-prep`、`gate` 两个 script 节点（从跑通的 `flutter-minimal` 原样复制），design/implement/review/test 四个节点把 `agentId` 换成 `flt-*`。
3. **打回机制全部收敛到 `accept.rejectTo`**：各验收类角色只负责在报告里给 REJECT 结论，人工驳回触发自动回实现。

---

## 1. 公共设置（两个模板都要做）

### 1.1 执行器与角色（通用先评估 / 语言相关才建 Flutter 专用）

**你已拍板**：
- 通用角色**不无条件复用**——先逐角色评估，能用才复用。
- Flutter 专用角色**只建语言相关的**，流程性角色（需求定型、MR、交付汇总、需求覆盖核对）复用通用角色。**不要给Flutter 工作流里的每个角色都套一个 `flt-` 前缀**，那没有意义。

**划分判据**：这个角色的产出物是否**直接包含 Flutter/Dart 技术决策或代码**。
- 含 → 建 Flutter 专用（`design.md` 定架构/路由/组件、`implement` 写 Dart、`review` 审 Dart、`test` 跑 Flutter 命令、模拟器验收）
- 不含 → 复用通用（`requirement.md`、`mr-body.md`、`delivery.md`、`ac-coverage-report.md` 都只是需求/流程/核对，不含技术决策）

#### 1.1.1 通用模板：先评估，再决定复用还是新建

对自带 7 个角色（`clarify`/`design`/`implement`/`review`/`test`/`mr`/`deliver`）逐个过下表，再逐角色下结论：

| 评估项 | 检查什么 | 判定 |
|---|---|---|
| 可用性 | `shared=true`？`executorId` 有效？ | 不满足/前端灰掉 → **先修字段**（`shared`/`executorId`），这不算新建。`projectId` 只是归属、不影响能否被别的项目引用（见 1.1.4、03 手册 2.0a），不要拿它当可用性判据 |
| prompt 干净度 | prompt 里有没有 Flutter/Dart 专属内容（路由/DI/事件总线/组件拆分/沙箱命令） | 有 → 不能复用，必须**新建前端角色**（污染来自之前给 Flutter 临时改的 prompt）。注意判据是**语言专属知识**，不是行为约束——行为约束该在 rules 里 |
| 规则覆盖 | 2.4 的真缺口（implement 的 AC→用例映射、test 的列全部 AC、clarify 的编号 AC + 设计稿路径） | 缺 → 就地补 prompt/rules 后复用，仍不新建 |
| 影响面 | 该角色是否被其他工作流引用 | 被引用且改动会波及旧流程 → **新建**，别就地改 |

**结论只有三种**：①直接复用（不动 id）；②就地修字段/prompt 后复用（仍不动 id）；③新建前端角色（新 id，同步改前端工作流 `agentId`）。**不要为了"统一"把 7 个全重建**——评估到哪个才动哪个。

#### 1.1.2 Flutter 模板：只新建 4 个必建 + 1 个可选的语言相关专用角色

| 角色 | id（建议） | 为什么专用 | 做法 |
|---|---|---|---|
| design | `flt-design` | 产出 `design.md` 直接定 Flutter 架构/路由/组件拆分 | 复制自带 design prompt + `FLUTTER-ARCH`/`FLUTTER-ROUTE`/`FLUTTER-WIDGET` |
| implement | `flt-implement` | 写 Dart 代码 | 用 03 第 4.2 的 prompt 全文 + 全部 `FLUTTER-*` |
| review | `flt-review` | 审 Dart 代码（路由/DI/事件总线/widget） | 用 03 第 4.3 的 prompt 全文 + Flutter 规则 |
| test | `flt-test` | 跑 `flutter test`/`analyze`/`format` | 复制自带 test prompt + `FLUTTER-BUILD` |
| ui-verify（可选） | `flt-ui-verify` | 读 Flutter 模拟器截图判 UI 还原 | 第 7 节节点启用时才建；prompt 见 7.6，优先 `claude`（读图） |

**以下 4 个角色 Flutter 工作流直接复用通用角色，不建 `flt-` 版本**：

| 角色 | 复用原因 | 需要的 Flutter 信息怎么给 |
|---|---|---|
| clarify（需求定型） | 只把需求写成 `requirement.md` 的 AC，不涉及技术 | Flutter 特性由需求本身描述；AC 里写清"哪个页面/交互"即可 |
| ac-coverage（需求覆盖核对） | 只比对 AC 与 diff，不写 Flutter 代码 | 5.4 prompt 里的 Flutter 额外项作为核对项，不绑 `flt-*` 规则 |
| mr（发起 MR） | git 操作 + MR 正文，与语言无关 | 排除 pubspec.lock 噪音写进 prompt 即可 |
| deliver（交付汇总） | 汇总文档，与语言无关 | — |

**为什么只有语言相关才专用**：`flt-design`/`flt-implement`/`flt-review`/`flt-test` 绑的是 `FLUTTER-*` 规则（路由/DI/事件总线/分层/组件/构建），写进共享角色会污染通用模板。而 `clarify`/`mr`/`deliver`/`ac-coverage` 的建设成本为零收益——它们根本不产 Dart 代码，换个前缀只是增加 `agentId` 漏改的风险。

**新建 Flutter 角色必须设的三处**（少一个就"角色不可用"或 executor 回退，首跑全踩过）：
1. `shared`: 勾选（true），否则前端选不到人
2. `executorId`: 按 1.1.3 选，别留 `codebuddy` 默认值
3. `rules`: 按 1.2 的 Flutter 列绑；`skills` 按 1.3 可选

`projectId` 填归属项目即可（`flt-*` 填 `flutter-minimal`、`pin-*` 填 `flutter-pin-module`），**它不决定角色能不能被别的项目引用**，跨项目复用靠 `shared=true`（详见 1.1.4、03 手册 2.0a）。早先把"projectId 与运行项目不一致 = 角色不可用"当硬约束是**已推翻的误判**，按那个做会复制一堆无用副本。

#### 1.1.3 CLI（执行器）选型——按角色定，不是全局一刀切

| 角色 | 选用 CLI | 理由 | 何时切换 |
|---|---|---|---|
| 通用角色（含 Flutter 工作流复用的 `clarify`/`ac-coverage`/`mr`/`deliver`） | **沿用现有 `executorId`，能用就不动** | 用户要求先评估，已跑通就不改 | 不可用才修 `executorId`；不新建 |
| Flutter 专用 `flt-design`/`flt-implement`/`flt-review`/`flt-test` | **`opencode`** | 首跑跑通的执行器；skill 文本注入够用 | 修好 Claude 401 后改 `claude`，可吃原生 Skill（见 5.2） |
| `flt-ui-verify` | **优先 `claude`**；未修好 401 则 `opencode` 先实测读图 | 这节点要读截图判定 UI 还原 | 实测不支持读图 → 降级"跑 flow + 截图落盘 + 人工验收"，报告禁止写"agent 已确认 UI 还原" |

> `codebuddy` 默认值的角色此前因缺 Key 回退；`codex` 是失效软链；`pi`/`agy`/`cursor`/`kimi` 未装。别选这些。
> 换 CLI 只改角色的 `executorId`，prompt/rule 都不用动——这也是把 CLI 按角色分开写的好处。

#### 1.1.4 项目专用角色组（跟项目走，与 `PINMODULE-*` 规则配套）

规则有项目专用档（`PINMODULE-*`），角色同理按项目分：**每个跑 Flutter 工作流的项目一套角色**，项目专用规则在项目角色里**静态绑死**，不靠"跑的时候记得另加"。

| 角色 | projectId | rules（相对 `flt-*` 的差异） | prompt |
|---|---|---|---|
| `flt-design` / `flt-implement` / `flt-review` / `flt-test` | 试跑项目（如 `flutter-minimal`） | 基准组，**不含** `PINMODULE-*` | 用 03 第 4 步的 prompt 全文（通用原文 + 2.4 真缺口，3.4 重复块已删） |
| `pin-design` | `flutter-pin-module` | `flt-design` 基础上 + `PINMODULE-BASE` | **直接复制 `flt-design` 的 prompt，一字不改** |
| `pin-implement` | `flutter-pin-module` | `flt-implement` 基础上 + `PINMODULE-BASE` | 直接复制 `flt-implement` 的 prompt |
| `pin-review` | `flutter-pin-module` | `flt-review` 基础上 + `PINMODULE-BASE` | 直接复制 `flt-review` 的 prompt |
| `pin-test` | `flutter-pin-module` | 与 `flt-test` 相同（仅 projectId 不同） | 直接复制 `flt-test` 的 prompt |

- Flutter 工作流**结构不变**：跑哪个项目，就把 design/implement/review/test 四个节点的 `agentId` 指向哪组角色（试跑指 `flt-*`，跑 flutter-pin-module 指 `pin-*`）。
- 按项目分组的理由是**`PINMODULE-*` 规则的静态绑定 + 好认**，不是 `projectId` 强校验：`pin-*` 归属 `flutter-pin-module` 并绑死项目专用规则，`flt-*` 归属试跑项目；已验证 `shared=true` 的 `flutter-minimal` 角色照样出现在 `flutter-pin-module` 的"共享角色" tab 里。早先"projectId 不一致 = 角色不可用"的说法已推翻（见 03 手册 2.0a 的截图证据），别照它复制全量副本。
- 以后接其他 Flutter 项目：照 `pin-*` 模式再复制一组；`PINMODULE-*` 只在项目真的适用时才绑，不适用就只绑 `FLUTTER-*`。

### 1.2 规则绑定（`rules` 数组）

**注意：没有 COMMON-VERIFY 规则——写检分离由工作流的独立 review 节点保证，规则层只保留并入 COMMON-ACCEPT 的自我验证两条。**

**"通用模板绑"绑到 1.1.1 评估后确定的通用角色；"Flutter 模板绑"只有语言相关的 5 个用 1.1.2 新建的 `flt-*` 角色，其余 4 个直接复用同一通用角色（跑 flutter-pin-module 时换 1.1.4 的 `pin-*`，差异只在那节）。**

| 角色（通用 / Flutter 用） | 通用模板绑 | Flutter 模板绑 |
|---|---|---|
| clarify（**两个模板共用同一角色**） | `COMMON-CONTEXT`, `COMMON-ACCEPT` | 同左（不建 `flt-clarify`，不绑 `COMMON-DESIGN`） |
| design / `flt-design` | `COMMON-CONTEXT`, `COMMON-SINGLE-SOURCE`, `COMMON-UI-COMPONENT`, `COMMON-DESIGN`, `COMMON-CODE-QUALITY`, `COMMON-DESIGN-DELIVERABLE`（12-04 新增，只绑 design） | 同左 + `FLUTTER-ARCH`, `FLUTTER-ROUTE`, `FLUTTER-WIDGET` |
| implement / `flt-implement` | 全部 `COMMON-*`（除只绑 design 的 `COMMON-DESIGN-DELIVERABLE`）+ `COMMON-IMPLEMENT-DELIVERABLE`（12-04 新增，只绑 implement，与 design 契约同构的四阶段过程） | 全部 `COMMON-*`（同上）+ 全部 `FLUTTER-*`（`pin-implement` 另绑 `PINMODULE-BASE`，见 1.1.4） |
| review / `flt-review` | `COMMON-QUALITY`, `COMMON-CODE-QUALITY`, `COMMON-DOC`, `COMMON-SINGLE-SOURCE`, `COMMON-UI-COMPONENT`, `COMMON-DESIGN` | 同左 + `FLUTTER-ARCH`, `FLUTTER-DI`, `FLUTTER-EVENTBUS`, `FLUTTER-ROUTE`, `FLUTTER-WIDGET`（`pin-review` 另绑 `PINMODULE-BASE`） |
| test / `flt-test` | `COMMON-ACCEPT` | 同左 + `FLUTTER-BUILD` |
| — / `flt-ui-verify`（可选新建） | — | `COMMON-ACCEPT`, `COMMON-DESIGN`, `FLUTTER-WIDGET` |
| `ac-coverage`（**两个模板共用同一角色**） | `COMMON-ACCEPT` | 同左（不建 `flt-ac-coverage`；Flutter 核对项写进 5.4.2 prompt） |
| mr（**两个模板共用同一角色**） | `COMMON-GIT`, `COMMON-SAFETY` | 同左（不建 `flt-mr`） |
| deliver（**两个模板共用同一角色**） | `COMMON-GIT` | 同左（不建 `flt-deliver`） |

> 规则全文在 `01-rules-distilled.md` 第 2、3 节，每条都给了可直接粘贴的正文。

### 1.3 skill 绑定（可选，看 5.3 的注意）

平台 skill 库当前为空，要先导入才有得选。建议只绑：
- design / implement：`design-analyzer`（自研，摹客 JSON → 规格文档；与 COMMON-DESIGN 口径一致，导入前靠规则兜底）
- implement：`dart-write-documentation`、`flutter-add-widget-test`
- test：`dart-run-static-analysis`

**关键**：如果绑 `flutter-apply-architecture-best-practices`，必须在 implement 的 prompt 里加一句"架构以项目 `rules/` 为准，官方 skill 的 ChangeNotifier/go_router 建议不适用于本项目"，否则 AI 会写出与你重构方向冲突的代码。

### 1.4 设计稿交付约定（创建需求时怎么把设计稿给到 agent）

**平台事实**（2026-12-01 查库确认）：

- 需求 = `issues` 表一条记录，`description` 是纯文本 markdown；另有一张 `issue_images` 表（`name` / `media_type` / `data` blob / `position`），说明创建/编辑需求时**支持直接上传图片**。
- 节点 prompt 里的 `{{input}}` 拿到的是需求文本；issue 图片如何进入 run 工作区，平台侧消费链路**未验证**（查库时 oracle 断连），按下面验证项在试跑时确认。

三条通道，按优先级：

**通道 1（主）：设计稿进仓库** —— 推荐，与 COMMON-DESIGN"有 spec 先读 spec"、design-analyzer skill 天然对齐：

1. 有摹客导出 JSON → 用 design-analyzer 转成 spec（规格 `.md` + 图层 `.json`），连同参考截图放 `design/specs/<feature>/`，提交进仓库。注意 design-analyzer 脚本默认输出到运行目录下的 `design-analyzer/`，**必须搬到 `design/specs/<feature>/`**（或用脚本的输出目录参数直接写到该路径），否则第 7 节 ui-sim-verify 和 COMMON-DESIGN 都读不到。
2. 需求 `description` 里明确写路径，例：`设计稿 spec：design/specs/cart-v2/spec.md；参考图：design/specs/cart-v2/*.png`。
3. design / implement / review（启用第 7 节后含 ui-sim-verify）按 COMMON-DESIGN 从仓库读，**不需要任何额外传参**；数值是文本可 diff、可追溯，review 也能照着查偏离标注。

**通道 2（备）：创建需求时直接传图**（issue_images 机制）：

- 适合没有摹客 JSON、只有截图参考的情况。
- **未验证项**：建一个带图需求试跑，检查 clarify / design 节点的 run_logs 与 run 工作区里图片是否落地。落地 → 该通道可用，多模态 ui-sim-verify 也能直接用；不落地 → 只能走通道 1。

**通道 3（不推荐）：摹客/Figma 在线链接当主通道**：

- agent 没有登录态，链接打不开。description 里可以附链接给人工对照，但**不能只写链接**。

**配套约束（该句已并入 03 手册 2.3 的 clarify 完整 prompt，这里只作说明）**：

```
需求涉及设计稿时，requirement.md 必须写明设计稿产物的仓库路径（spec 文件与参考图），并把"按 spec 实现、偏离须标注"列入 AC；仓库内没有设计稿产物时明确写"无设计稿"，禁止只给在线链接。
```

> 平台内置 clarify prompt 原文**没有**这句（逐字读库确认，见 2.4），它属于真缺口，已在 03 手册 2.3 的完整可粘贴 prompt 里补上；不要再手工往 prompt 里粘第二遍。

---

## 2. 前端交付 LOOP 详细设置

### 2.1 工作流级设置

| 字段 | 值 |
|---|---|
| name | 前端交付 LOOP |
| status | published |
| sandboxProfileId | `generic-docker` |
| 项目 | 你的前端项目 |

### 2.2 节点表

| id | name | type | agentId | maxAttempts | artifactOutputs |
|---|---|---|---|---|---|
| clarify | 需求定型 | agent | 1.1.1 评估后的通用 clarify 角色 id（复用则沿用原 id） | 2 | `requirement.md` |
| design | 方案设计 | agent | 同上，通用 design 角色 id | 2 | `design.md` |
| implement | 开发实现 | agent | 同上，通用 implement 角色 id | 2 | `implementation.md` |
| review | 独立评审 | agent | 同上，通用 review 角色 id | 2 | `review.md` |
| test | 测试验证 | agent | 同上，通用 test 角色 id | 2 | `test-report.md` |
| ac-coverage | 需求覆盖核对 | agent | `ac-coverage`（新建通用角色，两个模板共用，见 5.4） | 2 | `ac-coverage-report.md` |
| accept | 人工验收 | approval | — | — | — |
| mr | 发起 MR | agent | 同上，通用 mr 角色 id | 2 | `mr-body.md` |
| deliver | 交付汇总 | agent | 同上，通用 deliver 角色 id | 2 | `delivery.md` |

> **agentId 与角色 id 强绑定**：1.1.1 评估为"复用"的角色，这里填原 id（一个字都别改）；评估为"新建前端角色"的，这里填新 id。填错就"角色不可用"。

> **字段格式（照 0.1 实录，不要发明）**：`artifactOutputs` 是对象数组，如 `[{"name":"clarify","path":"requirement.md","required":true,"mediaType":"text/markdown"}]`；`accept` 节点保留 `rejectTo: "implement"` 与 `maxAttempts:1`；`mr` 节点复用内置角色的 verification（`mr-pushed` + `mr-opened`，`loop:true`），不自己写推送校验。

### 2.3 边（edges）

```
clarify → design        when: success
design → implement      when: success
implement → review      when: success
review → test           when: success
test → ac-coverage      when: success
ac-coverage → accept    when: success
accept → mr             when: success
mr → deliver            when: success
```

全部 `when: "success"`（0.1 实录）。**不建 REJECT 打回边**：review/test/ac-coverage 的 REJECT 结论写在报告里，人工在 accept 驳回 → `rejectTo: implement` 自动回实现。

### 2.4 要不要给通用角色追加 prompt：只有 1 处需要

**先核对事实**（2026-12-02 逐字读库里 7 个通用角色的 prompt 原文确认）：

- 内置 **review** prompt 原文已含："独立审查改动及测试证据""发现阻断问题必须明确写出 REJECT""不得伪造通过结论"——这几条不用再粘。
- 内置 **implement** prompt 原文只有一句"依据 requirement.md 和 design.md 实现需求……记录到 implementation.md"，**没有** AC→用例映射、git diff 自检；内置 **test** prompt 原文只有"将命令、退出码、结果、未验证范围写到 test-report.md"，**没有**"列出全部 AC"。
- rules 全文覆盖了"重复口径、注释原因与分行、顺手重构、边界组合、自证虚报"这些**审查口径**，但**不**要求 implementation.md 写映射表、test-report.md 列全部 AC——这些是产物格式要求，rules 里没有。

> ⚠ 勘误：此前写"内置 implement/test prompt 已含 AC→用例映射和列全部 AC"是误判（那次查库输出未逐字展开）。以本节的逐字核对为准。

| 情况 | 追加内容 |
|---|---|
| 按 03 手册启用 `ac-coverage` 节点（默认） | **implement** 补一句产物格式要求（见下）；**review** 不补（审查口径已在 rules，AC 反查由 ac-coverage 节点专职做）；**test** 补一句"列全部 AC" |
| 暂不启用 ac-coverage（5.4.4 方式 B） | 在上面基础上，review 再补一句 AC 反查 |

**implement 追加**（粘在内置 prompt 的"完成本节点约定的工作并交付产物。"之后）：
`implementation.md 必须列「AC 编号 → 测试用例/验证方式」映射表；提交前 git diff 自检，确认无调试残留、无无关改动。`

**test 追加**（同位置）：
`test-report.md 必须列出 requirement.md 的全部 AC 编号，包括"未找到实现"的；未验证的写明原因。`

这两句是 `ac-coverage` 节点能读到映射表、并逐 AC 核对的前提，必须补。`clarify` 的编号 AC、设计稿仓库路径两句同样是真缺口，已并入 03 手册 2.3 的 clarify 完整 prompt（照整段粘贴即可，不要另行补第二遍）。

---

## 3. Flutter 交付 LOOP 详细设置

### 3.1 工作流级设置（最关键）

| 字段 | 值 | 为什么 |
|---|---|---|
| sandboxProfileId | **`macos-native`** | 绝不能用 `generic-docker`：镜像里没有 Flutter SDK/模拟器，会重演 `bwrap sandbox unavailable` 和 `flutter: command not found` |
| 默认 Runner | 你的 Mac Runner + 共享 `flutter-pin-module` 项目 | 否则任务回退云端；12-04 实测 runner 必须共享实际项目，否则回退云端 bwrap 报错 |
| 状态 | published | — |

> **2026-12-04 两条 LOOP 并存**：`flutter-delivery`（`flutter-minimal`、shared=true、团队共享只读、`flt-*` 角色、无 bot）是通用模板；`flutter-pin-delivery`（`flutter-pin-module`、shared=false、项目内可编辑、`pin-*` 角色、绑「研发进展通知」bot）是实际跑 flutter-pin-module 的专用版。两者节点结构、prep/gate 脚本完全相同，仅 #3–#6 的 agentId 与归属/通知不同。
>
> 你之前的疑问"macos-native 不用改吗"：不但不改，它就是为终结那些问题而存在的。`flutter-sdk-prep` + `gate` 两个 script 节点才是 SDK 克隆/pub cache/telemetry 那些坑的解药，两者配套。

### 3.2 节点表

| id | name | type | agentId | 关键设置 |
|---|---|---|---|---|
| flutter-sdk-prep | Flutter SDK 准备 | script | — | **从旧工作流逐字节复制**（已完成，快照在 `~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/`），不要重写。内含 `cp -ac` 克隆 SDK+pub cache 到 workspace、HOME 重定向、FLUTTER_SUPPRESS_ANALYTICS、`.agentflow-bin/flutter` 包装命令、`AGENTFLOW_WORK_BRANCHES` 定位工程根 |
| clarify | 需求定型 | agent | **复用通用 `clarify`** | 同通用；需求里写清页面/交互即可，不建 `flt-clarify` |
| design | 方案设计 | agent | `flt-design` | 同通用 + FLUTTER-ARCH/ROUTE/WIDGET |
| implement | 开发实现 | agent | `flt-implement` | prompt 见 03 第 4.2，`executorId=opencode`（CLI 选择见 1.1.3） |
| review | 独立评审 | agent | `flt-review` | prompt 见 03 第 4.3 |
| test | 测试验证 | agent | `flt-test` | 同通用 + FLUTTER-BUILD |
| gate | 静态门禁 | script | — | **从旧工作流逐字节复制**（已完成）：`flutter analyze --fatal-infos` / `dart format --set-exit-if-changed .` / `flutter test --coverage`，用 `.agentflow-bin` 包装命令，退出码非 0 即失败 |
| ac-coverage | 需求覆盖核对 | agent | **复用通用 `ac-coverage`** | **强烈建议启用**，见 5.4；从 requirement.md 逐条 AC 反查实现，专治漏实现 |
| ui-sim-verify | 模拟器 UI/交互验收 | agent | `flt-ui-verify` | **可选增强节点**，见第 7 节；前提不满足就删掉此节点，让 ac-coverage 直连 accept |
| accept | 人工验收 | approval | — | — |
| mr | 发起 MR | agent | **复用通用 `mr`** | 同通用 + 排除 pubspec.lock 噪音写进 prompt |
| deliver | 交付汇总 | agent | **复用通用 `deliver`** | 同通用 |

> **只有 5 个 `agentId` 指向新建的 `flt-*` 专用角色**（design/implement/review/test/ui-verify），其余 4 个（clarify/ac-coverage/mr/deliver）直接复用通用角色。节点 id 沿用原值即可，不要为了"看起来统一"给流程性角色也套 `flt-` 前缀——那只会增加 `agentId` 漏改的风险。

### 3.3 边（edges）

```
flutter-sdk-prep → clarify      when: success
clarify → design                when: success
design → implement              when: success
implement → review              when: success
review → test                   when: success
test → gate                     when: success
gate → ac-coverage              when: success
ac-coverage → accept            when: success   （启用 ui-sim-verify 时：ac-coverage → ui-sim-verify → accept）
accept → mr                     when: success
mr → deliver                    when: success
```

全部 `when: "success"`。gate 失败靠 `maxAttempts:2` 自动重试；REJECT 结论写报告，人工在 accept 驳回 → `rejectTo: implement`。

### 3.4 Flutter 角色的 prompt 追加：只留 rules 里没有的

> 2026-12-02 逐条核对结论：**此前的"Flutter 工程专属约束 / Flutter 专属审查项"两大块全部删除**——架构、路由、DI、事件总线、codegen、注释、UI 组件、历史数据兼容、基类体系这些全部已在 1 节的 rules 里（且绑到对应角色），往 prompt 里再写一遍是重复注入，不改行为还让 prompt 变长。完整可粘贴的 prompt 以 03 手册第 4 步为准。

真正不在 rules 里、需要进 prompt 的只有**产物格式要求**：

- **implement** 追加：`implementation.md 必须列「AC 编号 → 测试用例/验证方式」映射表；实现 AC 里若有 UI 项，写清"哪个 widget 负责、用哪个构造参数注入"。`
- **test** 追加：`test-report.md 必须列出 requirement.md 的全部 AC 编号，包括"未找到实现"的；未验证的写明原因。`
- **review** 不追加（审查口径全在 rules；AC 反查由 `ac-coverage` 节点专职做）。

> wrapper 命令（`.agentflow-bin/{flutter,dart}`）与"沙箱里不能用 `fvm flutter`"已修正进 `FLUTTER-BUILD` 规则（见 01 第 3.1 节，03 手册第 1.17 条），不再写进 prompt。

### 3.5 script 节点注意事项（复用旧的，别重写）
- prep 和 gate 两个 script 从你跑通的 `flutter-minimal` 工作流**原样复制**（该工作流已删，删前快照在 `~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/deleted-flutter-minimal.json`）。
- 它们内部的 SDK 克隆、pub cache 克隆、HOME 重定向、telemetry 抑制、`.agentflow-bin` 包装、`AGENTFLOW_WORK_BRANCHES` 定位——都是首跑踩坑逐条修出来的，重写会重新踩坑。
- gate 的 `PUB_CACHE` 环境变量要和 wrapper 一致，指向 workspace 内克隆，不能指回只读的宿主 `~/.pub-cache`。

---

## 4. 从零建模板的操作顺序（照做即可）

1. **建规则资产**：把 `01-rules-distilled.md` 第 2、3 节的每条规则建为 LoopForge rule（`COMMON-*`、`FLUTTER-*` 和 `PINMODULE-BASE`，含新增的 `COMMON-UI-COMPONENT`、`COMMON-DESIGN`），设 shared=true。规则本身没有项目绑定字段，`PINMODULE-BASE` 靠 1.1.4 的 `pin-*` 角色绑定收口。**2026-12-03 新增 `COMMON-CODE-QUALITY`（代码质量基线）**：业内公认质量维度（可读性/单一职责/复用/YAGNI 抽象/健壮性/状态清晰），已做全量去重——不与 COMMON-QUALITY 合并（纪律规则 vs 质量基线，受众不同），复用条衔接 SINGLE-SOURCE / UI-COMPONENT，一致性条由 QUALITY + FLUTTER-ARCH 覆盖故不单列；正文内联在 03 §1.4a。**2026-12-04 新增 `COMMON-DESIGN-DELIVERABLE`（方案设计交付契约）**：只绑 4 个 design 角色，把原先重复写在四份 prompt 里的交付边界收进规则；参考内置 `generic-product-delivery-design` 与 superpowers 的 `brainstorming`/`writing-plans`，正文内联在 03 §1.4b。**同日二次修正**：规则加入停止条件（核对已有提交一次 + 三选一判定 + 拿到判定即写方案），`COMMON-CONTEXT` 的"git log/blame 了解历史"改为"能解释即止、限于直接相关文件"；依据是 OpenAI Codex best practices 的完成标准、Anthropic 的长任务停止条件与 harness engineering 的 WIP=1 + 完成证据，因 12-04 第二次试跑 design 32 分钟查同一提交 4 遍不出方案。**同日三次修正（结构化重构）**：第三次试跑（run-1796386610713536940）design 35 分钟 / 76 次调用 / 0 文字输出——判定为"需新增"后停止条件管不到读代码阶段，且规则已成 7 条碎约束堆叠。参照 Anthropic explore→plan→code→commit、superpowers `brainstorming` 编号清单 + `writing-plans` 文件结构先行/禁止占位符、REPIT 的 Out-of-Scope，把规则整体重构为**四阶段流程**（列问题清单→一轮调研→成稿→自检交付），每阶段有产物与完成标志；正文以 01/03 为准。**同日全面整理（规则+角色）**：以同一套范本审计三个自定义 LOOP 涉及的全部 16 角色、规则总数 19→20。落地：新增 `COMMON-IMPLEMENT-DELIVERABLE`（实现交付契约，绑 3 个 implement，与 design 契约同构）；`FLUTTER-BUILD` 库内正文对齐（清掉"命令加 fvm 前缀"残留——沙箱 fvm 必失败）；`COMMON-CONTEXT` 去掉"确认后再动手"死锁（LOOP 中段无确认环节）；flt-*/pin-* 八角色补绑 `public-engineering`；clarify prompt 残句修复。备份 `loopforge-backup/roles-rules-audit-2026-12-04/`。
2. **建/改角色**：
   - 通用：按 1.1.1 对现有 7 角色**逐个评估**，决定复用 / 就地修 / 新建；复用的一律不动 id。
   - Flutter：按 1.1.2 **只新建 4+1 个语言相关专用角色**（`flt-design`/`flt-implement`/`flt-review`/`flt-test`，启用第 7 节时加 `flt-ui-verify`）；`clarify`/`ac-coverage`/`mr`/`deliver` **直接复用通用角色，不建 `flt-` 版本**。按 1.1.3 设 CLI，再按 1.2 绑 rules、1.3 绑 skill（可选）。要跑 flutter-pin-module 时按 1.1.4 再复制一组 `pin-*`（prompt 抄 `flt-*`，rules 加 `PINMODULE-*`）。
   - `ac-coverage`（5.4）：**只建一个通用角色** `ac-coverage`，两个模板共用（prompt 见 5.4；不复用 review 角色——它的职责就是抓独立评审漏掉的需求项）。
3. **建工作流**：**复制 `generic-frontend-delivery` 再改**（骨架/边/rejectTo/mr verification 全现成，见 0.1）→ 前端交付 LOOP 保持 `generic-docker`；Flutter 复制后改 `macos-native` → 插/删节点、改 `agentId`。
4. **Flutter 模板额外**：从旧 `flutter-minimal` 工作流（已删，快照在 `~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/`）复制 prep/gate 两个 script 节点，插到开头和 gate 位置；`ui-sim-verify` 按 7.8 阶段 0 验证通过后再插。
5. **改 prompt**：按 2.4 只补真缺口（默认启用 ac-coverage 时通用 review/test 不用追加）；按 5.4.2 配通用 `ac-coverage` 角色的 prompt；启用第 7 节时按 7.6 配 `flt-ui-verify` prompt，并把 Semantics identifier 要求写进 FLUTTER-WIDGET。
6. **发布自检**：
   - 通用角色：1.1.1 四评估项逐个打勾，复用/就地修/新建的结论逐个记下来；`shared=true`、`executorId` 有效
   - Flutter 角色：4+1 个 `flt-*`（design/implement/review/test/ui-verify）全部 `shared=true`、非空 `projectId`、按 1.1.3 设了 `executorId`
   - 节点 `agentId` 都能对应到实际角色（无漏改）；Flutter 只有 design/implement/review/test/ui-verify 指向 `flt-*`，clarify/ac-coverage/mr/deliver 指向通用角色
   - `ac-coverage` 节点与角色都在；`accept.rejectTo=implement` 保留；`artifactOutputs` 用对象数组格式且含 `ac-coverage-report.md`
   - Flutter 模板 `sandboxProfileId=macos-native`，prep/gate 脚本原样复制
   - 每个 agent 节点有 `artifactOutputs`（产出文件名正确）
   - 边没有悬空（source/target 都存在；删掉 `ui-sim-verify` 时记得把 `gate → ac-coverage → accept` 的直连补上）
   - 若启用 `ui-sim-verify`：7.3 四条前提逐条打勾，尤其"App 能装到模拟器"和"执行器能读图"
7. **试跑**：用一个小需求各跑一次，重点看 gate 是否全绿、review 是否真打回过不合格实现、test-report 是否按 AC 写；UI 节点先看截图是否稳定落盘，再看 agent 判定是否可信。

---

## 5. 关键决策与需求覆盖核对（ac-coverage）

### 5.1 角色新建 vs 复用（已拍板）
- **通用**：先按 1.1.1 逐角色评估，能用就复用、不新建；不能用才就地修或新建。不是"全部复用"也不是"全部重建"。
- **Flutter**：**只给语言相关角色建 `flt-*` 专用**（design/implement/review/test/[ui-verify]，判据见 1.1）；流程性角色 clarify/ac-coverage/mr/deliver 直接复用通用，不建专用——它们不产 Dart 代码，套前缀没有意义，只增加 `agentId` 漏改风险。
- 理由：Flutter 约束只污染真正写/审 Dart 代码的角色；把整条工作流都换前缀是过度隔离。

### 5.2 执行器（CLI）选型（2026-12-03 重写：按步骤选，不再全局一刀切）

**平台候选只有 4 个**：`codebuddy` / `opencode` / `claude`(Claude Code) / `codex`——这是 LoopForge executor 层的枚举上限。市面上其他 CLI（Gemini CLI、Cursor CLI、Aider、Goose、iFlow 等）平台没有对应 executor，不进候选；想借它们的模型参与某环节，用 `opencode` 壳 + 对应模型即可（opencode 本身模型无关，支持 75+ provider）。

**铁律：写检分离**——implement 与 review/test 必须异源（不同 vendor）。写代码的模型查不出自己的盲区，这是多模型 review 的核心共识；业界案例：Spotify 给后台编码 agent 加独立裁判环节后，成功率从 20-30% 提到约 80%。附带收益：厂商分散后一家限流/宕机不会全瘫。

各 CLI 能力画像（2026 年底社区共识与基准）：

| CLI | 强项 | 短板 |
|---|---|---|
| `claude` | 架构规划、风险分析、长任务持续执行、跨文件重构第一命中率高（SWE-bench 72.7%）、subagents 与权限精细、**多模态读图** | token 消耗大（约为 Codex 的 4 倍） |
| `codex` | **review 严格**（自带 review 子命令、P1/P2 问题分级）、token 效率 2-3x、可执行性/API 把关严、DevOps/infra | 前端/视觉偏弱 |
| `opencode` | 模型无关外壳、BYOK 按量、多模型随时切换 | 壳不带模型，效果=所配模型；生态最弱 |
| `codebuddy` | 平台原生托管 key、国内额度友好 | 不在主流编码基准评测里，主力环节证据不足 |

**按步骤推荐矩阵**：

| 步骤 | 方案 A（质量优先） | 方案 B（成本优先） | 要点 |
|---|---|---|---|
| clarify 需求定型 | `opencode`（快/便宜模型） | 同左 | 写 AC 是语言理解活，不需要重型 CLI |
| design 方案设计 | `claude` | `codex` | 架构/风险分析是 Claude 共识强项 |
| implement 开发实现 | `claude` | `codex` | A：复杂重构/长任务命中率高；B：token 效率 2-3x |
| review 独立评审 | **`codex`（必须与 implement 异源）** | **`claude`（必须与 implement 异源）** | codex 的 review 子命令 + P1/P2 分级天然契合评审角色 |
| test 测试验证 | `codex` 或 `opencode` | 同左 | 与 implement 异源；执行类任务重 token 效率 |
| mr 发起 MR | `opencode` 或 `codebuddy` | 同左 | 机械 git 操作，便宜稳定即可 |
| deliver 交付汇总 | `opencode` 或 `codebuddy` | 同左 | 机械汇总，无需强模型 |
| `flt-ui-verify`（可选节点） | `claude` | 同左 | 多模态读模拟器截图，claude 读图最强 |

两套方案的本质只是 **implement/review 的 vendor 对调**：claude 写 + codex 查（质量优先）vs codex 写 + claude 查（成本优先）。design 跟随 implement 同源（设计→实现的连贯性优先），review/test 永远异源。

**落地规则**：
- 换 CLI 只改角色 `executorId` + `model`——不同 CLI 的 model 命名空间不同（opencode 的 `free-more` 到 claude/codex 下要重新对应），prompt/rules/skill 全不用动。
- Runner 沙箱 CLI state 目录（`.codex`/`.claude`/`.codebuddy`）由 Runner 冻结下发，不用手配；但换 executor 的角色**先单独试跑一次**再上正式需求。
- 现状备注：~~平台上所有角色目前是 `opencode`+`deepseek-v4.1-flash-free`~~ **2026-12-03 升级全部完成**（用户拍板：主写用 claude、检查用 codex，按实现分界一刀切）。**模型名按平台步骤用途命名体系填**（用户确认的对应：`req-freeze`=需求定型、`solution-design`=方案设计、`implementation`=开发实现、`independent-review`=独立评审/需求核对、`test-verify`=测试验证、`code-dev`=其他——这些是模型目录里的真实模型名，不填 claude-sonnet-5 这类原始模型名）：

  | executor | model | 角色 | 状态 |
  |---|---|---|---|
  | `claude` | `solution-design` | 4 组 design | ✅ 2026-12-03 |
  | `claude` | `implementation` | 4 组 implement | ✅ 2026-12-03 |
  | `codex` | `independent-review` | 4 组 review + `ac-coverage`（需求核对与独立评审同源，用户指定） | ✅ 2026-12-03 |
  | `codex` | `test-verify` | 4 组 test | ✅ 2026-12-03 |
  | `codex` | `code-dev` | 2 组 mr + deliver | ✅ 2026-12-03 |
  | `opencode` | `deepseek-v4.1-flash-free` | 2 个 clarify（2026-12-03 用户指定免费模型） | ✅ 2026-12-03 |
  | `claude` | 待定 | `flt-ui-verify`（未建） | 届时配 claude（读图） |

  备份：`loopforge-backup/cli-upgrade-2026-12-03/`（batch1-codex-before / batch23-before）。issue-fix 组原为 codebuddy/None，本轮全部统一。**换 executor 的角色先单独试跑一次再上正式需求。** 补充事实：`user_configs` 的 `*_models` 三字段全 NULL（2026-12-03 查库）；model 填 `default`/空 = CLI 默认模型。

### 5.3 skill 值不值得加
- 平台的 `skills` 表当前是空的，官方 26 个 skill 要导入才能用。
- 对 opencode 只有文本注入，价值打折；对 claude 是原生支持。
- 建议：先把流程跑稳，再导入 `dart-write-documentation`、`flutter-add-widget-test`、`dart-run-static-analysis` 三个。绑 `flutter-apply-architecture-best-practices` 必须配 1.3 的冲突声明。

### 5.4 ac-coverage：需求覆盖核对（专治"需求写了、实现漏了"）

**这是你补充的问题，单独设节点**。之前 review/test 没发现漏实现，根因是它们从"这次改了什么代码"出发核对；必须从"requirement.md 的每一条 AC"出发逐条销项，才能抓到"根本没写的代码"。

#### 5.4.1 节点设置

| 字段 | 值 |
|---|---|
| id / name | `ac-coverage` / 需求覆盖核对（通用） |
| type | agent |
| agentId | **只建一个通用角色 `ac-coverage`，两个模板共用**。不要复用 review/test 角色（它们没抓到过这个问题，职责不同），也不要建 `flt-ac-coverage`（不产 Dart 代码，无意义） |
| maxAttempts | 2 |
| artifactOutputs | `ac-coverage-report.md` |
| executorId | 沿用通用角色的现有 CLI（见 1.1.3） |
| rules | `COMMON-ACCEPT`（两个模板共用同一角色；Flutter 核对项写在 5.4.2 prompt 第 5 条，不另绑 `FLUTTER-BUILD`，因该节点不跑构建） |
| 输入 | prompt 里写 `{{input}}` / `{{repository}}` / `{{upstream}}` 三行（平台运行时替换；不写就不会注入）；核对依据文件由 `artifactOutputs` 写进共享工作区，后续节点按路径直接读，不需要额外配 inputs |
| 打回 | 无自动打回边（0.1 实录）：报告 REJECT 结论 → 人工在 accept 驳回 → `rejectTo: implement` 自动回实现 |

#### 5.4.2 prompt（可直接粘贴到该角色）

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

#### 5.4.3 暂不启用 ac-coverage 时的最小保险（方式 B 专用）

只加两句（review 的 AC 反查 + test 的列全部 AC；内置 prompt 和 rules 已覆盖的不重复写）：

- **review prompt** 追加：`- 从 requirement.md 逐条 AC 反向核对是否有实现代码，不要只看 diff 改了什么。发现漏实现写 REJECT。`
- **test 必须加**（与 2.4 一致）：`test-report.md 必须列出 requirement.md 的全部 AC 编号，包括"未找到实现"的；未验证的写明原因。` 内置 test prompt **没有**"列出全部 AC"，早先"内置已有"是误判（见 2.4 勘误），照那个写会漏 AC。
- **accept 人工验收**：按 AC 清单逐条勾，不靠"页面看着差不多"。
- **默认路径（方式 A，启用 ac-coverage 节点）不需要 review/test 这两处追加**——因为方式 A 有 `ac-coverage` 专职逐 AC 反查；方式 B 才需要。

#### 5.4.4 两种落地方式

| 方式 | 做法 | 适用 |
|---|---|---|
| A（推荐） | 新建 `ac-coverage` 节点 + 专用角色，按 5.4.1/5.4.2 配（打回走 `accept.rejectTo`） | 想根治漏实现 |
| B（最小改动） | 不建节点，按 5.4.3 补 review 的 AC 反查句 + test 的列全部 AC 句，accept 时手工核对 | 先不动工作流结构 |

---

## 6. 已知坑（写给你，避免重踩）

| 坑 | 表现 | 规避 |
|---|---|---|
| **需求漏实现但流程全绿** | review/test 都过了，人工才发现需求里的功能根本没写 | 启用 5.4 的 `ac-coverage` 节点，**从 AC 反查 diff**；不建节点就先补 5.4.3 两句，accept 按报告逐条勾 |
| 通用/Flutter 角色混用 | Flutter 约束污染通用模板，或 Flutter 节点绑到通用角色导致约束不生效 | 通用按 1.1.1 逐个评估；Flutter **只给 design/implement/review/test/(ui-verify) 建 `flt-*`**，clarify/ac-coverage/mr/deliver 复用通用角色，节点 `agentId` 逐个核对 |
| CLI 没按角色选 | `flt-ui-verify` 用 opencode 不支持读图，报告却写"已确认 UI 还原" | 按 1.1.3 选 CLI，先实测读图；不支持就降级"截图落盘 + 人工验收" |
| 沙箱 profile 错 | 任务跑云端 Docker，`flutter: command not found` / `bwrap sandbox unavailable` | Flutter 模板必须 macos-native + Runner 共享项目 |
| 角色 unavailable | 前端灰掉，节点选不到人 | shared=true + executorId 有效 |
| pubspec.lock 噪音 | 48 行 diff，全是 source url 变化 | mr 节点排除；同步代码只拿 lib/ |
| 测试虚报覆盖 | test-report 写"已通过"但没跑 | COMMON-ACCEPT + review 对照 AC 映射实际代码 |
| 官方 skill 冲突 | AI 按 ChangeNotifier/go_router 写 | FLUTTER-ARCH 写明以项目约定为准 |
| 规则文件过期 | 项目 rules/ 是 10/29，代码 11 月已变 | 用 01-rules-distilled.md 的差异表同步回项目 rules/ |
| 新 clone 的 workspace 一开始没有 `.ios` | 它们被 gitignore | 跑 `make get`（`flutter pub get`）就会自动生成；不用 `flutter create`，不用手工建壳 |
| 模拟器前提没查就加节点 | ui-sim-verify 卡在"找不到元素 / agent 不识图" | 按 7.3 四条前提逐条实测后再启用；先走 7.8 阶段 0 |
| Maestro 选择器用 Flutter Key | flow 找不到元素、静默失败 | 用 `Text` 文案或 `Semantics(identifier: ...)`，Maestro 看不到 Key |
| 把 integration_test 当 UI 验收 | 只是在 Dart 侧断言 widget 树，不是真实交互路径 | 交给 test 节点；ui-sim-verify 用 Maestro 黑盒跑模拟器 |

---

## 7. 模拟器 UI/交互验收节点（`ui-sim-verify`，可选增强）

> 回答你的问题："有没有办法加一个 agent 跑模拟器测试的环节，不是单元测试，而是检查 UI 还原、交互实现？"
> **有。** 推荐 **Maestro（模拟器上的黑盒交互 + 截图） + 多模态 agent（读截图对照设计稿判定）**，挂成 `gate` 之后、`accept` 之前的一个 agent 节点。
> 这一节是**设计 + 落地前提**，Maestro 在你这个 module 工程上还没实测过，所以先按 7.8 的阶段 0 手工验证，跑通了再加节点——别重演首跑那种"流程环境问题"。

### 7.1 它解决什么，不解决什么

| | 内容 |
|---|---|
| **解决** | 在真实 iOS/Android 模拟器上启动 App，走交互路径（展开/收起、勾选、按钮可用性、跳转），导出截图；由 agent 对照 design spec / 需求 AC 判定还原度与交互是否符合，产出 `ui-verify-report.md` |
| **不解决** | 不是单元测试，不替代 `test` 节点的 `flutter test --coverage`；不替代 `gate` 的 `analyze/format/test`；不验证服务端数据正确性 |

### 7.2 技术选型（结论先行）

| 方案 | 能力 | 代价 / 限制 | 结论 |
|---|---|---|---|
| **Maestro** | 官方支持 Flutter，走 **Semantics Tree** 黑盒交互；`tapOn`/`inputText`/`assertVisible`/`takeScreenshot`；`--test-output-dir` 落盘截图、`--format=JUNIT` 出报告、`--analyze` beta AI Insights；提供 `maestro mcp`，Claude Code / Cursor / Codex 可直连 | 需要 App 已安装到模拟器；无文字的图标要补 `Semantics(identifier: ...)`；不认识 Flutter Key | **主推** |
| `integration_test` | Flutter 官方，Dart 内驱动，能跑在设备上，能用 `flutter_test` API | 不能操作原生平台 UI；本质是"代码里写断言"，与现有 `test` 节点重叠 | 组件级补充，别当 UI 验收 |
| Patrol | 能操作原生弹窗/权限/平台视图 | 要改 native 工程、依赖重，你当前不需要 | 暂不引入 |
| `xcrun simctl ... screenshot` | 纯截图 | 只能截图不能交互 | 兜底：给人工验收附静态图 |

**为什么选 Maestro**：零 `pubspec.yaml` 侵入、直接测编译后的 App、流程用 YAML 可读可审、截图与报告天然落盘；你的 Flutter 3.47.2 满足 Semantics identifier 要求的 3.19+。再加上 Maestro MCP，可以让 agent 自己写、跑、调 flow，而不是人肉喂脚本。

### 7.3 四条硬前提（不全部满足就别加这个节点）

1. **独立 runner 由 `make get` 自动生成，不用人工建**
   代码确认：`Makefile` 的 `run-ios` = `cd .ios && fvm flutter run`，`run-android` = `cd .android && fvm flutter run`；`.ios/` 的 bundle id 是 `com.gree.salessystem.flutter.flutterPinModule`，`lib/config/compile_mode.dart` 按包名自检自动判 `SINGLE_COMPILE=true`，`main.dart` 启用 `initialRoute`。所以**不用新建壳工程、不用注释 module 配置块**。
   **生成机制**：Flutter tool 对 module 项目在"平台工具准备"阶段会自动重建 ephemeral host app——iOS 侧是 `flutter_tools/lib/src/xcode_project.dart` 的 `_regenerateModuleFromTemplateIfNeeded()`：当 `.ios` 比 `pubspec.yaml` 旧或比 tools stamp 旧，就删掉并按 `module/ios/library` + `host_app_ephemeral` 模板重建；Android 侧是 `project.dart` 的 `AndroidProject.ensureReadyForPlatformSpecificTooling`。触发入口就是 **`make get`（`flutter pub get`）**，也是 `make rebuild-ios` = `clean → get → fix-ios → pods` 里 `get` 的作用。所以 workspace 里没有 `.ios` 时，**跑一次 `make get` 就会自动生成**，不需要 `flutter create`，更不用复制本机目录。
   - 切分支时 `post-checkout` hook 会再跑一次 `flutter pub get` + `fix_ios_deployment.sh` + `pod install`，环境自愈。
   - **纠正前两版**：`flutter create --platforms=ios,android .` 和 `flutter create .` 都不是这里的触发方式；前者 module 模板直接拒绝（`create.dart:334-341`），真正的生成器是 `flutter pub get`。
   - 不需要 `ios-pin/salesSystem` 宿主。但要在报告里写清边界：独立单跑只验 **UI 还原与交互**，FlutterBoost 通道、原生平台通道、登录态相关功能仍必须在混编宿主验。
2. **Semantics 可识别**
   Maestro 通过无障碍语义树找元素：`Text`/`TextField` 天然可见；图标、无文字容器要补 `Semantics(identifier: 'project_card_expand', child: ...)`。**Flutter Key 对 Maestro 不可见**。建议把"新增交互控件补 Semantics identifier"写进 FLUTTER-WIDGET，让 implement agent 顺手做，否则 ui-sim-verify 必然找不到元素。
3. **执行器能读图**
   视觉还原判定要求 agent 能看截图。Claude Code 原生支持图片；opencode 是否支持取决于模型，**先实测**：给它一张 png，让它描述图中按钮文案和颜色，描述不出来就走降级路径。
   - 降级：agent 只负责跑 flow、执行断言、落盘截图，视觉项在报告里全部标 `unverified`，交 `accept` 人工节点看；**禁止写"agent 已确认 UI 还原"**。
4. **Runner 沙箱与工具链**
   `macos-native` profile 要允许执行 `/usr/bin/xcrun`、`~/.maestro/bin/maestro`、Java 17，并允许读 `~/Library/Developer/CoreSimulator`。先在 **Runner 环境**手工跑通 `maestro list-devices` 和一个 flow，再加节点——本机 Terminal 能跑不等于 Runner 沙箱能跑（首跑已经证明过这一点）。

另外：验收入口优先用 **widgetbook 用例或 mock 数据**，不要卡在登录/内网接口上；UI 还原和交互本身不需要真实后端。

### 7.4 一次性准备（你自己先跑，不加节点）

```sh
# 0. 确认工程独立跑（本机；.ios 已存在时）
cd /Users/momo/Documents/work/codes/projects/flutter-pin-module
make run-ios          # = cd .ios && fvm flutter run；CompileMode 自动判 SINGLE_COMPILE=true
# 新 clone 的 workspace 若没有 .ios：跑 make get（flutter pub get）即可，
# Flutter 对 module 项目会自动重建 .ios/.android 的 ephemeral host app

# 1. Maestro CLI（需要 Java 17+）
java -version
curl -fsSL "https://get.maestro.mobile.dev" | bash
maestro --help
maestro list-devices

# 2. 模拟器（这台 Mac 当前已有一个 Booted 的 iPhone 17 Pro Max；Runner 环境要重新确认）
xcrun simctl list devices available
# 若没启动：maestro start-device --platform=ios --device-model="iPhone 17 Pro Max" --device-os="iOS-26-4"

# 3. 最小 flow 冒烟，确认截图和报告落盘（appId 用独立 runner 的 bundle id）
maestro --device=<UDID> test ui_flows/smoke.yaml \
  --test-output-dir=artifacts/ui-screenshots/smoke \
  --format=JUNIT --output=artifacts/maestro-report.xml
```

> 官方 CLI 还有 `maestro mcp`。若你换到 Claude Code / Codex，把它挂到角色的 `mcpServers` 里，agent 就能自己写、跑、调 flow；opencode 请先确认是否支持 MCP，不支持就走纯 CLI（`maestro test`）。

### 7.5 节点设置

| 字段 | 值 |
|---|---|
| id / name | `ui-sim-verify` / 模拟器 UI 验收 |
| type | agent |
| agentId | `flt-ui-verify`（1.1.2 新建的 Flutter 专用角色，不复用通用角色） |
| maxAttempts | 2 |
| artifactOutputs | `ui-verify-report.md`、`ui-screenshots/`、`maestro-report.xml` |
| executorId | 优先 `claude`（多模态 + Maestro MCP 一等支持）；opencode 需先按 7.3.3 实测 |
| rules | `COMMON-ACCEPT`、`COMMON-DESIGN`、`FLUTTER-WIDGET` |
| mcpServers | 可选挂 `maestro mcp`；不支持就纯 CLI |
| 输入 | prompt 里写 `{{input}}` / `{{repository}}` / `{{upstream}}` 三行；核对依据文件从共享工作区按路径读 |

### 7.6 prompt（可直接粘贴到 `ui-sim-verify` 角色）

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

### 7.7 flow 示例

```yaml
appId: com.gree.salessystem.flutter.flutterPinModule
---
- launchApp:
    clearState: true
- tapOn:
    id: "project_card_expand"
- assertVisible: "订单信息"
- takeScreenshot: ac1-project-card-expanded
- tapOn:
    id: "project_checkbox"
- assertVisible: "已选"
- takeScreenshot: ac2-project-selected
```

appId 取自 `.ios/Runner.xcodeproj/project.pbxproj` 的 `PRODUCT_BUNDLE_IDENTIFIER`，与 `pubspec.yaml` 的 `iosBundleIdentifier` 一致，`CompileMode` 也是靠它判定独立单跑。

`project_card_expand` / `project_checkbox` 必须由 implement agent 在对应 widget 上加 `Semantics(identifier: ...)`；纯文字元素直接用 `assertVisible: "文案"` 即可。

### 7.8 分阶段落地（强烈建议按顺序）

| 阶段 | 做什么 | 产物 | 何时进下一阶段 |
|---|---|---|---|
| 0. 手工验证 | 本机 `make run-ios` 确认独立跑；本机 + Runner 各装一次 Maestro，按 7.4 跑通 `list-devices` 和一个带 `takeScreenshot` 的 flow | 一张截图 + JUNIT 报告 | 两端都成功，且确认 `make get` 后 `.ios` 自动生成 |
| 1. 半自动 | 工作流加一个 **script** 节点只跑 flow、截图落盘；`ui-verify-report.md` 由人工验收时看截图填 | 截图 + 人工结论 | 连续两次交付截图稳定、不再有环境问题 |
| 2. 全自动 | 换成 **agent** 节点，启用 7.6 prompt，agent 读图判定并可 REJECT 打回 | 自动判定报告 | — |

**阶段 0 没跑通之前不要改工作流**——这条比节点配置本身更重要（针对 `ui-sim-verify`）。

> 例外：`ac-coverage`（5.4）不依赖模拟器，不用等阶段 0，可以立即启用；它只比 requirement.md / diff / 测试报告，且两个模板共用同一个通用角色。

### 7.9 与规则的联动（别漏）

- 7.3.2 的 `Semantics(identifier: ...)` 要进 FLUTTER-WIDGET 规则，否则 implement agent 不知道要加，ui-sim-verify 必然失败。
- `ui-sim-verify` REJECT 打回 implement 时，要求 implement 在 `implementation.md` 补"重跑哪个 flow / 哪张截图"，避免打回后没有复核证据。
- 独立单跑入口（`initialRoute` → login）与混编宿主入口如果 UI 呈现不同，要在 `implementation.md` 写清"独立跑与宿主态的差异"，防止"独立跑对了、宿主里不对"的假阳性；涉及 FlutterBoost / 原生通道 / 登录态的交互不要放进 ui-sim-verify 的 AC，那些必须在混编宿主验。

---

## 8. 2026-12-07 变更：design 角色瘦身与范围收窄

第 1.2 / 4.1 节的规则绑定表是 12-04 的历史配置，**已被以下落库值取代**：

**4.1 解绑**（只动 rules，规则正文不变）：

| 角色 | 解绑 | 落库后 rules | version |
|---|---|---:|---:|
| `pin-design` | FLUTTER-ROUTE, COMMON-UI-COMPONENT, COMMON-DESIGN, FLUTTER-WIDGET, COMMON-CODE-QUALITY | 6 | 8 |
| `flt-design` | 同上 | 5 | 9 |
| `generic-frontend-delivery-design` | COMMON-UI-COMPONENT, COMMON-DESIGN, COMMON-CODE-QUALITY | 4 | 10 |
| `issue-fix-production-design` | COMMON-CODE-QUALITY | 2 | 7 |

`flt-design` / `pin-design` 实时库里**已有 `public-engineering`**，第 1.2 节"建议保留"的红线已被满足。

**4.3 prompt 收窄**（三个交付 LOOP 的 design 角色，在第 1.3 / 4.1 节的 prompt 模板中，"完成本节点约定的工作并交付产物。"之后插入）：

> 上游 clarify 产物若已定型（含根因、修复提交、目标与非目标），以该结论为既定前提：design.md 聚焦三项——验证修复在目标环境生效的方案、回归防护的最小改动、同类入口排查结论。不要重复根因定位与代码通读；上游未定型或证据不足时只补齐缺失部分并注明依据，不从头重建分析。

**动机**：12-04 卡死 run 的 requirement.md 已写明根因与修复提交 `3df3893f9`、并给出"只做验证+回归+同类排查"的定型结论，但 design 仍从头通读代码（120 轮）。这条把"上游结论优先"写进任务定义，而不靠禁令堆砌。

`issue-fix-production-design`（孤儿角色，四个 workflows 里没有对应 LOOP）未改 prompt。

完整 SQL、回滚、逐字段校验记录见 `~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/design-slim-2026-12-07/`。

---

## 9. 2026-12-07 变更：新增两个缺陷修复 LOOP（已落库）

基于内置 issue-fix-production 模板新建两条流水线（依据：平台 9 次 run 中 8 次为同一 bug 任务且全走交付 LOOP 全部失败，缺陷修复是 flutter-pin-module 当前唯一真实负载）：

### 9.1 通用缺陷修复 LOOP `issue-fix-production`

- 节点链：clarify → design → implement → review → test → accept(人工验收,rejectTo implement) → mr → deliver，**无 ac-coverage**（对 bug 无意义）
- 克隆 common-delivery 元数据，sandbox `generic-docker`
- 7 个 issue-fix-production-* 角色**重绑规则**（原全绑 `public-engineering-flutter-minimal` 属 demo 项目残留）：镜像 generic-frontend-delivery-{clarify,design,implement,review,test,mr,deliver} 的绑定；design 含 `COMMON-DESIGN-DELIVERABLE`（软预算自动生效）。落库版本 clarify v4 / design v8 / implement v4 / review v5 / test v4 / mr v3 / deliver v3。prompt 未动（其"缺陷根因、复现与回归"任务定义本就是缺陷导向）。

### 9.2 专用缺陷修复 LOOP `flutter-pin-issue-fix`

- 节点链：flutter-sdk-prep → clarify → design → implement → review → test → gate → accept → mr → deliver（sdk-prep/gate 节点与 macos-native 沙箱从 flutter-pin-delivery 克隆）
- 新建 7 个角色 `pin-issue-fix-*`（两个 LOOP 规则绑定不同，不与通用 LOOP 共用角色）：
  - prompt = issue-fix prompt + 领域声明"Flutter/Dart 项目 flutter-pin-module"；design 额外加"上游已定位根因则以其为前提，聚焦最小修复方案/影响面/回归验证计划，不重复根因定位与代码通读"（4.3 同款）
  - rules 镜像 pin 交付 LOOP 对应角色：design←pin-design(6)、implement←pin-implement(20)、review←pin-review(13)、test←pin-test(3)、clarify/mr/deliver←generic 对应(3/1/1)；projectId=flutter-pin-module
- 设计依据与决策记录见 `~/WorkBuddy/2026-11-27-14-21-51/loopforge-backup/pin-issue-fix-2026-12-07/`（含 generate.py、apply/rollback SQL、改前改后快照，回读逐字段 diff=NONE）

### 9.3 注意

- 通用 LOOP 的 issue-fix-production-* 角色 payload 里 `projectId` 仍为 `flutter-minimal`（历史残留，与 generic-frontend-delivery-* 一致，暂未动——projectId 不参与沙箱选择，沙箱由 workflow 的 sandboxProfileId 决定）
- 两个 LOOP 的首个真实 run 即首验；软预算（COMMON-DESIGN-DELIVERABLE 20 次工具调用）对两个 design 均生效
