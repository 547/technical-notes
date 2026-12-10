# Mac + cloudflared 多端口隧道 + launchd 常驻 配置留档

> 适用场景：本地服务（开发/自托管）通过 Cloudflare 隧道暴露到固定公网域名，Mac 重启或进程被杀后自动恢复。
> 本文基于 2026-08-10 在 momo 的 Mac mini（Apple Silicon, macOS 26.4.1）上的真实配置整理。

---

## 一、当前已落地状态

| 项 | 值 |
|---|---|
| cloudflared 版本 | 2026.7.3（Homebrew 安装） |
| 隧道名 / ID | `my-tunnel` / `58960ddb-a163-4e4f-a7ba-86831cd0dd8f` |
| 域名 | `54715471.xyz`（NameSilo 注册，2032-08-12 到期；NS 已在 Cloudflare） |
| codebuddy 子域 | `codebuddy.54715471.xyz` → 本地 `localhost:50000`(2026-08-11 由 59395 改为 50000) |
| jenkins 子域 | `jenkins.54715471.xyz` → 本地 `localhost:8080` |
| 常驻方式 | launchd（用户级，免 sudo），开机自启 + 进程保活 |
| 公网保护 | 未加 Cloudflare Access（两服务自身有登录密码，按需可补） |

**访问效果**
- `https://jenkins.54715471.xyz` → 正常进入 Jenkins 登录页 ✅
- `https://codebuddy.54715471.xyz` → 页面能进，但内部「连接失败」（见已知问题）

---

## 二、架构

```
公网用户
   │  https
   ▼
Cloudflare 边缘（DNS: codebuddy/jenkins.54715471.xyz → 隧道）
   │  QUIC/HTTP2 加密隧道
   ▼
本机 cloudflared (launchd 托管, 读 config.yml)
   │  按 hostname 分流 (ingress)
   ├─► http://localhost:50000   (codebuddy)
   └─► http://localhost:8080    (jenkins, brew jenkins-lts)
```

---

## 二-B、cloudflared tunnel 工作原理（核心概念）

**一句话**：cloudflared 在本地跑个常驻进程，主动和 Cloudflare 边缘维持一条「出站」长连接；公网流量经 Cloudflare 顺着这条连接反向「喂」给本地服务，从而让没有公网 IP 的内网服务也能被外网访问，且**不用开任何入站端口、不用路由器端口映射**。

### 解决什么问题
机器在 NAT 后（家里/公司局域网），外网直接访问不到。传统方案：找运营商要公网 IP、路由器做端口转发、或自己搭 frp/ngrok 中转。tunnel 的思路是**内网机器主动「拨号」出去连 Cloudflare 边缘，反向借这条已建立的连接把流量引回来**。

### 连接建立与数据流（结合本机配置）
```
   手机(公网)              Cloudflare 边缘              Mac(内网)
      │                       │                           │
  HTTPS 请求                 │                     ① cloudflared 启动
  codebuddy.54715471.xyz     │                     主动「出站」连 CF 边缘
      │ ────────────────►    │                     (默认 quic/UDP 443)
      │                       │ ◄──── 持久连接 ──────────│
      │                       │                     ② CF 收到请求,沿这条
      │                       │                     已有连接「塞」给本地
      │                       │ ───────────────────► │
      │                       │                     ③ localhost:50000 (codebuddy)
      │ ◄────────────────    │ ◄─────────────────── │  响应原路返回
```

关键点：**连接是内网机器发起的（outbound），不是外网打进来的**。防火墙/NAT 完全不用动——只要 Mac 能正常上外网（连 443），隧道就通。这比端口转发安全：机器上没有对公网开放的监听端口。

### 一次请求的完整路径
1. 手机访问 `https://codebuddy.54715471.xyz`
2. DNS 把该域名 CNAME 到隧道（`route dns` 那条记录），请求落到 Cloudflare 边缘
3. Cloudflare 认出属于 `my-tunnel`，沿已建立的持久连接推给本地 `cloudflared`
4. `cloudflared` 按 `config.yml` ingress 分流：`codebuddy.54715471.xyz` → `http://localhost:50000`，转发给 codebuddy
5. 响应原路经 Cloudflare 回手机

### 两层协议（这是本机踩坑的两个独立维度，别混）
- **传输层协议（quic / http2）**：tunnel ↔ Cloudflare 边缘之间的那层连接。默认 quic（UDP 443），昨天被运营商掐了才短暂切过 http2（第十二节）。
- **SSL 加密模式（Flexible / Full）**：Cloudflare 边缘 ↔ 源站之间。codebuddy 输入框问题就是必须设 `Full`（边缘到源走 HTTPS，隧道回源本质即 HTTPS；设 Flexible 会明文冲突导致 WS 失败，第八节）。

### Named tunnel vs Quick tunnel
- **Named（本机用的）**：隧道有固定 ID + 域名 CNAME 持久绑定，`config.yml` 管 ingress，适合长期固定服务，需 `cert.pem` 鉴权。
- **Quick（`--url http://...`）**：临时随机域名、用完即弃，不用登录，适合临时演示。

### 一个直观类比：公司总机 + 内部分机
把整套机制想成一家公司的电话系统：
- **Cloudflare 边缘** = 公司**对外总机号**（唯一公开的号码，对应 DNS 把域名解析到 Cloudflare 而非你家）。
- **你的 Mac 本地服务（localhost:50000 / :8080）** = 公司各部门的**内部分机**，藏在内部、不对外公开号码。
- **子域名（codebuddy.54715471.xyz / jenkins.…）** = 外线打进来时报的**分机号**，总机据此转接。
- **关键在「拉内线」这一步**：不是总机凭空喊得到分机，而是**家里（Mac）预先主动拨出去，在总机（Cloudflare）和自己之间拉了一根专属内线、还一直没挂**（就是那条持久 quic 连接）。外线进来找 codebuddy，总机顺着这根现成的线把话递进来。
- 正因如此：你**不用开路由器端口**（家里没对外号码）、**不需要公网 IP**（NAT 后也能通，因为是你先拨出去的）、**防火墙不用动**（全是出站流量）。

---

## 三、关键文件清单

| 文件 | 作用 |
|---|---|
| `~/.cloudflared/config.yml` | 隧道 ingress 规则（子域→本地端口映射） |
| `~/.cloudflared/cert.pem` | Cloudflare 账号授权凭证（已登录过，勿删） |
| `~/.cloudflared/58960ddb-....json` | 隧道 credentials 文件 |
| `~/Library/LaunchAgents/com.cloudflare.cloudflared.plist` | launchd 自启任务定义 |

---

## 四、config.yml 内容（实际生效）

