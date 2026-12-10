# 运维手册：服务器布局 / DB / API / 调试技巧（2026-12-08，实测）

## 1. 服务器布局

- 主机：oracle（131.186.42.240，SSH alias `oracle`），域名 https://ai.wlab.de5.net
- 容器：`omniroute`（v3.8.54），compose 目录 `/opt/stack/omniroute/`（docker-compose.yml + .env + data/）
- DB：`/opt/stack/omniroute/data/storage.sqlite`（WAL 模式）
  - `key_value`：`namespace='settings'` 存全部设置；其他 namespace 存模型目录缓存等
  - `provider_nodes` / `provider_connections`：provider 节点与连接（`base_url`、`proxy_enabled`、`provider_specific_data` JSON 含加密字段 `enc:`）
  - `call_logs`：调用日志（artifact 在 `/opt/stack/omniroute/data/call_logs/YYYY-MM-DD/*.json`，含请求/响应体、error_summary）
  - `usage_history` / `audit_log` / combo 表
- 备份目录：`/opt/stack/omniroute/data/backups/`

**当前 kb 链路**：provider `kaggle-benchmarks` → `http://172.17.0.1:8899/v1`（docker0 网关上的自建代理，仓库 `~/Documents/work/codes/projects/kaggle-benchmarks-proxy`，部署脚本 `deploy/pull.sh` 走服务器端 GitHub HTTPS 拉取）。`172.18.0.1` 是过时地址。

## 2. 登录与 API

```bash
# 登录取 cookie（密码在 .env 的 OMNIROUTE_INITIAL_PASSWORD / SETUP_PASSWORD，
# 但用户可能已改，两者都不对就只能用户自己登录）
curl -c /tmp/ck -X POST https://ai.wlab.de5.net/api/auth/login \
  -H 'Content-Type: application/json' -d '{"password":"..."}'

# 常用 API（带 -b /tmp/ck）
GET  /api/settings              # 全部设置
PATCH /api/settings             # 部分更新 {"key": value}（热生效）
PATCH /api/settings/combo-defaults
GET/PATCH /api/resilience       # 弹性设置（各区块独立保存）
GET/POST/PUT /api/combos        # PUT /api/combos/<id> 要**完整对象**
GET  /api/openapi/spec          # OpenAPI 规范（查端点用）
```

combo 的 model entry 结构：`{"id","kind":"model","model","providerId","weight"}`，**组合内模型 id 重复会出问题**。

## 3. DB 只读查询模板

```bash
ssh oracle "sudo -n python3 -c \"
import sqlite3
con=sqlite3.connect('file:/opt/stack/omniroute/data/storage.sqlite?mode=ro',uri=True)
cur=con.cursor()
# 表清单
print([r[0] for r in cur.execute(\\\"select name from sqlite_master where type='table'\\\")])
# 全部设置
for k,v in cur.execute(\\\"select key,value from key_value where namespace='settings'\\\"): print(k,str(v)[:200])
\""
```

注意：改库必须先 `docker stop omniroute`（WAL 下直接写有风险），改完 start；**设置类变更不要走这条路**（revision 冲突）。

## 4. 容器内源码定位（网关行为查证的杀手锏）

```bash
# 逻辑 chunk
sudo docker exec omniroute node -e "
const fs=require('fs'),D='/app/.build/next/server/chunks/';
for(const f of fs.readdirSync(D)){
  if(!f.endsWith('.js'))continue;
  let s;try{s=fs.readFileSync(D+f,'utf8')}catch(e){continue}
  const i=s.indexOf('要搜的关键字');
  if(i>=0){console.log(f,i); console.log(s.slice(Math.max(0,i-1500),i+1500)); break;}
}"

# 设置页（UI 文案、默认值、保存走哪个 API）
/app/.build/next/server/app/(dashboard)/dashboard/settings/<page>/page.js
# settings 页面列表：resilience / routing / cache / feature-flags / advanced / general / ...
```

技巧：chunk 是压缩过的 webpack 输出，变量名是 `a/b/c`，靠**字符串字面量**（日志文案、设置键名、profile 属性）定位；i18n 文案在单独 chunk（如 22453.js），搜 `"<settingKey>Label":"..."` 可得 UI 显示名。

## 5. 日志与调度观测

```bash
sudo docker logs omniroute --since 40m 2>&1 | grep -E 'Trying model|skip|cooldown|affinity'
```

关键字段：
- `Trying model N/M: <model>` — **N 是重排后序号**（见 routing_internals 第 1 节）
- `Prompt-cache affinity applied` — 亲和生效标记
- `marking for skip on remaining targets` — 单请求内失败跳过
- `all N active accounts cooling down for model X` — provider 级冷却
- `Prompt compressed (stacked): ...` — 上下文压缩
- `Combo context limit: 200000 (source=target)` — 组合上下文上限

配置真伪的**对照实验**：用全新会话（1 条短消息）发探针请求——短请求指纹为空、亲和/粘性都不生效，走纯配置顺序。和长会话行为对比即可定位"是调度问题还是链路问题"。

## 6. 已知边界（别浪费时间找）

- 110s fetch timeout：内置默认，**无 env 无设置可调**
- Codex `unsupported call: apply_patch/shell/update_plan`：Responses API `namespace` 私有扩展被网关按规范丢弃所致，v3.8.54 无开关；`wire_api="chat"` 在 Codex v0.138+ 会启动崩溃（官方 CODEX-CLI-CONFIGURATION.md 明说）
- `promptCacheAffinityScope`：priority profile 内置，不可配置
- 自动组合引擎（strategy:"auto"）的 routerStrategy（rules/cost/latency/sla-aware/lkgp）是另一套体系，与手动 combo 的 13 策略并存

## 7. 网络注意事项

- 本地↔oracle 的国际链路会间歇抖动（TCP 22 握手通但 SSH 会话超时、HTTPS 000，约 15 分钟自愈）。重试策略：短间隔多试、长命令放后台循环重试、scp 成功后 ssh 命令分开执行
- 服务器自身访问 GitHub 正常（ubuntu 用户 `~/.git-credentials` 有 HTTPS token，root 无 SSH key）——**部署优先让服务器自己拉**，别从本地上传
