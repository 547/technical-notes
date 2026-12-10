# 调度内核：亲和 / 粘性 / 锁定（2026-12-08，源码确证）

> 源码位置：容器内 `/app/.build/next/server/chunks/45121.js`（webpack 模块 342722=亲和算法、813497=前缀指纹、43118=priority profile）。提取方式见 `ops_and_debug_20261208.md`。

## 1. 一条请求的模型排序流水线

```
请求进入 combo
  → 预筛剔除不可用目标（如 glm-5.3 全账号冷却中、欠费 429）
  → task-route / 预设屏替换（若有）
  → prompt-cache 亲和重排（仅当启用且前缀指纹非空）
  → 会话粘性（sticky hit 把用过的模型提到队首；priority 策略有 stickinessRespectsDeclaredOrder 保护）
  → 按最终顺序尝试，成功即停（priority）；失败标 skip 换下一个
```

**关键认知**：日志 `Trying model 1/12: xxx` 的 `1/12` 是**重排后的尝试序号**。看到"配置第 12 位的模型出现在 1/12"不代表配置错，代表它被亲和/粘性搬到队首了。

## 2. prompt-cache 亲和算法 [源码]

打分函数（模块 342722）：

```js
// p(cacheKey, target, sessionId)
identity = target.connectionId ? `connection:${target.connectionId}` : `execution:${target.executionKey}`;
h = hash(`${cacheKey}\0${identity}`);
score = 0.75 * (h / 2^64)                                    // 75%：前缀指纹+连接ID 的稳定哈希
      + 0.25 * (target.authType === "oauth" ? oauthBonus(...) : 1);  // 25%：oauth 账号加成
```

- **纯确定性哈希**：没有上下文窗口、模型能力、历史成功率、延迟任何维度。目的是让同一对话前缀稳定落到同一连接以命中上游 prompt cache。
- "某个模型被选中"= 它的 connectionId 在该前缀指纹下哈希值恰好最大——掷骰子，不是能力评估。换会话（前缀变了）赢家会变。

### 前缀指纹提取（模块 813497）

```js
for (i = 0; i < messages.length; i++) {
  if (role === "system")                        prefixEnd = i;
  else if (role === "tool" || assistant带content数组) prefixEnd = i;
  else if (role === "assistant")                prefixEnd = i;
  else break;                                   // 第一条纯 user 消息即停
}
prefixHash = SHA256(messages[0..prefixEnd]);
if (!prefixHash || targets.length <= 1) return { applied: false };  // 不启用亲和
```

- **短请求（仅 1 条 user）**：循环第一步就 break → 指纹空 → 亲和不启用 → 按配置顺序。
- **长会话**：开头有 system/tools/assistant 历史 → 指纹非空 → 亲和激活 → 哈希重排。
- 这解释了"会话变长后行为变了"：不是系统判断长会话适合什么模型，而是长会话满足了亲和的启动条件。

### priority 策略的内置 profile [源码，模块 43118]

```js
{ promptCacheAffinityScope: "model",          // 按 baseModel 分组、组内哈希排序
  protectsFirstTargetFromAffinity: true,      // 亲和前进队首的模型保回队首（w5()）
  stickinessRespectsDeclaredOrder: true }     // 粘性不得违反声明顺序
```

注意：`promptCacheAffinityScope` 是策略内置属性，**UI 和 API 均不可配置**（不在 68 个设置项里）。唯一总开关是 `promptCacheAffinityEnabled`。

## 3. 粘性机制

| 设置 | 默认 | 语义 |
|---|---|---|
| `stickyRoundRobinLimit` | 3 | 粘住的模型间轮换上限（轮数） |
| `disableSessionStickiness` | false | true=彻底关会话粘性 |
| `sessionAffinityTtlMs` | 0 | **账号级**亲和：同一会话 N 秒内固定同一账号，0=禁用 |

粘性命中逻辑（`respectDeclaredOrder`）：把上次成功的模型搬到队首；但 `priority` 策略因 `stickinessRespectsDeclaredOrder:true` 会阻止粘性重排——然而**亲和发生在 sticky 之前**，priority 的保护挡不住亲和，只挡得住 sticky。