```yaml
tunnel: 58960ddb-a163-4e4f-a7ba-86831cd0dd8f
credentials-file: /Users/momo/.cloudflared/58960ddb-a163-4e4f-a7ba-86831cd0dd8f.json
# 注意：未显式设 protocol，默认 quic 自动协商（2026-08-20 已证伪「http2 破坏 codebuddy WS」，见第十五节，故无需钉 http2）

ingress:
  - hostname: codebuddy.54715471.xyz
    service: http://127.0.0.1:50000
  - hostname: jenkins.54715471.xyz
    service: http://127.0.0.1:8080
  - service: http_status:404
```

> ⚠️ 最后一条 `http_status:404` 是兜底规则，**必须放最后**，否则匹配顺序会出问题。
> 🔴 **关于 `protocol`（2026-08-20 修正）**：
> - 当前 config.yml **不写 `protocol`**，走默认 quic 自动协商（稳定且 codebuddy 正常）。
> - 2026-08-11/19 曾记「强制 `http2` 破坏 codebuddy 输入框」——**该结论已被 2026-08-20 实锤证伪**：http2 下 SPA 内切换输入框正常，丢失是 codebuddy WebUI 前端 bug（整页刷新+URL 去参时不恢复 WS），与协议无关。详见第十五节。
> - 根因是**免费代理线路 UDP/7844(QUIC) 出口不稳**；治本 = 让隧道在代理运行时也走本机直连（代理加 cloudflared 直连规则，见 15.5），而非钉 http2。http2 仅作「直连 CF 全死」时的临时应急，且不再牺牲 codebuddy。

---

## 五、launchd 自启 plist（实际生效）

### 5.1 cloudflared 隧道

路径：`~/Library/LaunchAgents/com.cloudflare.cloudflared.plist`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.cloudflare.cloudflared</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/local/bin/cloudflared</string>
        <string>--config</string>
        <string>/Users/momo/.cloudflared/config.yml</string>
        <string>tunnel</string>
        <string>run</string>
        <string>my-tunnel</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/tmp/cloudflared-launchd.out.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/cloudflared-launchd.err.log</string>
    <key>WorkingDirectory</key>
    <string>/Users/momo</string>
</dict>
</plist>
```

> 🔴 **踩坑记录**：`--config` 是全局参数，必须放在 `tunnel` 子命令**之前**。
> 写成 `tunnel run --config ...` 会导致 cloudflared 解析失败、打印 help 后退出的假死。
> 正确顺序：`cloudflared --config <file> tunnel run <name>`。

### 5.2 codebuddy 服务（端口 50000，2026-08-11 加入开机自启）

路径：`~/Library/LaunchAgents/com.codebuddy.server.plist`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.codebuddy.server</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/local/bin/node</string>
        <string>/usr/local/lib/node_modules/@tencent-ai/codebuddy-code/bin/codebuddy</string>
        <string>--serve</string>
        <string>--host</string>
        <string>127.0.0.1</string>
        <string>--port</string>
        <string>50000</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>WorkingDirectory</key>
    <string>/Users/momo</string>
    <key>StandardOutPath</key>
    <string>/tmp/codebuddy-launchd.out.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/codebuddy-launchd.err.log</string>
</dict>
</plist>
```

> 🔴 **踩坑记录（codebuddy）**：launchd 环境**没有 PATH**，`codebuddy` 是 `#!/usr/bin/env node` 脚本，直接填 `/usr/local/bin/codebuddy` 会因 `env: node: No such file or directory` 启动失败。
> 修法：ProgramArguments 第一项写**绝对路径的 node**（`/usr/local/bin/node`，v22.22.2），第二项写 codebuddy 真实脚本绝对路径 `/usr/local/lib/node_modules/@tencent-ai/codebuddy-code/bin/codebuddy`，**不要依赖 `env node`**。
> 本地起法（手动无托管时）：`codebuddy --serve --host 127.0.0.1 --port 50000`

---

## 六、从零复现步骤（换机器/重装参考）

### 1. 安装 cloudflared
```bash
brew install cloudflared
cloudflared --version
```

### 2. 登录 Cloudflare（授权域名所在账号）
```bash
cloudflared tunnel login
# 浏览器弹出，勾选 54715471.xyz 这个 zone 授权
```

### 3. 建隧道
```bash
cloudflared tunnel create my-tunnel
# 记下输出的 tunnel-id
```

### 4. 写 config.yml（见第四节）

### 5. 把子域名指向隧道（Cloudflare 自动加 CNAME）
```bash
# codebuddy 本地起法（手动，无 launchd 托管）：codebuddy --serve --host 127.0.0.1 --port 50000
#   监听 127.0.0.1:50000；隧道 config.yml 里 codebuddy.54715471.xyz → localhost:50000
cloudflared tunnel route dns my-tunnel codebuddy.54715471.xyz
cloudflared tunnel route dns my-tunnel jenkins.54715471.xyz
```

### 6. 配 launchd 自启（见第五节），然后：
```bash
launchctl load ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
```

### 7. 验证
```bash
curl -sI https://jenkins.54715471.xyz   # 应返回 HTTP 头
curl -sI https://codebuddy.54715471.xyz
```

### 8. ⚠️ Cloudflare SSL 加密模式必须设 Full（否则 codebuddy WebSocket 失败）
- 后台 `SSL/TLS` → 加密模式设为 **`Full`**（不要 Flexible）。隧道回源是 HTTPS，Flexible 会让 Cloudflare→源站走明文，导致 codebuddy 页面内 WebSocket「连接失败」（HTTP 页面能进，但实时通道建不起来）。
- 此设置对 `54715471.xyz` 已做；**eu.org（`wangqi5471.eu.org`）审核通过后同样要设 Full**，否则会复现同样问题。

---

## 七、日常运维命令

```bash
# 看隧道是否在跑
launchctl list | grep cloudflared
pgrep -fl "bin/cloudflared --config"

# 看连接日志
tail -f /tmp/cloudflared-launchd.out.log

# 停掉（launchd 会因为 KeepAlive 立刻拉起，所以这只是临时重启用）
launchctl unload ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist

# 重新加载（改了 config.yml 后）
launchctl unload ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
launchctl load   ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist

# 临时后台跑（不用 launchd，调试用）
nohup cloudflared tunnel run my-tunnel > /tmp/cloudflared-my-tunnel.log 2>&1 &
```

---

## 八、已知问题（已解决）

