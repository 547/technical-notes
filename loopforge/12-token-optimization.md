# Token 优化落地（对照 implementation-playbook）

> 依据：`loopforge-implementation-playbook.md` + `loopforge-token-optimization.md`（2026-12-10，基于 run-1796630782416680565 的 33 次执行 / ~25M token 分析）
> 2026-12-10 落库。playbook 写作时未对照 12-07~12-09 已落的规则，直接照搬会重新引入重复规则，本文记录逐条取舍。

## 1. playbook 逐条裁决

| playbook 条目 | 裁决 | 理由 |
|---|---|---|
| R1 `flutter-retry-recovery.md`（重试恢复，4 节点绑定） | **合并进 `COMMON-STATIC-GATE-RESPONSE`**（+2 条款） | 与 12-08 已落的 gate-report.md 机制重叠 ~80%：R1 的"先读 reason 作修复目标"="打回先读 gate-report.md"；"machine 过滤版"落实为 analyze-current.txt 格式注记；"重跑不重读全部上游产物"是真增量，作为第 4 条补入。未新建文件（bind implement/review/design/test 全节点注入，违背最小化注入原则） |
| R2 `pin-design-deliverable.md`（ARCHITECTURE.md 地图） | **合并进 `COMMON-DESIGN-DELIVERABLE`**（第 2 阶段插入地图条款） | 探索预算/清单调研已是既有内容；地图机制是真增量：地图存在按图读、未覆盖才读源码、回写增量≤10 行、首版≤300 行 |
| R3 `pin-implement-deliverable.md`（自检表） | **合并进 `COMMON-IMPLEMENT-DELIVERABLE`**（+顺序核对条款） | AC 映射表（AC 编号→验证方式）已是既有内容；notifyListeners 条款 FLUTTER-ARCH 已有三层分离约束；真增量仅"顺序类 AC 逐字核对期望顺序"（AC-03 打回根因） |
| R4 `pin-review-feedback.md`（反馈三要素） | **新增 `COMMON-REVIEW-FEEDBACK`**，绑 5 个 review 角色 | 真缺口：现有规则约束"读什么"，不约束"打回 reason 写什么"。三要素=涉事文件+问题事实+期望状态 |
| R5 `common-loop-review.md`（run 复盘） | **新增 `COMMON-LOOP-REVIEW`**，绑 3 deliver + 3 mr 角色 | 真缺口：复盘闭环（根因→建议规则文案→人工审核合入）。mr 也绑是因 mr 是"提交并推送"收尾节点、deliver 语义与它相邻（备份回滚方便，绑了再说） |
| C1 sdk/pub-cache 复用 | **无需做** | `flutter-sdk-prep` 脚本已内置"APFS 克隆已存在则复用"（工作区级），playbook 写作时未看到该脚本 |
| C2 反馈模板能力调研 | **无需做** | R1 合并条款（第 4 条）+ 12-08 gate-report.md 机制已覆盖"自动失败带因" |

## 2. 落库明细（16 处，全部回读校验通过）

规则更新 3 条（内容条款 +2/+1/+1）：

| 规则 | 长度变化 | 新条款 |
|---|---|---|
| `COMMON-STATIC-GATE-RESPONSE` | 726→748 | ①analyze-current.txt 标注 machine 格式、整读全量无必要 ②新增"4. 重跑：修复目标以最新 gate-report.md 为准，不重读全部上游产物；定向指引只读涉及文件" |
| `COMMON-DESIGN-DELIVERABLE` | 798→828 | 第 2 阶段：ARCHITECTURE.md 地图存在按图读、未覆盖才读源码+回写增量≤10 行、地图不存在随 design.md 建首版≤300 行 |
| `COMMON-IMPLEMENT-DELIVERABLE` | 648→660 | 第 4 阶段：顺序类 AC 交付前对照期望顺序逐字核对（AC-03 打回根因） |

规则新增 2 条（rules 表需 id/name/payload 三列 INSERT）：

- `COMMON-REVIEW-FEEDBACK`（436 字，priority 110）：打回 reason 三要素缺一不判；通过时写独立验证方式不照抄自检。
- `COMMON-LOOP-REVIEW`（366 字，priority 100）：delivery.md 末尾复盘小节（环节/次数/根因/建议规则文案/地图遗漏），只建议不直改规则，无重试写"一次过"防编造。

角色绑定 11 个（version+1）：

- review ×5 加 `COMMON-REVIEW-FEEDBACK`：flt-review v7、generic-frontend-delivery-review v8、issue-fix-production-review v7、pin-issue-fix-review v3、pin-review v6
- deliver ×3 + mr ×3 加 `COMMON-LOOP-REVIEW`：generic-frontend-delivery-deliver v6 / issue-fix-production-deliver v5 / pin-issue-fix-deliver v3；generic-frontend-delivery-mr v7 / issue-fix-production-mr v6 / pin-issue-fix-mr v4

## 3. 备份与回滚

- 目录：`loopforge-backup/token-opt-2026-12-10/`
  - `payloads/*.json`（26 个原版 payload，含 rules 4 + agents 22）
  - `apply.sql`（16 语句）、`apply-rules-fix.sql`（3 条规则内容补丁，见 §4 坑）
  - `rollback.sql`（26 语句，UPDATE 回原版 payload）
- 回滚：`base64 < rollback.sql | base64 -d | ssh oracle "… | sudo docker exec -i loopforge-mysql-1 sh -c 'mysql -uroot -p$MYSQL_ROOT_PASSWORD loopforge'"`

## 4. 踩坑

1. **生成脚本自覆盖**：第一版 apply.sql 的 3 条 UPDATE 内容是原版——生成脚本里先 `r['content']=c` 改内存，后面 UPDATE 循环又 `load()` 重读磁盘原版，替换被覆盖。自检（生成的 SQL 里必须含新条款字符串）才暴露。教训：**生成式 SQL 必须对"产物文件"做内容断言，不能只对内存对象**。
2. **Duplicate entry 误判**：apply.sql 第一次执行其实成功（EXIT=1 是管道 grep 的退出码被误读），重放才撞主键。判定落库状态永远以**回读校验**为准，不以执行输出为准。
3. agents 表无 version 列（version 在 payload JSON 里）、rules 表无 updatedAt 列——备份/校验脚本别按列名猜。

## 5. 下次 run 验收清单（playbook §6 保留）

- [ ] design 产出/更新 docs/ARCHITECTURE.md（≤300 行，无一次性信息）
- [ ] design.md 改动清单含精确文件路径 + AC 列
- [ ] implementation.md 自检表覆盖全部 AC；顺序类 AC 有逐字核对记录
- [ ] 自动 fail 重跑修复直接命中 gate-report.md 失败点（非重新探索）
- [ ] review 打回 reason 含三要素
- [ ] delivery.md 尾部有复盘小节
- [ ] 同规模需求 implement attempt ≤ 7（上次 14）

run 后人工 10 分钟循环（读复盘→固化值得合入的坑→扫地图 diff→复盘质量差回改模板）按 playbook §5 执行。
