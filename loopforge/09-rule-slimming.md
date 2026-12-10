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