### ✅ codebuddy 进页面后「连接失败」→ 已解决
- **现象（原）**：`https://codebuddy.54715471.xyz` 能打开登录页并进入，但应用内提示连接失败、重试无效。
- **根因（实锤，2026-08-10 用户解决）**：Cloudflare 该域名的 **SSL/TLS 加密模式** 不是 `Full`。隧道回源是 HTTPS，若加密模式为 `Flexible`（Cloudflare→源站走明文 HTTP），源站返回的安全头/TLS 协商与前端 WS 升级冲突，导致 WebSocket 连接建立失败；HTTP 普通页面仍能通（所以能进页面）。
- **解决**：Cloudflare 后台 → 该域名（或 zone 级）`SSL/TLS` → 加密模式设为 **`Full`**（需 Cloudflare 与源站均用 TLS，与隧道回源匹配）。改完 codebuddy 页面内 WebSocket 立刻恢复正常，「连接失败」消失。
- **对比验证**：Jenkins 同样走隧道但正常，是因为 Jenkins 回源对加密模式不敏感；codebuddy 的实时 WS 通道对加密模式敏感，必须 `Full`。
- **结论**：隧道本身 + config.yml 无需改动，问题在 Cloudflare 边缘的加密模式配置，不在客户端。

---

## 九、可选的加固（未做，按需）

- **加 Cloudflare Access 登录保护**：Zero Trust 台 `one.dash.cloudflare.com` → 访问控制 → 应用程序 → 添加 Self-hosted 应用，Policy 设 `Allow + 你的邮箱`。适合服务自身无密码时。
- **系统级自启**：若要多用户/开机早于登录，可放 `/Library/LaunchDaemons/`（需 sudo）。当前用户级已满足需求。

---

## 十二、故障排查：隧道离线（QUIC 被掐 → 改用 http2）

> 实战时间：2026-08-11。现象：昨天配通正常，今早发现 Cloudflare 后台 tunnel 显示离线。

### 12.1 现象
- Cloudflare 后台 tunnel 状态 = `Offline` / 离线
- 公网访问返回 `HTTP 530`（边缘连不上隧道）
- 进程其实活着（`pgrep` 能看到），launchd 不拉起（KeepAlive 只管进程死活，不管连接健康）
- 日志狂刷：`timeout: no recent network activity` / `control stream encountered a failure`

### 12.2 根因
- cloudflared 默认优先 **QUIC（UDP 443）**。本机出口网络（运营商/跨境出口/防火墙）**会中途掐断或限速 QUIC 数据流**，握手成功但传输 timeout。
- 关键证据：手动前台跑时 CONNECTIVITY PRE-CHECKS 显示 `UDP Connectivity PASS`，但随后仍 `Failed to dial ... timeout`。说明底层 UDP 通、但 QUIC 长连接被掐。
- **为什么昨天正常今天坏**：同一配置、同一 Mac，QUIC 在 8/10 17:01 还通，10:26 就被掐。是中间网络策略中途变了脸（运营商对 QUIC 的间歇性管控），不是配置问题。

### 12.3 修法（已固化到 config.yml）
在 `config.yml` 顶部加一行，强制 http2：
```yaml
protocol: http2
```
然后重载：
```bash
launchctl unload ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
launchctl load   ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
```
恢复标志：日志出现 `SUMMARY: Environment is healthy. cloudflared will use 'http2' as primary protocol.`，公网回到 `HTTP/2 403`（服务活着）。

> ⚠️ **重要副作用（2026-08-11 实测）**：`protocol: http2` 会让 **codebuddy 的 Web UI 没输入框**！
> - codebuddy Web UI 的 composer（输入框）由前端 `WebSocket`（路径 `/ws?token=...`）驱动。
> - 本地 `http://127.0.0.1:50000` 直连一直正常（走 HTTP，不经隧道）。
> - 但经 cloudflared 隧道时，若隧道传输用 **http2**，手机端 WS 握手/连接异常 → 输入框不渲染（历史会话能看、无输入框）。
> - **验证**：去掉 `protocol: http2`（回到默认 quic 协商）+ 手机清缓存重进 → 输入框恢复。
> - 所以 `protocol: http2` 只作为 QUIC 被掐时的**临时应急**，稳定后务必去掉；且一旦用了 http2，手机端需**清浏览器缓存**才能恢复 WS。
> - 当前 config.yml 已将 `protocol: http2` 移除（回到默认 quic），codebuddy 端口为 `50000`。

### 12.4 临时手动重启（网络抖动卡死时）
若隧道卡在重试循环、launchd 不拉起，手动强制重启：
```bash
launchctl unload ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
pkill -9 -f "bin/cloudflared --config"
launchctl load   ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
```

### 12.5 一键诊断命令
```bash
# 进程在不在
pgrep -fl "bin/cloudflared --config"
# 实时日志看是 QUIC 还是连接问题
tail -f /tmp/cloudflared-launchd.err.log | grep -iE "ERR|protocol|Registered|healthy"
# 公网通不通
curl -sI https://jenkins.54715471.xyz | head -1
# 期望：HTTP/2 403（正常） 或 HTTP/2 530（隧道离线）
```

### 12.6 后续隐患
- 若某天 http2 也偶发离线，可能是更上层网络抽风。可考虑加连通性监测脚本配合 launchd 自动重启（暂未做，按需再加）。
- eu.org 申请的 `wangqi5471.eu.org` 审核通过、且确认出口稳定后，可照第十一节扩展更多子域。

### 12.7 codebuddy Web UI 无输入框排查记录（⭐ 已闭环）
**现象**：手机经隧道开 `codebuddy.54715471.xyz` 能看历史、但无输入框（历史页/新对话页都没有）；Mac 本机 `127.0.0.1:50000` 却有输入框。

**排除项（踩坑，别再走）**：
- ❌ 不是 launchd 不传 QClaw `QCLAW_*` 环境变量（实测 env 全在、`/api/v1/auth/status` 返回 `authenticated:true`）。
- ❌ 不是缺 `?password=`（带密码也照样无输入框；且没密码根本进不去）。
- ❌ 不是端口（59395 / 50000 经隧道都没框；本地都有；最终定用 50000）。
- ❌ 不是历史页 vs 新对话页 UI 差异。

**真因（2026-08-11 实测闭环）**：隧道 `protocol: http2` 破坏了 codebuddy 前端 `/ws` WebSocket。去掉 `protocol: http2`（恢复默认 quic 协商）+ 手机**清空浏览器缓存**重进 → 输入框恢复。

**定位关键事实**：同一服务，本地直连有框、隧道无框 → 差异只在网络路径（隧道）；昨天隧道有框、今天无框 → 期间只改过 `protocol: http2`。二分法直接锁定。

**修法**：`config.yml` 删掉 `protocol: http2` 那一行，重载隧道。手机端务必清缓存。