## 4. Model Lockout（模型锁定）——⚠️ 实测有效冷却远小于配置值（15:20 修正）

**UI 位置**：Settings → Resilience 页。**默认关闭**。

配置默认值（页面 state 初值）：

```js
{ enabled: false,
  errorCodes: [403, 404, 429, 502, 503, 504],
  baseCooldownMs: 120000,        // 2 分钟起步（范围 5s–10min）
  maxCooldownMs: 1800000,        // 30 分钟封顶（范围 5s–1h）
  maxBackoffSteps: 10,           // 0–20
  useExponentialBackoff: true }
```

### ⚠️ 实测语义与 UI 直觉不符（2026-12-08 15:20 源码+日志确证）

1. **baseCooldownMs 不是下限，是"无规则时的缺省"**。实际冷却取值优先级：**上游 Retry-After 提示 / provider 错误规则自带的冷却 > baseCooldownMs**；maxCooldownMs 只从上方钳制。实测 nvidia kimi 503 的锁只有 **3s**（日志 `Model-only lockout ... 503 server_error 3s (failureCount=1)`），配置的 120s 完全被绕过。无 UI 可改此下限。
2. **锁是进程内存态**（provider:connection:model 键的 Map），重启清空。
3. **成功衰减**：目标成功一次 → `failureCount` 减半，归零整条锁删除。**间歇性失败+穿插成功的模型永远锁不死**。
4. **升级条件苛刻**：指数升级需要失败落在升级窗口内**连续**发生；稀疏流量（间隔 > 锁寿命）每次都从 count=1 重来。实测 34 秒间隔的两次 503，failureCount 都是 1。
5. **探测请求故意绕过锁**（`"probe"!==T` 条件），Health 页的 modelLockoutSummary 显示的是这套内存态。

### 适用判断

- ✅ 高频连续失败（失败间隔 < 锁寿命）：升级机制正常工作，锁得住
- ❌ 偶发失败 + 稀疏流量 + 穿插成功（如 ~1 次/分钟的间歇 503）：锁 3 秒即过期，形同虚设
- 结论：**对"间歇性抽风"的免费池模型，Model Lockout 不是解药**——真正有效的是降低单次尝试成本（Request Queue max wait）或把它挪出组合

## 5. 故障隔离层级 [文档 omniroute.online/routing]

```
model ⊂ connection ⊂ provider
```
- **Provider circuit breaker**：provider 不健康时 combo 跳过它，直到 half-open 探测成功
- **Connection cooldown**：单连接/账户冷却（指数退避），兄弟连接继续服务；Settings → Resilience 的 connectionCooldown 区块
- **Model lockout**：锁定单个限流/不可用模型，同连接其他模型不受影响
- 熔断器默认值（env，`chunks/17291.js`）：
  - oauth：failureThreshold 10 / window 15min / providerCooldown 5min / maxBackoff ×8
  - apikey：threshold 15 / window 30min / cooldown 10min / maxBackoff ×4
  - local：threshold 2 / window 5min / cooldown 60s
  - env 名：`OMNIROUTE_PROVIDER_BREAKER_{OAUTH|API_KEY|LOCAL}_{FAILURE_THRESHOLD|FAILURE_WINDOW_MS|COOLDOWN_MS|...}`、`OMNIROUTE_CIRCUIT_BREAKER_*_RESET_MS`

## 6. 路由策略速查（13+ 种）[文档]

常用：`priority`（顺序首个可用）、`weighted`、`round-robin`、`p2c`（quota-aware）、`least-used`、`cost-optimized`、`context-relay`（长会话跨模型接力）、`lkgp`（上次已知可用优先）、`auto`（16 因子评分）。

**combo 超时语义**（Routing 页）：Target timeout = 单目标继承请求超时，调低只为更快 fallback；Combo timeout = 整组合墙钟预算（默认 10 分钟 hang-stop），必须 > Target timeout 否则故障转移没时间跑。
