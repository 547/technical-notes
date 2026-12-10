# OmniRoute 技术笔记索引

> 服务器：oracle（131.186.42.240），容器 `omniroute` v3.8.54，仪表盘 https://ai.wlab.de5.net
> 记录时间：2026-12-08。所有结论均经源码（容器内 chunk JS）或服务器实测确证，标注 [源码]/[实测]/[文档]。

## 文件导航

| 文件 | 内容 |
|---|---|
| `routing_internals_20261208.md` | 调度内核：prompt-cache 亲和算法（源码级）、粘性机制、priority 策略、Model Lockout、故障隔离层级 |
| `settings_map_20261208.md` | 设置项地图：每个关键开关在哪个 UI 页面 / 哪个 API / 存在哪张表，含当前值 |
| `ops_and_debug_20261208.md` | 运维手册：服务器布局、DB 直查、API 用法、容器内源码定位技巧、日志关键字 |
| `troubleshooting_20261208.md` | 踩坑案例集：504 卡死、temperature 400、白名单空、kb 模型不被调度等 |

## 十条最常用结论（速查）

1. **日志里 `Trying model N/M` 的 N 是运行时重排后的序号，不是配置顺序**——排查"为什么没走配置第 1 位"时别被它骗。
2. **prompt-cache 亲和是纯确定性哈希**（0.75×前缀指纹+connectionId 哈希 + 0.25×oauth 加成），不含任何"模型能力/成功率"评估。长会话（有稳定前缀）才激活；短请求指纹为空直接走配置顺序。
3. **"粘住的模型出错率太高就让位"** = Model Lockout（Settings → Resilience，默认关）：出错→锁 2 分钟起步、指数退避至 30 分钟封顶，锁定期间亲和跳过该模型，到期重试、恢复即回归亲和首选。
4. **`wire_api = "chat"` 在 Codex CLI v0.138+ 会直接启动崩溃**，别设；第三方模型的 `unsupported call` 是 Codex namespace 私有扩展所致，OmniRoute 无开关可解（v3.8.54）。
5. **OmniRoute 内置 110s fetch timeout 不可配置**（env/设置均无）。上游僵死要靠上游代理侧快速失败来救。
6. **kb 链路正确地址是 `http://172.17.0.1:8899/v1`**（docker0 网关）；`172.18.0.1` 是过时地址，出现它=配置没改干净。
7. **设置热生效**：UI 保存或 PATCH `/api/settings` 后立即生效，无需重启容器；直接改 sqlite 不可取（settings revision 校验会冲突）。
8. **A2A 端点**（`/a2a` + `/.well-known/agent.json`）开启时 agent card 无需认证即可公开读取（泄漏网关版本/能力），不用 A2A 协议对端时建议关（`a2aEnabled`）。
9. **容器内源码**：`/app/.build/next/server/chunks/*.js`（逻辑）+ `/app/.build/next/server/app/(dashboard)/dashboard/settings/<page>/page.js`（设置页 UI 与默认值），`docker exec omniroute node -e` 直接读。
10. **DB**：`/opt/stack/omniroute/data/storage.sqlite`，设置在 `key_value` 表 `namespace='settings'`；只读查询用 `file:...?mode=ro` URI 模式。