**一句话**：codebuddy 经 cloudflared 隧道时，`protocol` 别设 http2，否则 WS 起不来、Web UI 没输入框；要设也只能临时应急，且手机需清缓存。

---

## 十三、2026-08-19 实战：换代理导致隧道 1033（与 12 节根因不同，务必区分）

> 实战时间：2026-08-19。本次 tunnel 报 `1033` / 后台离线 / 公网 `530`，排查后根因与 2026-08-11 的「运营商掐 QUIC」**完全不同**，特此单列，避免下次又套错药方。

### 13.1 现象
- 公网 `jenkins.54715471.xyz` / `codebuddy.54715471.xyz` 返回 `1033`（Cloudflare 连不上隧道）。
- 隧道进程活着，但日志 `SUMMARY: Environment has critical failures` + `UDP Connectivity QUIC failed` + `TCP Connectivity HTTP/2 blocked or unreachable` + `hard_fail=true`。
- 期间用户**来回切了几次本地代理（7890）**，切完隧道就崩；**注意：并非每次都能自动恢复**——实测两次都是切回代理后隧道仍卡死（一整晚未恢复 / 切回后仍未活），最终靠 `launchctl unload/load` 手动重载才恢复（详见 13.8）。

### 13.2 真因（实锤，和 12 节不是一回事）
- **不是「cloudflared 必须走代理才能连」，也不是单纯「切代理导致 1033」**（后者是被误导的结论，见 13.9 勘误）。
- **真因（2026-08-19 13:45 实测校正）**：本机到 Cloudflare 边缘的 **UDP/QUIC 出向路径本身就不稳定**（与是否切代理无关）。cloudflared 默认走 QUIC(UDP)，UDP 出向被丢弃/抖动 → 4 条连接同时 `Failed to dial quic: timeout` → 1033。
- **佐证**：`nc -z 198.41.x.x 443`（TCP）能通，但 QUIC dial 超时；之前强制 `http2`(TCP) 能连上；用户 13:45 切 cron 时**未切换代理**仍 1033。这其实与 12 节 2026-08-11「运营商掐 QUIC」的诊断一致——根因是 UDP 出向质量问题，不是代理切换。
- **恢复方式（重要更正）**：cloudflared 被掐后会**无限重试**，**但不保证自动恢复**。「切回代理」只让本机直连 CF 的路径恢复，cloudflared 能否活，取决于它**某次重试的瞬间**直连恰好可用。实测：用户昨天切代理后隧道卡到今早未恢复、刚切代理后也未自活，两次都是手动 `launchctl unload/load` 重载后才 `Registered protocol=quic`、隧道复活（`jenkins`/`codebuddy` 双双 `200`）。全程**没有加任何 proxy、没有强制 http2**——重载只是给了它一次「踩中网络已恢复时机」的干净重连，并非修了网络。

### 13.3 本次排查得到的 3 条硬事实（之前笔记没写，补上）
1. **cloudflared 不读系统代理设置。** 系统代理明明开着 `127.0.0.1:7890`，但 cloudflared 进程环境里没有 `HTTP_PROXY`，普通 `curl`（走系统代理）访问 CF 也超时——说明它**根本不走系统代理**。想让它走代理，只能靠 `config.yml` 里的 `proxy:` 或 plist 的 `HTTP_PROXY` 环境变量，**在代理 GUI 里加多少规则都没用**。
2. **cloudflared 自建隧道连的是 `region*.v2.argotunnel.com` 这种动态域名 + 漂移 IP 池**，不是 `jenkins.54715471.xyz`。它自己会挑可达的边缘节点。实测：部分 CF 边缘 IP 直连通（如 `198.41.200.193`、`162.159.x.x`），部分超时（如 `198.41.200.47`）——所以「直连」是脆弱的，靠它自己挑漏网之鱼。
3. **hosts 里加 Cloudflare IP 对隧道无效。** GitHub 加 IP 能救活，是因为 GitHub 是单域名定点访问；cloudflared 连的是动态 IP 池、且会自选举点 + IP 随时漂移，hosts 静态写死反而帮倒忙。**别在 hosts 上浪费力气治 1033。**

### 13.4 当前落地 config（2026-08-19 最终状态）
- `~/.cloudflared/config.yml`：**不写 `protocol`（默认 quic 自动协商）+ 不写 `proxy`（走直连）**。
- 当前隧道确认 `protocol=quic`；按 12.7 的验证，codebuddy 输入框应正常（用户此前在 quic 下确认过有输入框）。
- 全部备份已清理：`~/.cloudflared/` 仅剩 `config.yml` + `cert.pem` + 凭证 json；`LaunchAgents` 仅剩原 `com.cloudflare.cloudflared.plist`（之前误加的 `com.cloudflare.tunnel.mytunnel` 早已删，会话中产生的 `.bak*` / `.WORKING_*` 备份也均已删除）。
- **自动化看门狗已建**：脚本 `/Users/momo/Documents/work/codes/cloudflared-tunnel/cloudflared-watchdog.sh`，cron 每 5 分钟端到端健康探测，连续 3 次失败自动 `launchctl unload/load` 重载（带 600s 冷却防重载循环）。详见第十四周。

### 13.5 决策树（两版配置的取舍）
- **平时（推荐）**：`自动协商 quic + 直连` → 保 codebuddy 输入框。代价：切代理瞬间隧道会抖，直连 CF 全死时会 1033。
- **真被墙 / 直连 CF 全死时**：临时在 config 加 `proxy: http://127.0.0.1:7890` + `protocol: http2`，重载隧道 → 走代理出网，隧道必活（Jenkins 必通），**但 codebuddy 输入框会消失**（WS 被 http2 破坏，见 12.7）。这是「保连通 vs 保 codebuddy」的取舍，不是 bug。

### 13.6 一键应急（直连全死时切代理版）
```bash
# 1) 在 config.yml 顶部加两行（救活后记得删掉，恢复 13.4 状态）
#    protocol: http2
#    proxy: http://127.0.0.1:7890
# 2) 重载
launchctl unload ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
launchctl load   ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
```

### 13.7 与 12 节的关系（一句话区分）
- **12 节（2026-08-11）**：QUIC 被运营商/出口掐 → 临时 `http2` 救活 → 代价是 codebuddy 输入框消失。
- **13 节（2026-08-19）**：换本地代理破坏直连 CF 路径 → **不保证自愈**，需手动 `launchctl unload/load` 强制重连 → 用默认 quic，输入框正常。
- 两者都是「隧道离线」，但**根因、治法、对 codebuddy 的影响都不一样**，排障时先分清是哪种，再下药。

