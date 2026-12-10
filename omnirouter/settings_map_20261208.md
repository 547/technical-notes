# 设置项地图（2026-12-08，v3.8.54 实测）

> 服务器共 68 个设置项，存 `key_value` 表 `namespace='settings'`。UI 保存 = PATCH `/api/settings`，热生效。**别直接改 sqlite**（settings revision 校验会冲突）。

## 路由相关（Settings → Routing 页）

| UI 文案 | 设置键 | 默认 | 语义 / 备注 |
|---|---|---|---|
| **提示缓存局部路由**（Prompt-cache locality routing） | `promptCacheAffinityEnabled` | **true** | 长会话哈希亲和总开关。关掉=恢复严格配置顺序，代价：长对话缓存命中下降 |
| 禁用会话粘性（Disable session stickiness） | `disableSessionStickiness` | false | true=彻底关粘性 |
| Affinity TTL (seconds) | `sessionAffinityTtlMs` | 0 | **账号级**亲和秒数，0=禁用（当前为 0） |
| stickyRoundRobinLimit | `stickyRoundRobinLimit` | 3 | 粘住的模型间轮换上限 |
| 默认策略 / 重试 / 嵌套深度 | `comboDefaults`（另存 `/api/settings/combo-defaults`） | priority / 1 / 3 | Routing 页 Save 同时打两个 PATCH |
| 组合超时 | comboTimeoutMs | 空=10min hang-stop | 必须大于单目标超时 |

> `promptCacheAffinityScope` 在 priority profile 里写死（"model"），**无任何 UI/API 可改**。

## 弹性相关（Settings → Resilience 页）

页面板块（`/api/resilience` GET/PATCH，各区块独立保存）：

| 板块 | 说明 | 服务器当前值（2026-12-08） |
|---|---|---|
| **Model Lockout（模型锁定）** | 出配置错误码→锁模型，指数退避；亲和跳过锁定模型 | **已启用**：`{enabled:true, errorCodes:[403,404,429,502,503,504], baseCooldownMs:120000, maxCooldownMs:1800000, maxBackoffSteps:10, useExponentialBackoff:true}` |
| waitForCooldown | 全连接冷却时等待最早到期重试 | `{maxRetries:3, maxRetryWaitSec:30}` |
| **comboCooldownWait（配额共享组合冷却等待）** | 配额共享组合目标额度耗尽时，排队等短时额度冷却并重发（而非立即 429）。**日志 `queue max_wait_ms limit reached (limit=15000)` 的 limit 就是这里的 maxWaitMs** | **已调（2026-12-08）**：`{maxWaitMs:3000, maxAttempts:3, budgetMs:10000}`（原 15000/3/60000） |
| connectionCooldown | 连接级冷却（指数退避） | 默认 |
| providerBreaker | provider 熔断器 | 默认（oauth 阈值10/15min窗/5min冷却；apikey 15/30min/10min） |
| **requestQueue（请求队列与速率）** | API 密钥级排队限速（每分钟请求数/最小间隔/并发），**与上面的队列报错无关** | **已调**：`{maxWaitMs:3000, ...}`（原 30000） |
| quotaShareConcurrencyLimit / providerCooldown / tokenRefreshBreaker / credentialHealthCheck | 配额并发、provider 冷却、token 刷新熔断、凭据健康检查 | 默认 |

> env 层还有熔断细调：`OMNIROUTE_PROVIDER_BREAKER_{OAUTH|API_KEY|LOCAL}_*`（见 routing_internals 第 5 节）。

## 端点相关

| 设置键 | 默认 | 说明 |
|---|---|---|
| `a2aEnabled` | false | A2A Agent-to-Agent 端点（`/a2a` JSON-RPC + `/.well-known/agent.json`）。开启时 agent card **无需认证**公开可读（泄漏名称/版本/能力），card 内 url 字段还写死 `0.0.0.0:20128`。无 A2A 对端建议关 |
| `mcpEnabled` | false | MCP 端点 |

## 其他值得知道的

- `responsesPreviousResponseIdMode = "auto"`：Responses API 的 previous_response_id 兼容开关（与 Codex 工具 namespace 问题无关）。
- `modelLockout` 的 schema 校验：baseCooldownMs 5s–10min、maxCooldownMs 5s–1h 且 ≥ base、maxBackoffSteps 0–20、errorCodes 0–20 个。
- 68 项里**没有** namespace / tool-flatten / codex-compat 开关——Codex `unsupported call` 问题在网关侧无解（详见 troubleshooting）。

## 查当前值的三个途径

1. UI 对应页面（Routing / Resilience / General…）
2. `GET /api/settings`（需登录 cookie）
3. 服务器只读 DB：
   ```bash
   ssh oracle "sudo -n python3 -c \"
   import sqlite3
   con=sqlite3.connect('file:/opt/stack/omniroute/data/storage.sqlite?mode=ro',uri=True)
   for k,v in con.execute(\\\"select key,value from key_value where namespace='settings' order by key\\\"):
       print(k,'=',str(v)[:200])
   \""
   ```
