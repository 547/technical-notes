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