### 13.8 cloudflared 被掐后「能否自愈」的真相（2026-08-19 实测结论，纠正"切回就自愈"的误判）
- **机制**：cloudflared 与 CF 之间是持久 QUIC 长连接。切代理会重排本机路由/网关/utun 接口并瞬断，把这条长连接掐断。进程会进入 `Failed to dial ... timeout` → `Retrying connection in up to Xs` 的**无限重试循环**，但它能否连上，**完全取决于重试那一刻本机直连 CF 隧道边缘 IP 是否通**。
- **误区：以为"切回代理 = 隧道自愈"**。错。切回代理只是让直连路径恢复，但 cloudflared 的重试节奏是它内部节奏，**不一定踩在你网络恢复的那个点上**。如果它重试期间路径一直不通，就会卡死很久——**实测用户昨夜切代理后卡到今早都没恢复**，证明它不是自动自愈的。
- **实操结论**：遇到切代理后 1033，**不要干等它自己重试**。直接手动重载，给它一次干净的、撞上网络已恢复时机的重连：
```bash
launchctl unload ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
launchctl load   ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
```
- **验证健康的真正标准**：不要看 `curl https://cloudflare.com` 通不通（`cloudflare.com` 是 `104.16.x` 的 CDN IP，与隧道边缘 `198.41.x` 不是同一段）。应以 `nc -z -w 3 198.41.200.193 443` 这类**隧道边缘 IP** 直连是否通、以及日志中是否出现 `Registered tunnel connection ... protocol=quic` 为准。两者都 OK 才算真活。
- **一句话**：切代理会断 cloudflared 的裸直连长连接；它重试但不自愈，靠手动 reload 强制重连最稳；「现在 ping 通 CF」不能反推「隧道已恢复」（路径恢复有滞后，可能差几小时）。

---

## 十、快速结论

这套配置已实现：固定域名 + 多端口分流 + Mac 重启/进程崩溃自动恢复。隧道已恢复默认 `quic` 协商（**未**固化 `protocol: http2`——http2 会破坏 codebuddy 的 WebSocket 输入框，见第十二节，仅在 QUIC 被掐时临时应急）。

另见第十三节（2026-08-19）：本次 `1033` 实为「换代理破坏直连 Cloudflare」而非 QUIC 被掐，切回代理即自愈，**勿与 12 节混淆**；cloudflared 不读系统代理、hosts 加 IP 对隧道无效等硬事实也记在该节。codebuddy 也已加入开机自启 (`com.codebuddy.server`, 端口 50000, KeepAlive 生效)，其页面无输入框问题已通过去掉 `protocol: http2` + 手机清缓存解决（见第十二节）。所有已知问题均已闭环，Jenkins 完全正常。

---

## 十一、免费域名申请（eu.org）—— 2026-08-10~11 实战记录

> 目的：给隧道加永久免费、可改 NS 到 Cloudflare 的固定域名（可不限量申请，一个账号多个域名）。
> 结论：已申请两个 eu.org 域名，均待审核：
> - `wangqi5471.eu.org` —— 工单 `20260811024453-arf-36049`
> - `wq5471.eu.org` —— 工单 `20260811075537-arf-57056`（NS 预校验已过，已入库）

### 11.1 哪些「免费域名」能接 Cloudflare 隧道

命名隧道（`cloudflared tunnel`）要求域名的 **NS 必须能改到 Cloudflare**。因此：

| 域名来源 | 能否改 NS 到 Cloudflare | 结论 |
|---|---|---|
| eu.org（真实二级域） | ✅ | 推荐，永久免费 |
| us.kg / lu.kg / 各种 .kg | ❌（NS 锁定在 website.org） | 不能接隧道 |
| duckdns / no-ip 等动态 DNS | ❌ | 只能玩快速隧道 |
| Freenom .tk/.ml/.ga/.cf/.gq | ❌（已停发/不可靠） | 别用 |

### 11.2 踩坑：website.org（lu.kg）是坑

- 在 `https://website.org/` 随便选了个 `547.lu.kg`，实测 NS 被锁死在 `ns1.website.org.`，**改不了 NS**，无法接 Cloudflare 隧道。
- `nic.kg` / `us.kg` 注册入口现已失效（打开跳 `website.org/404`），不可靠，别耗时间。
- **结论：website.org / lu.kg 这类只能当玩具页，不能用于隧道。**

### 11.3 eu.org 申请流程（实际可用）

**Step 1：注册账号**
- 打开 `https://nic.eu.org/`，点 **Register**
- ⚠️ 表单的 **Name 字段是「登录用户名」，不是真实姓名**，只接受 ASCII（小写字母+数字）
- 填中文 `王琦` 会报 `Enter a valid value.` → 改成 `wangqi` 即可

**Step 2：申请域名（Request a domain / New domain）**
- **Complete domain name** 字段填**完整域名**（前缀+后缀），如 `wangqi5471.eu.org`
- 系统先查重：返回 `Domain not found` = 「没人占用 = 可用」✅（不是报错）；返回已存在才是真被占
- `momo` / `wangqi` 这类短词已被占，需用组合（`wangqi5471`、`wq5471`、`momo-home` 等）
- **一个账号可不限量申请多个 eu.org 域名**（官方无硬性上限，志愿者公益项目）。当前实例：同一账号已挂 `wangqi5471.eu.org` 与 `wq5471.eu.org` 两个，互不影响

**Step 3：填 Nameservers（关键）**
- 表单要 Cloudflare 的两条 NS，**IP 栏留空**（Cloudflare 的 NS 在 `cloudflare.com` 下，是外部域名，不需要 glue 记录）
- 提交前必须先在 Cloudflare 后台 **Add a Site 添加 `wangqi5471.eu.org`**（以及第二个域名 `wq5471.eu.org`），分别拿到那两条 NS
- 本例填的是 `isaac.ns.cloudflare.com` / `lindsey.ns.cloudflare.com`（注意：与 `54715471.xyz` 复用同一对 NS 主机名是正常现象，前提是新 zone 已建；多个 eu.org 域名各自是独立 zone，但可用同一对 NS 主机名）

**Step 4：提交与检查**
- 点 Submit 后系统自动跑 NS/SOA 检查：连 Cloudflare 两条 NS，SOA、NS 记录均 `ok`，无报错
- 最后输出：
  ```
  No error, storing for validation...
  Saved as request 20260811024453-arf-36049
  Done
  ```
- **工单号 `20260811024453-arf-36049`（`wangqi5471.eu.org`）记好备查**
- 第二个域名 `wq5471.eu.org` 的提交输出：
  ```
  Checking SOA records for WQ5471.EU.ORG
  SOA from ISAAC.NS.CLOUDFLARE.COM ... serial 2411913422 ... ok
  Checking NS records for WQ5471.EU.ORG
  NS from ... ok
  No error, storing for validation...
  Saved as request 20260811075537-arf-57056
  Done
  ```
  （Cloudflare 侧已建好 `wq5471.eu.org` zone，否则 NS 不会返回 SOA → 这是 zone 已建好的信号）

