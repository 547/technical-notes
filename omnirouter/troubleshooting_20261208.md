# 踩坑案例集（2026-12-07 ~ 12-08）

> 每个案例：现象 → 根因（证据）→ 修复 → 教训。kaggle-benchmarks-proxy 侧的修复细节见该仓库 git log 与其工作记录。

## 案例 1：kb/ 模型 504，故障转移要 3 分 40 秒

- **现象**：长会话走 `kb/anthropic/claude-sonnet-5@default`，504（`Fetch timeout after 110000ms`），且 `Retrying ... attempt 2/2` 后才切 model 2/8。
- **根因**：两层叠加——① 上游 mp-staging.kaggle.net 间歇僵死（30s 读超时），代理轮完 4 账号 ≈128s 才 502，拖过 OmniRoute 内置 110s fetch timeout；② OmniRoute 对超时**先同模型重试一次**才切下一个模型 → 最坏 2×110s。
- **修复**：代理侧快速失败——连续 2 个账号网络超时即返回 502（~60s），网关提前拿到错误立即切模型（commit 768638d）。
- **教训**：**OmniRoute 的 110s fetch timeout 无 env 可调**；网关侧调不了，就要让上游快速失败。超时≠失败，网关对超时的策略是保守重试，设计容错时要算"最坏总时长"。

## 案例 2：上下文摘要器 400 —— temperature deprecated

- **现象**：406ms 快速 400，无明确错误，`call_logs` artifact 里才有响应体：`invalid_request_error: temperature is deprecated for this model`。
- **根因**：OmniRoute 内部 context summarizer（30k 字符 prompt）带 temperature，而 claude-sonnet-5@default 已弃用该参数，上游从"忽略"升级成"报错"。
- **修复**：代理侧自动去参重试——检测 400+deprecated → 去 temperature/top_p 同账号重试 + 记住该模型后续预去参（commit a13be6c）。
- **教训**：**泛化 400 要去 call_logs artifact 看响应体**（`/opt/stack/omniroute/data/call_logs/YYYY-MM-DD/<ts>_<uuid>.json`）；上游模型会随版本收紧参数校验，网关侧老参数会突然炸。

## 案例 3：白名单空 → "模型不在白名单，可用："（空）

- **现象**：网关报 `模型 anthropic/claude-sonnet-5@default 不在白名单，可用：`（列表为空），一度每天复现。
- **根因链**：kaggle 代理 4 账号 token 过期（有效期实为 **2 小时**，复用时剩 21~47 分钟）→ **后台刷新线程死锁**（`threading.Lock` 不可重入：`ensure_token()` 持锁调 `refresh()`，`refresh()` 内再 `with self.lock` → 永久死锁，线程 09:04 后无声消失）→ `/v1/models` 探测无可用 token 且曾成功过 → 代码主动**清空白名单** → 网关全 400。
- **修复**（代理侧三连）：① 拆锁 `refresh_lock`/状态锁根治死锁（539854f，附回归测试，旧代码跑测试挂起 25s 被杀、新代码 2s 过）；② 粘性白名单：任何失败路径保留上次成功列表，绝不返回空；③ 探测时同步 `refresh_all()` 兜底线程死亡。
- **教训**：白名单空是**池鱼**，真凶是刷新线程死锁——修表象之前先问"上游为什么异常"。不可重入锁 + 持锁调含网络请求的函数 = 定时炸弹。token 有效期以刷新日志实测为准（README 里"10~20 分钟"是历史误判）。

## 案例 4：kb/gemini 24 小时 0 次调用，全部流量钉在 kimi/nemotron

- **现象**：implementation 组合（12 模型，priority）配置里 kb/gemini 排 2~4 位，但长会话日志只有 `1/12: nvidia/kimi-k3.1-pro`（503）→ `4/12: openrouter/nemotron`（200）循环；kb/gemini 连失败记录都没有（调度阶段就被跳过）。
- **排查排除项**：组合配置顺序正确、`model_pinned=0`、冷却表空、自适应评分表空——不是配置错、不是 pin、不是冷却。
- **根因**：prompt-cache 亲和（长会话前缀指纹非空 → 激活）+ kimi/nemotron 的 connectionId 在该前缀下哈希分最高（确定性 → 表现像"粘住"）+ 配置第 1 位 glm-5.3 欠费 429 长期冷却被预筛剔除。priority 的 `stickinessRespectsDeclaredOrder` 保护**挡不住亲和**（亲和发生在 sticky 之前）。
- **验证**：短探针（1 条消息）→ 日志 `Trying model 2/12: kb/google/gemini-3.6-flash` 200——证明 kb 链路和配置顺序都正常。
- **修复**：启用 Model Lockout（见 settings_map）——出错让位、恢复回归，缓存命中只在锁定窗口内牺牲。备选（未采用）：关 `promptCacheAffinityEnabled`（牺牲全部缓存命中）或删粘性锚点模型。
- **教训**：**"排前面的没被调用"要分两层看**——预筛剔除（glm 欠费）+ 亲和重排（哈希选中 kimi）。亲和是纯哈希不是能力评估；换会话赢家会变。`1/12` 序号会骗人。

