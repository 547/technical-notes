# LoopForge 平台升级记录

## 2026-12-08：v0.4.3 → v0.4.5（codex 沙箱问题根治）

### 背景

review 节点用 codex executor 时报 `openpty: Operation not permitted`、approval policy 被拒、`unsupported call: apply_patch/shell`。查官方 GitHub 源码 `internal/runtime/provider_codex.go` 发现：新版在 macOS seatbelt 外层沙箱下会强制把 codex 切到 `danger-full-access`（codex 内层 sandbox 不能嵌套 seatbelt），并带 `-c approval_policy=never -c approvals_reviewer=auto_review --disable=hooks`。0.4.3 镜像没这套逻辑 → 升级到 0.4.5。

### 升级前状态

- 平台镜像：`ghcr.io/tencent/loopforge:0.4.3`，部署在 oracle `/opt/loopforge/app`（detached HEAD v0.4.3）
- `.env`：`LOOPFORGE_IMAGE=''`（无覆盖，compose pin 生效）、HTTP 8090、MySQL 33315、数据目录 `/opt/loopforge/data`
- 当前无活跃 run（最近 `run-1796630782416680565` 已于 12-08 09:20 failed）

### 执行步骤（官方流程，一条不多）

```bash
# 1. 备份（在 oracle 上）
cd /opt/loopforge
sudo docker exec loopforge-mysql-1 sh -c 'mysqldump -uroot -p$MYSQL_ROOT_PASSWORD --single-transaction --routines --triggers --default-character-set=utf8mb4 loopforge' > data/loopforge-before-045-20261208-022604.sql   # 524 MB
cp app/.env data/env-before-045-20261208-022604.bak
cp app/compose.yaml data/compose-before-045-20261208-022604.yaml

# 2. 切 tag + 拉镜像（官方升级流程）
cd /opt/loopforge/app
git fetch --tags
git checkout v0.4.5
LOOPFORGE_YES=1 ./start.sh pull
```

### 注意事项

- **不要手改 compose 的 image 行**：`compose.yaml` 由 tag 带来（v0.4.5 pin `ghcr.io/tencent/loopforge:0.4.5`），`./start.sh pull` 负责重建容器；也同步 `AGENTFLOW_ISOLATED_IMAGE`。
- `.env` 里 `LOOPFORGE_IMAGE` 若非空会覆盖 pin，升级时要同步改成对应版本；本机为 `''` 无需改。
- CHANGELOG 明确：v0.4.4 的 migrations 047–053 是 additive，**平台启动时自动应用**，外部 MySQL 才需手动 review。
- v0.4.4 的 breaking changes（local sandbox 移除、docker sandbox 内联 Dockerfile、migration 041）在 0.4.3 已消化过，本次不涉及。
- 官方建议同步更新 connected execution machines 到 Runner 0.13.3（新增改名/改默认工作区根能力）。**本次未升级 Runner**：本机 0.13.2 仍能连平台，0.13.3 只是可选能力，不是兼容必需；避免无谓运维动作。

### 升级后验证（2026-12-08 10:30）

- 容器：`ghcr.io/tencent/loopforge:0.4.5` healthy，MySQL 8.4 healthy
- 平台：`https://loopforge.wlab.de5.net/api/health` HTTP 200
- 数据：workflows 6 / agents 31 / rules 22 / runs 5，与升级前一致；`issue-fix-production`、`flutter-pin-issue-fix` 两条新 LOOP 均在
- 新表：knowledge_connectors / knowledge_connector_usage_counts / knowledge_document_usage_counts / knowledge_settings / knowledge_submissions / knowledge_usage_events / api_tokens 均已建
- 升级重建期间 Runner 有短暂 502/1006 断连（10:28），属容器重启预期现象
- codex 修复的**实跑验证**待下次用 review 节点验证

### 备份位置

- 数据库：`/opt/loopforge/data/loopforge-before-045-20261208-022604.sql`
- 配置：`/opt/loopforge/data/env-before-045-20261208-022604.bak`、`compose-before-045-20261208-022604.yaml`
- 回滚：git checkout v0.4.3 + `./start.sh pull`；如需恢复数据用上述 dump