**Step 5：等审核**
- eu.org 是志愿者运营，审核 **几天到两三周**，留意注册邮箱
- 审核期间**不要改 NS、不要删 Cloudflare 里的 `wangqi5471.eu.org` / `wq5471.eu.org` 站点**（保持 SOA/NS 可查，否则审核失败）

### 11.4 审核通过后的落地步骤（备着）

1. 邮箱收到批准通知，回 Cloudflare 确认 `wangqi5471.eu.org` / `wq5471.eu.org` 状态变 `Active`
2. 绑定子域到隧道（两个域名各自配）：
   ```bash
   # wangqi5471.eu.org
   cloudflared tunnel route dns my-tunnel codebuddy.wangqi5471.eu.org
   cloudflared tunnel route dns my-tunnel jenkins.wangqi5471.eu.org
   # wq5471.eu.org
   cloudflared tunnel route dns my-tunnel codebuddy.wq5471.eu.org
   cloudflared tunnel route dns my-tunnel jenkins.wq5471.eu.org
   ```
3. 在 `~/.cloudflared/config.yml` 的 `ingress` 加对应条目（以 wq5471 为例）：
   ```yaml
   - hostname: codebuddy.wq5471.eu.org
     service: http://localhost:50000
   - hostname: jenkins.wq5471.eu.org
     service: http://localhost:8080
   ```
4. 改完重载 launchd：
   ```bash
   launchctl unload ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
   launchctl load   ~/Library/LaunchAgents/com.cloudflare.cloudflared.plist
   ```

### 11.5 一句话总结

免费域名要接隧道 → 认准 **eu.org**（NS 可改到 Cloudflare）；website.org/lu.kg/us.kg 这类 NS 锁死的都是坑。申请时 Name 填 ASCII 用户名、域名填完整、NS 填 Cloudflare 两条且 IP 留空、提交后只等审核。

---

## 十四、自动化看门狗（2026-08-19，隧道卡死自动重载）

### 14.1 动机
- 13.8 已确认：cloudflared 被切代理打断后只无限重试、**不保证自愈**（用户两次都是手动 reload 才活）。
- 目标：用 cron 定时做端到端健康检查，隧道真挂了就自动 `launchctl unload/load` 重载，免去手动操作。

### 14.2 落地文件
- 脚本：`/Users/momo/Documents/work/codes/cloudflared-tunnel/cloudflared-watchdog.sh`
- cron：`*/5 * * * * /Users/momo/Documents/work/codes/cloudflared-tunnel/cloudflared-watchdog.sh >> /tmp/cloudflared-watchdog.log 2>&1`
- 状态：`/tmp/cloudflared-watchdog.state`（失败计数 + 上次重载时间）；日志：`/tmp/cloudflared-watchdog.log`

### 14.3 判定逻辑（v2，修正了 502 漏判）
- Cloudflare 在隧道故障时返回码不稳定（实测混用 `1033/530/503/502`），单靠 HTTP 码无法区分「隧道断」vs「本地服务挂」。
- **修正**：同时探测本地源站端口（Jenkins 8080）作权威判据：
  - 公网 `200/403/404` → 隧道通畅，reset。
  - 公网不通 + 本地 8080 **在** → 隧道故障，计失败（应重载）。
  - 公网不通 + 本地 8080 **不在** → 本地服务挂，只告警不重载。
- 连续失败 ≥ 3 次 且 距上次重载 > 600s → 重载（冷却防重载循环）。

### 14.4 部署过程中的两个坑（踩过，记下来）
1. **最初用软链** `/usr/local/bin/cloudflared-watchdog.sh -> 文件夹内脚本`，用户要求去掉软链、直接 cron 用文件夹绝对路径。已改：`/usr/local/bin` 下的软链已删，cron 行改为 `/Users/momo/Documents/work/codes/cloudflared-tunnel/cloudflared-watchdog.sh`。
2. **v1 把 502 当成本地服务挂**（不重载）→ 真实故障中 Cloudflare 返回 502 时漏判，隧道在 Retry 循环里没被自动救。v2 改用「本地 8080 探测」修正，已在真实故障环境验证：公网 530/502 + 本地 8080 在 → 正确判隧道故障 → 连续 3 次触发真实重载。

### 14.5 已知边界（看门狗管不了）
- 若直连 CF 路径整体不稳定（切代理后部分边缘 IP 持续超时），重载后仍 `Failed to dial` 重试——脚本能「触发重载」，但网络层恢复需等直连活 IP 回来，脚本无法加速。
- 若直连 CF **全死**（被墙），重载无效，需临时切代理版（config 加 `protocol: http2` + `proxy: http://127.0.0.1:7890` 后重载，见 13.6；代价：codebuddy 输入框消失）。

### 14.6 watchdog 激进化（2026-08-19 后续）
- 实测反复 1033/530，手动重载太烦。把阈值从 `FAIL_THRESHOLD=3` 降到 `2`、冷却 `COOLDOWN=600` 降到 `300`：故障后最坏 ~10 分钟内自动救（2 次失败 × 5min 间隔）。
- 仍保留冷却，避免重载循环（重载本身会让连接短暂抖动）。

### 14.7 根因深挖（2026-08-19 反复 1033 时排查）
- **版本不是问题**：`cloudflared 2026.7.3 (built 2026-07-22)` 已是最新。
- **真因（校正后）**：本机 **UDP/QUIC 出向路径本身不稳定**，与是否切代理无关（用户 13:45 改 cron 时未切代理仍 1033）。cloudflared 默认 QUIC(UDP)，UDP 出向被丢/抖 → 长连接被频繁 reset。日志特征：连接不断 `Registered` 又 `Unregistered` 重建（非某条永久死）。`connIndex=0` 重试次数远超其他（798 vs 各 240），是主要卡死源。
- **注意**：早期曾误判为「切代理导致 1033」，已被 13.45 实测否定（见 13.9 勘误）。
- **可调旋钮极少**：官方刻意把选路自动化。`tunnel run` 顶层只有 `--retries`(默认5)、`--grace-period`(默认30s)、`--no-autoupdate` 等，都不解决 UDP 抖动。
- **根治手段（均有代价，未实施）**：
  1. 锁死 `protocol: http2`（TCP 稳，抗抖）→ 代价：codebuddy WebSocket 输入框消失（见 12.7）。
  2. 双实例冗余：一直连 + 一代理（`proxy:` 不同），切代理时总有一个活 → 真高可用，但配置复杂（见 16 节 LB 思路）。