## 案例 5：ProxyFetch ECONNREFUSED 172.18.0.1:8899

- **现象**：`Undici dispatcher failed ... ECONNREFUSED 172.18.0.1:8899`，每 5 分钟周期性出现。
- **根因**：OmniRoute provider_nodes 里 kaggle-benchmarks 节点 base_url 停留旧地址 `172.18.0.1:8899`（旧 edge 网关），代理只绑 `172.17.0.1:8899`（docker0）。
- **修复**：UI 改 `provider_nodes.base_url` 和连接 `provider_specific_data.baseUrl` 两处 → 热生效。另删除并存旧节点 `kaggle`（指向 kaggle-llm.wlab.ccwu.cc，密钥早失效）。
- **教训**：**172.17.0.1 = docker0 正解**；改 provider 地址要检查 `provider_nodes` 表 + 连接 JSON 两处；旧节点不删会持续每小时探测报 401 污染日志。

## 案例 6：Codex 接第三方模型的 unsupported call（未修，确认无解于网关侧）

- **现象**：`codex_core::tools::router` 报 `unsupported call: apply_patch/shell/update_plan/omniroute_web_search`、`approval policy is Never`、`MCP startup failed`、`failed to openpty`。
- **结论**：① Codex 用 Responses API `namespace` 私有扩展打包工具，规范外字段被 OmniRoute 丢弃 → `function_call` 丢 namespace → Codex 找不到工具；网关 v3.8.54 无兼容开关（68 项设置查遍、responsesTransformer.ts 确证不保真）。② `wire_api="chat"` 在 Codex v0.138+ **启动崩溃**，官方文档明说，别设。③ openpty/approval/MCP timeout 是宿主沙箱限制特征，非网关问题；且这些错误在本地 Codex `logs_2.sqlite` 零匹配——不是手动跑 codex 产生的。
- **教训**：模型本身没问题（Responses/Chat API 实测 200、function_call 正常）——先分清"环境噪音"和"真问题"再投入修复成本。

## 附：排查方法论沉淀

1. **先证伪再修复**：每层假设用数据打一遍（DB 状态、冷却表、pin 标志、探针请求），本轮三次推翻自己最初的判断（"没轮到"→"被跳过"→"哈希粘住"）。
2. **对照实验分离变量**：短请求 vs 长会话唯一变量是前缀指纹 → 一锤定音亲和是决定因素。
3. **网关行为存疑就读容器内源码**：chunk JS 虽压缩，字符串字面量足够定位；README/文档与实现不一致时以源码为准。
4. **错误细节在 artifact 里**：`call_logs` 的 JSON 文件存了完整请求/响应体，泛化状态码（400/502）必须看里面。

## 案例 7：Model Lockout 启用后 kimi 仍被反复尝试（2026-12-08 15:15）

- **现象**：启用 Model Lockout（base 120s/指数退避）后，kimi 503 依旧每 1~2 分钟被调度一次。
- **排查**：配置已落库（key_value 确认）；`call_logs.resilience_actions` 全 None；实时日志显示锁**有写入**：`Model-only lockout for nvidia:moonshotai/kimi-k3.1-pro — 503 server_error 3s (failureCount=1)` + `Skipping retry ... model lockout active`。
- **根因（两层）**：① 冷却取值优先级 = 上游提示/错误规则自带冷却 > baseCooldownMs（maxCooldownMs 只作上限钳制）→ 503 命中规则自带 **3s** 冷却，配置的 120s 被绕过；② failureCount 升级需要失败连续落在升级窗口内，实测 34s 间隔的失败 count 仍是 1（3s 锁早已过期），且穿插的 200 成功会**减半计数、归零删锁**（success-decay）。
- **连带发现（更重要）**：kimi 的 503 多数**不是上游错误**，是 OmniRoute 本地路由队列拒绝：`router policy class "default" queue max_wait_ms limit reached (current=15001, limit=15000)`——请求干等队列 15s 被拒（call_logs duration 15.3~15.7s 完全吻合）。恶性循环：亲和排 kimi 第一 → 排队 15s → 本地 503 → 锁 3s（过期）→ 下个请求重复，每次白损 15s。
- **教训**：**看 error_summary 分辨 503 是上游的还是本地队列拒的**（本地拒的耗时≈max_wait_ms）；Model Lockout 适合"高频连续失败"，对"间歇性+穿插成功"的免费池模型无效；单次尝试的真实成本 = 队列等待时间，先查 max_wait_ms 再谈故障转移速度。
- **补充定位（15:30 更新）**：报错里的 `limit=15000` 来自 **Settings→Resilience→"配额共享组合冷却等待"（comboCooldownWait）的"每次尝试的最大等待时间"**，不是同页"请求队列与速率"（requestQueue，原值 30000，API 密钥级排队限速，与该报错无关）。已改：comboCooldownWait maxWaitMs 15000→3000、budgetMs 60000→10000；requestQueue maxWaitMs 30000→3000（无害，保留）。验证方法：改后队列报错应显示 `limit=3000`。
- **24h 量化数据**（2026-12-08，call_logs 统计）：kimi-k3.1-pro 279 调用/170 错/134 次队列拒绝（单次均白等 16.2s，日累计约 36 分钟）；nemotron-3-ultra:free 376/157（错误率 42%，纯上游失败）；minimax-m3.1-flash 51/6（12%，可留）；glm-5.3 18/18（欠费 429）。结论：kimi、nemotron 移除，minimax 保留。
- **亲和与位置无关**：组合内模型顺序对长会话无效（亲和按哈希重排），想不让长会话落到某模型只能**移除**，"后移"没有意义。kimi 分布于 code-dev/req-freeze/solution-design/implementation/mr-submit（均末位）；nemotron 在 code-dev/solution-design/implementation/independent-review；test-verify 与 delivery-summary 干净。

