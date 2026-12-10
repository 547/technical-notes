# 3X-UI + VLESS/Reality 节点部署踩坑（2026-09-09 ~ 09-10）

## 架构
- 容器 `3xui`（`ghcr.io/mhsanaei/3x-ui:latest`），面板只绑内网 `2053`，订阅服务 `55555`
- 边缘 Caddy 反代：
  - `panel.wlab.de5.net` → 面板 `3xui:2053`；其 `/dingyue/` `/clash/` `/json/` 子路径 → 订阅 `3xui:55555`
  - `ai.wlab.de5.net` → `9router:20128`
  - `ops.wlab.de5.net` → 宿主 Cockpit `172.17.0.1:9090`
- Reality 节点走**独立端口 8443**（灰云直连 `re.wlab.de5.net`，不套 Cloudflare——Reality 伪装握手不能被 CF 破坏）

## 节点配置（已验证可用）
VLESS / 端口 8443 / TCP / REALITY：
- dest（target）：`www.cloudflare.com:443`  ✅（不是 microsoft.com，见坑A）
- serverNames：`["www.cloudflare.com"]`
- flow：`xtls-rprx-vision`
- fingerprint：`chrome`
- **Min Client Ver 必须显式填 `1.0.0`**（不是留空！见坑B）
- shortId：任意 hex
- spiderX：`/`

## 坑A：Reality dest 证书链超限导致 Mihomo 客户端握手失败
- `www.microsoft.com` TLS 证书链实测 **8566 字节 > Mihomo 内核（FlClash/Shadowrocket/Clash Party 全系）硬限制 8192 字节** → 握手必失败（xray-core #6356/#6402/#6387）。
- 候选站实测证书大小：www.microsoft.com 8566❌ / www.bing.com 10129❌ / www.apple.com 5025✅ / learn.microsoft.com 5651✅ / **www.cloudflare.com 5231✅**。
- 结论：dest 用 `www.cloudflare.com`（证书小且支持 TLS1.3，真实大站不易被封）。

## 坑B：Min Client Ver 留空 fallback 到 26.3.27 导致第三方客户端超时
- 官方文档明确：Reality 的 Min Client Ver **空值不是"不限制"**，会 fallback 到 Xray 内核最低版本 `26.3.27`，导致 Mihomo/sing-box 内核客户端（FlClash/Shadowrocket/Clash Party）**配置全对也超时**。
- 必须显式设为 `1.0.0` 才支持新客户端。
- 面板入口：入站 → 编辑 → 找到 Min Client Ver 填 `1.0.0`。

## 坑C：订阅节点 server 地址回退到面板域名的 bug（Issue #5208）
- 现象：订阅里节点 `server` 字段变成 `panel.wlab.de5.net`（面板域名）而不是 `re.wlab.de5.net`（节点域名），客户端连面板域名会被 Caddy 转给面板、握手失败。
- 根因：3x-ui `resolveInboundAddress()` 在入站 listen 为空/回环时，回退到请求 Host（=面板域名 subDomain）。
- 官方 workaround（面板正经入口，非野路子）：
  - 入站 → **Share address strategy** 设为 **Custom** → **Custom share address** 填 `re.wlab.de5.net`
  - （底层是给 stream_settings 写 externalProxy `{dest:"re.wlab.de5.net", port:8443, remark:"re-node", forceTls:"same"}`，直接改 db 也行但优先用面板 UI）
- 注意：「反向代理 URI / subURI」只改订阅链接 base 地址，**不修此 bug**，别混淆。

## 端口对齐（曾反复打转的教训）
- Reality 节点端口必须 = compose `ports` 映射 = OCI 安全列表放行 = iptables/firewalld 放行，三者一致。
- 当前：节点 8443，compose `8443:8443`，OCI 安全列表已放 8443，firewalld public zone 放 8443。
- 不要随便换端口区间（docker compose range 端口过大被 daemon 拒，且要和 OCI/防火墙逐处对齐很繁琐）。

## 面板访问
- URL：`https://panel.wlab.de5.net/xpanel/`
- 账号：`admin` + 密码（用户在面板内自行设定，初始 12345 后已改）
- 订阅链接在面板客户端页生成；客户端导入 Clash YAML 即可用

## 客户端
- FlClash / Shadowrocket / Clash Party（均 Clash/Mihomo 系，原生支持 VLESS+Reality）
- 导入订阅 `https://panel.wlab.de5.net/clash/<subId>` 或 raw `https://panel.wlab.de5.net/dingyue/<subId>`
- 节点地址应为 `re.wlab.de5.net:8443`（灰云直连，不走 CF）