- **当前结论**：watchdog 兜底足够，根因层面靠「切代理后等 UDP 路径稳定 + 自动重载」维持。

### 13.9 勘误：撤回「切代理导致 1033」的错误归因（2026-08-19 13:59 校正）
- **原错误结论（13.1/13.2/14.7 早期版本）**：认为是「切换本地代理（7890）打断了 cloudflared 直连 CF 的路径」导致 1033。
- **否定证据（2026-08-19 13:45 实测）**：用户在 13:45 仅让我改 crontab（替换 network-fix 路径 + 卸载 orbstack/teamviewer/hoptodesk 的 privhelper），**全程未切换代理**，但那一刻隧道已经在 `Failed to dial quic: timeout` Retry 循环里（4 条 QUIC 连接同时超时）。
- **正确根因**：本机 **UDP/QUIC 出向到 Cloudflare 本身不稳定**（与 12 节 2026-08-11「运营商掐 QUIC」诊断一致）。TCP 出向正常（`nc -z 198.41.x.x 443` 通），但默认 QUIC(UDP) dial 超时 → 间歇 1033。
- **「切代理」是干扰项**：它只是碰巧与部分 1033 时间相近，并非因果。cloudflared 不读系统代理（进程无 HTTP_PROXY），让 cloudflared 走代理只能靠 config `proxy:` 或 plist 环境变量（见 13.3）。
- **影响**：13.2、14.7 早期表述已据本节能正。请勿再据「切代理」下结论。

### 13.10 二次勘误：排除「代理/TUN 导致 1033」（2026-08-19 14:07 实测）
- **用户补充**：一直都用 7890 这个本地端口，所谓"换代理"是换了 **7890 后面接的远程代理服务商/节点**，不是改端口。换之前稳、换之后开始 1033。
- **实测逐项排除（已验证，非猜测）**：
  1. cloudflared 进程**无 HTTP_PROXY**（不读系统代理） → 它走系统默认路由直连，碰都不碰 7890。
  2. 默认路由 `default ... en1`（物理网卡）→ **不在任何 utun 上**。
  3. **TUN 实际未开**：mihomo 当前生效配置 `work/config.yaml` 里 `tun: enable: false`（另两个 profile 的 `enable: true` 未生效）。`utun0` 流量 `in:0 out:0`、`netstat` 无到 CF 198.41/162.159 段的 utun 路由 → TUN 没接管。
  4. **DNS 劫持未生效**：mihomo DNS `enhanced-mode: fake-ip`(198.18.0.1/16)，但 `scutil --dns` 显示系统 nameserver 仍是 `223.6.6.6/114.114.114.114`（公共 DNS），cloudflared 解析 CF 走公共 DNS，不经 mihomo。
  5. **cloudflared 的 UDP 套接字全部绑 `*:*`、出向走 en1 物理直连**（172.28.52.x），无任一 socket 指向 127.0.0.1:7890。
- **客户端澄清**：用户一直用 Clash Party(mihomo)，所谓「换代理」= 在 Clash Party 内切换远程节点/订阅，客户端软件未变。
- **结论（铁证闭环）**：cloudflared 的 UDP/QUIC 出向走 en1 物理直连，与 7890 后面接哪个节点/服务商、是否开 TUN、DNS 劫持**都无关**（5 条硬证据）。「换节点→1033」是**时间相关，非因果**——同期本机 UDP 出境质量变差（与 12 节 2026-08-11「运营商掐 QUIC」吻合）。不要再往代理方向排查。
- **对排障的影响**：不要让 cloudflared 走代理来「治」1033（它本就不走代理）；真正根治只能 (a) 锁 `protocol: http2` 走 TCP 443（稳，代价 codebuddy WS 消失），或 (b) 等本机 UDP 出境恢复。watchdog 兜底应对间歇 1033。

---

## 十五、2026-08-19 晚 ~ 08-20 再排查：根因收窄 + 证伪「http2 破坏 codebuddy」+ 日常两全方案（⭐ 重要修正）

> 实战时间：2026-08-19 晚 ~ 2026-08-20。在第十三节基础上继续深挖。本次有两个**关键修正**：① 证伪「强制 http2 破坏 codebuddy 输入框」；② 把触发点从「时间相关」精确到「免费代理客户端是否在运行」。

### 15.1 本次现象（补充第十三节）
- 隧道反复离线、watchdog 重载多次无效（重载还是走同一条不稳的 QUIC 路径，继续撞 7844）。
- **关键时间规律（用户 8-20 实测）**：昨晚到今早 8 点（代理客户端**未被拉起**）隧道稳定；**上班后**（network-fix cron 每 5 分钟把免费代理客户端拉起来）开始出问题。
- precheck 实测：`UDP Connectivity region1 PASS / region2 FAIL`，`TCP/443 两 region 全 PASS`；关代理、开旧代理、开新代理三种情况下 region2 的 QUIC 时好时坏（**间歇性**，非稳定不通）。

### 15.2 根因（收窄版，修正第十三节「时间相关非因果」）
- 底层仍是 **本机 UDP/QUIC(7844) 出向到 Cloudflare 不稳定**（与 12/13 节一致）。
- **精确机制（2026-08-20 实测）**：免费代理商线路的 UDP 出口质量差（共享 IP 被限流/拥塞），QUIC **握手能过、但长连接传输中 `timeout: no recent network activity` 被掐** → 隧道反复离线。开/关代理、加直连规则都救不活 quic 长连接（见 15.5 实测），证明是**线路本身 UDP 长连接质量差**，非代理路由注入。
- 关于「8-20 早 8 点前后对比（关代理稳、开代理崩）」：代理运行时 UDP 质量**可能更差**（加重因素），但**关代理也非绝对稳**（本次关代理态也观测到 quic 长连接被掐）。故代理是加重项、非唯一因果；真因始终是本机 UDP 出境质量差（与 12 节 2026-08-11「运营商掐 QUIC」诊断一致，13.9/13.10 的「时间相关非因果」弱化过头了）。
- **治本**：钉死 `protocol: http2` 走 TCP/443（长连接稳），绕开 UDP/QUIC。详见 15.4/15.6。