## 案例 8：qwen "thinking-only 空回复" 与压缩功能排查（2026-12-08 15:58）

- **现象**：implementation 会话 14:37/15:01/15:16 三次异常——模型 thinking 里计划好工具调用但无 tool_use 产出，CLI 有时重试成功、有时直接退出（空交付）。怀疑"长上下文（284 行/1.16MB）+ 压缩退化"。
- **工件实查**：三笔全是 `xkiro/qwen/qwen3-coder-plus:free`。15:01（输入 53.7k tokens）：reasoning 7127 字符排好步骤、finish=stop、无 tool_calls、content 仅 107 字符；15:16 同模式；14:37 其实带了 tool_calls（另一问题）。同会话 25 轮中 6 轮输出伪 XML（`<value#...>`）工具调用文本。
- **压缩功能实查（结论：不需要调）**：8 个组合均挂 `default-caveman`（Standard Savings：session-dedup + lite，**无损**）；compression_analytics 近期记录几乎全部 `skip_reason=no_savings`（original==compressed，省 0 token）——压缩在失败请求上**根本没动手**，不是退化原因。配置存 `compression_combos` 表 + `compression_combo_assignments`（8 组合全关联）。
- **判定**：空回复 = qwen3-coder-plus:free 在长上下文下自身退化（思考了但忘了产出结构化工具调用），与压缩无关。无损压缩保持现状即可；**激进/有损压缩反而会加剧弱模型的工具调用退化**，别开。长上下文的真正抓手在客户端侧（会话 compaction）与模型质量，不在网关压缩。
- **处置**：qwen3-coder-plus:free 已移出 code-dev/implementation/test-verify；cf qwen2.5-coder-32b（仅 3 次历史调用，无坏数据）暂留观察。

## 案例 9：kb/gemini-3.6-flash thought_signature 400 风暴（2026-12-08 16:04）

- **现象**：`kb/google/gemini-3.6-flash` 持续 400：`Function call is missing a thought_signature in functionCall parts ... position 12`（随会话增长 position 变 105），CLI 每次重试都撞墙。
- **根因链**：① Gemini 3 要求历史中的 functionCall part 必须带 thought_signature；② OmniRoute 把签名藏在 tool_use 的 **id 字段**里跨格式走私（`call_xxx__mpthought__<签名>`，工件实查——后续案例 10 发现这其实是 Kaggle 自己的响应约定）；③ kb 链路的 OpenAI→Gemini 转换发生在 **Kaggle 网关侧**（kb 代理仅转发 `{base_uri}/openapi/chat/completions`），Kaggle 请求路径不解析该标记 → 签名回不去；④ 历史工具调用攒到 ~6 轮后必 400，且 **modelLockout.errorCodes 原本不含 400** → 不锁定、无限重试。
- **修复**：`modelLockout.errorCodes` 加入 **400**（PATCH /api/settings，现值 [400,403,404,429,502,503,504]，base 120s 指数退避）。日志验证：16:07:48 后 gemini-3.6-flash 被锁定跳过，直接落到 claude-sonnet-5。
- **边界**：签名丢失在 Kaggle 侧，网关层无法根治——每个冷却窗口的第一次尝试仍会白撞一次 400（约 1.5s）。嫌烦可把 kb gemini-3.6-flash 从工具密集组合移除。
- **经验**：Gemini 3 经"OpenAI 兼容中转"跑多轮工具对话时，thought signature 回传是结构性坑；凡是中间有 OpenAI 格式转换且转换方不处理签名的链路都会在长会话炸 400。errorCodes 记得覆盖 400。

