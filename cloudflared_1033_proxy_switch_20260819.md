# 任务：cloudflared 隧道 1033 / 换代理崩隧道 排查与修复（2026-08-19）

## 目标
排查 jenkins.54715471.xyz 报 1033（Cloudflare 连不上隧道）的根因，并恢复隧道；顺带澄清 codebuddy 输入框消失的真实原因；清理会话中产生的冗余备份文件；把结论补进技术笔记。

## 关键推理与实证
1. **隧道连的是 `region*.v2.argotunnel.com`，不是 `jenkins.54715471.xyz`**；cloudflared 从 Cloudflare 边缘 IP 池自选出站节点，IP 会漂移。
2. **cloudflared 不读系统代理**：系统代理明明开 127.0.0.1:7890，但 cloudflared 进程环境无 HTTP_PROXY，普通 curl（走系统代理）访问 CF 也超时。所以"在代理 GUI 里加规则让 cloudflared 走代理"无效——只能用 config.yml `proxy:` 或 plist 环境变量。
3. **hosts 加 Cloudflare IP 对隧道无效**：GitHub 加 IP 能救是因为单域名定点访问；cloudflared 是动态 IP 池 + 自选举点 + IP 漂移，hosts 静态写死反而帮倒忙。
4. **本次 1033 真因 = 换本地代理破坏了直连 CF 的路径**（非 12 节"运营商掐 QUIC"）。实测：切代理时直连 CF 部分 IP 全超时 → hardcoded 1033；切回代理后直连恢复，cloudflared 自己挑到可用节点 `Registered protocol=quic`，隧道自愈（jenkins/codebuddy 双双 200），全程无 proxy、无强制 http2。
5. **codebuddy 输入框消失 = 强制 `protocol: http2` 破坏 WebSocket**（12.7 闭环）。去掉 http2 走默认 quic 后输入框恢复。本次一度强制 http2 导致输入框消失，去掉后恢复。

## 结论 / 当前落地状态
- `~/.cloudflared/config.yml`：**不写 `protocol`（默认 quic 自动协商）+ 不写 `proxy`（走直连）**。当前隧道确认 `protocol=quic`，codebuddy 输入框应正常。
- 取舍：平时用"自动协商 quic + 直连"（保输入框），切代理瞬间会抖；真被墙/直连全死时临时加 `proxy: http://127.0.0.1:7890` + `protocol: http2` 救活（牺牲 codebuddy 输入框）。
- 冗余文件清理：`~/.cloudflared/` 仅剩 config.yml + cert.pem + 凭证 json；`LaunchAgents` 仅剩原 `com.cloudflare.cloudflared.plist`（误加的 `com.cloudflare.tunnel.mytunnel` 早已删；会话中 `.bak*`/`.WORKING_*` 备份已删）。
- 技术笔记 `cloudflared-tunnel-macos_20260810.md` 已新增**第十三节**（换代理导致 1033，与 12 节区分），并修正第四节矛盾的"必须加 http2"注释，第十节快速结论追加了对 13 节的引用。

## 待用户确认
- codebuddy 输入框在 quic 下已确认恢复（用户切回代理、去掉 http2 后实测有输入框）。
- 一键应急命令已写入笔记 13.6。