### 15.3 证伪「强制 http2 破坏 codebuddy 输入框」（⭐ 重要，修正 12.3/12.7/13.5）
- **原结论**：强制 `protocol: http2` 会让 codebuddy Web UI 没输入框（WS 被破坏）。
- **本次实锤推翻**：
  - 在 `protocol: http2` 配置下，浏览器（含手机）**SPA 内切换页面、切换会话，输入框都正常**；公网 `jenkins=200`、`codebuddy-root=200`（虽慢但通）。
  - 输入框「丢失」只在一种操作出现：**手动改地址栏 URL 为 `https://codebuddy.54715471.xyz`（去掉会话参数）并整页刷新** → 输入框消失；清缓存重开又恢复。
  - 这是 **codebuddy WebUI 自身的前端 bug**（整页刷新 + URL 去参时不恢复 WS 会话上下文），**与隧道协议（quic/http2）无关**。SPA 内部路由（pushState）不断开 WS，所以一直有框。
- **修正动作**：
  - `config.yml` 不再钉 `protocol: http2`（无必要；quic 直连已稳，且 http2 曾误导排查）。保持默认 quic 自动协商。
  - 删除「http2 破坏 codebuddy WS」相关旧注释（见第四节、12.3、12.7、13.5 的「代价 codebuddy WS 消失」表述，均作废）。
  - codebuddy 输入框问题归为**应用层前端 bug**，不要在隧道协议层面规避。

### 15.4 当前落地 config（2026-08-20 最终状态，✅ 已实测稳定）
- `~/.cloudflared/config.yml`：**钉死 `protocol: http2`（走 TCP/443）+ 不写 `proxy`（走直连）**。
- ingress 的源站由 `localhost` 改为 `127.0.0.1`（防御性：避免 Go 解析 localhost 时优先 `::1` 而 Jenkins 只监听 IPv4，虽实测通常能连，但显式写死更稳）。
- 理由：本机（免费代理商线路）UDP/QUIC 长连接质量差，quic 必离线；http2(TCP/443) 实测稳定。详见 15.5/15.6。

### 15.5 代理直连规则（⚠️ 已实测无效，保留作排除记录）
- **曾假设**：在代理客户端（Clash Party / mihomo）加 cloudflared 直连规则（域名 `region*.v2.argotunnel.com` + IP 段 `198.41.0.0/16`/`162.159.0.0/16` 设 `DIRECT`），让隧道保持 en1 物理直连、不受代理环境拖累 → 两全。
- **实测推翻（2026-08-20 01:27）**：开代理 + 已加直连规则 + quic → 一开始 QUIC precheck 全 PASS，**过一会儿长连接仍 `timeout: no recent network activity` 被掐离线**。
- **结论**：问题不在代理路由注入，而是**本机（免费代理商线路）的 UDP/QUIC 长连接质量本身就差**（握手能过、传输中被掐）。代理开/关、直连规则加/不加都救不活 quic 长连接。13.9/13.10 把根因弱化为「时间相关非因果」是过度修正——**本机 UDP 出境质量差才是真因（与 12 节 2026-08-11 诊断一致）**。
- 故直连规则**不解决问题**，仅作排除项保留。

### 15.6 决策树（最终版，取代 13.5）
- **日常（当前落地）**：`protocol: http2`（钉死 TCP/443）→ 绕开不稳的 UDP/QUIC 长连接，隧道稳定不掉。precheck 实测 TCP 两 region 全 PASS。**本次已证伪「http2 破坏 codebuddy」，故 http2 无已知代价，可放心常驻。**
- **可选项**：若未来本机 UDP/QUIC 出境恢复稳定，去掉 `protocol: http2` 回到默认 quic 亦可（codebuddy 在 quic 下也正常）。
- ~~（作废）「quic + 代理直连规则两全」：实测无效，见 15.5。~~

### 15.7 给 watchdog 的提醒
- watchdog 仍是「进程卡死自愈」兜底层，价值不变。
- 但本次证明：**单纯 reload 同配置救不活 QUIC 不稳**（重载还是撞 quic）。根因靠钉 `protocol: http2`（见 15.4/15.6）解决，watchdog 只兜底进程级故障，别指望它治本。
- cron 当前（`cloudflared-watchdog.sh`）保留；`network-fix`（会自动拉起代理、干扰隧道）保持注释关闭。

### 15.8 根因再校准：工作时段 1033 = 公司出口高峰拥塞（2026-08-24 用户实测）

**新证据（用户长期监控结论）**：
- 隧道状态呈**强周期性**：周末、工作日夜晚（无人上班时段）稳定正常；一进入**工作时段**就出现 1033。
- 网络环境为**公司/单位网络**（非家庭宽带、非纯个人代理）。
- 用户实测确认：**codebuddy WebSocket 输入框消失与 http2 无关**，是 codebuddy WebUI 自身前端 bug（与 15.3 证伪一致，再次坐实）。
- 🔴 **关键前提**：上述监控是**在 `protocol: http2`（TCP 443）已锁定状态下**采集的——也就是说，**http2 锁定后，工作时段依然会 1033**。钉 http2 只是比 quic 扛得久一点，高峰照样崩，并非根治。

**根因（最终版）**：
- 「周末/夜晚稳、工作时段崩」的强周期，**不能用本机硬件/线路恒定故障解释**（恒定故障不会区分作息）。
- 真正机制（用户指认）：上班时间**多人并发使用公司网络**，共享出口在高峰负载下整体劣化——带宽挤占、NAT 会话表压力、链路抖动上升；**长连接（依赖 keepalive/心跳维持）在拥塞中最先超时断开**，短请求反而还能挤过去。所以 quic 比 http2 崩得更早更狠，但 http2 高峰也扛不住。
- 这与「防火墙专门掐 QUIC 逼回 TCP」的假设不同：后者会推出「http2 必稳」，与实测（http2 高峰仍崩）矛盾。故根因是**共享出口的高峰拥塞**，而非策略性协议封锁。

**对现有方案的定性影响**：
- ❌ 钉 `protocol: http2` **不是根治**，只是「比 quic 少崩、但高峰仍崩」。保留它（扛得久、且已证伪「破坏 codebuddy」），但别指望它解决工作日 1033。
- ✅ watchdog 价值回升：既然 http2 高峰也会挂，自动重载兜底 + 手动 reload 仍是工作日保活的关键（15.7）。
- **真根治只有两条，都需绕开公司这个会被挤爆的出口**：
  1. **换出口质量好的网络**：让隧道走手机热点 / 家里 VPN / 独立线路出网，避开公司高峰拥塞（零成本，前提是出口可切换）。
  2. **frp + 公网 VPS**：隧道走你自己的服务器 TCP，完全脱离公司出网质量约束（代价一台 VPS），Jenkins/codebuddy 域名照用、WS 完整。

**一句话**：1033 的强周期 = **工作时段公司共享出口多人并发拥塞，长连接最先超时**；不是本机故障、不是代理、也不是防火墙专门掐 QUIC。钉 http2 只能减轻、不能根治；根治要么换出口、要么上 frp+VPS。