## 关联：gemini-3.1-pro-preview 429（自有 key）

- `gemini/gemini-3.1-pro-preview`（用户自己的 Google API key）报配额超限 = Google 免费层速率限制（ai.dev/rate-limit 可查用量）。429 已在 lockout errorCodes，自动冷却+故障转移，无需处理。要根治得给 key 开计费或降低对该模型的依赖。

## 案例 10：thought_signature 根治实验——终局定论（2026-12-08 17:00 全通道穷尽）

**关键反转**：`__mpthought__` 不是 OmniRoute 的私有技巧，而是 **Kaggle 网关自己的约定**——流式响应实测它自己就把签名放进 tool_call id（`call_xxx__mpthought__<sig>`）。但它是**不对称设计**：响应路径放签名进 id，**请求路径完全不解析该标记**。

实验链（真实故障请求直连 kb 代理重放，绕开 OmniRoute 压缩管道——压缩 tool-compress 会改写请求产生误导性"通用 400"，直连才能得到干净结论）：
1. **完整 id 原样回传仍失败**：直连重放（无压缩、549 字符完整标记 id）→ 400 missing at position 2（ToolSearch）→ 请求路径不解析 id 标记，实锤。
2. **extra_content.google.thought_signature 被忽略**：Google 官方 OpenAI 兼容层的标准通道（GoModel/Codex #7586 文档确认）。attached=70（47 个自有真实签名 + 23 个借用签名）仍报同样 missing → Kaggle 转换器不理。
3. **官方哨兵 skip_thought_signature_validator 无法送达**：Google 文档的官方豁免机制（"从不带签名的模型迁移历史"场景）。字面量/base64 两种编码 × id/extra_content 两个通道全试，全部 400。社区方案（Roo-Code #10743、LiteLLM、Antigravity-Manager）注入哨兵之所以有效，是因为它们直连**原生 Gemini API 或 Google 官方 OpenAI 兼容端点**，不经过 Kaggle。
4. **剥离 thinking 无效**：校验与 thinking 配置无关——当前轮次（最后一条真实用户消息之后）的所有 functionCall 一律要求签名。nothink 变体实测仍 400。
5. **Kaggle 无原生 Gemini 端点**：baseUri 下 /v1beta、/models 全 404，无法绕开转换器。
6. **比"混合会话"更糟**：纯 Gemini 历史同样失败（直连重放就是纯 kb 会话历史）。**当前轮次含任何 functionCall 的 CLI 工具会话，kb Gemini 3 系必然 400**；只有新会话首轮/无工具调用能活。

**定论**：瓶颈 100% 在 Kaggle 的 OpenAI 兼容转换器（签名有去无回的设计缺陷），kb 代理与 OmniRoute 两侧均无解。

**已落地**：kb 代理 `fix_thought_signatures` 改为**纯透传**（所有转换被证无用，剥 id 反而销毁未来兼容性），commit **f23d529** 推送 GitHub。短期止血 = Model Lockout 覆盖 400（已做，每次亲和选中 gemini 白撞一次 ~1s 后锁定 120s）。

## 案例 11：kb 其他模型排查（2026-12-08 17:05 全模型 2 轮工具往返实测）

| 模型 | 结果 |
|---|---|
| anthropic/claude-sonnet-5@default | ✅ 正常（Claude 不校验外来签名，混合会话安全方向） |
| google/gemini-3.6-flash、3.5-flash-lite、3.1-flash-lite-preview、3-flash-preview | 单轮 200，多轮工具+当前轮校验见案例 10 |
| openai/gpt-oss-120b | ✅ 正常 |
| openai/gpt-5.4-nano-2026-03-17 | ❌ **400: Function tools with reasoning_effort are not supported**（要求 /v1/responses 端点）→ CLI thinking+工具场景必死，code-dev/implementation 里的它等于死重 |

**组合分布**（kb gemini 在全部 8 个组合都有；gpt-5.4-nano 在 code-dev、implementation）：**已全部移除**（2026-12-08 17:15，含 gpt-5.4-nano），复查 clean。用户问"纯 Gemini 组合是否可用"——不可用：直连重放本身就是纯 kb Gemini 历史照样 400，瓶颈与混合无关；且纯 Gemini 组合在工具会话 400 后无故障转移目标，Lockout 全锁后直接 500。移除后 kb 池仅剩 claude-sonnet-5（6 个组合）与 gpt-oss-120b（未被任何组合引用）可用；code-dev 与 test-verify 不含 kb claude。

