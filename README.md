# technical-notes

技术笔记归档。这里收集在开发/运维/折腾中沉淀下来的可复用文档，方便后续学习、维护和复现。

> 来源：最初散落在 OpenClaw 的 agent workspace，2026-08-11 统一整理到本目录，准备提交到 git 服务长期保存。

## 文档索引

| 文档 | 主题 | 日期 | 状态 |
|---|---|---|---|
| [cloudflared-tunnel-macos_20260810.md](cloudflared-tunnel-macos_20260810.md) | Mac + cloudflared 多端口隧道 + launchd 常驻（含 QUIC 被掐改 http2、codebuddy 端口/WebSocket 坑、eu.org 免费域名申请） | 2026-08-10 | ✅ 已闭环 |
| [flutter_json_parse_perf_20260810.md](flutter_json_parse_perf_20260810.md) | Flutter JSON 解析性能优化 | 2026-08-10 | — |
| [oracle/llm_deploy_plan_2026-09-07.md](oracle/llm_deploy_plan_2026-09-07.md) | 甲骨文云免费 A1 部署开源压缩大模型（选型+可行性） | 2026-09-07 | — |
| [oracle/openlist_deploy_log_2026-09-06.md](oracle/openlist_deploy_log_2026-09-06.md) | 甲骨文云 Always Free + OpenList 部署进度 | 2026-09-06 | — |
| [oracle/prod_arch_20260910.md](oracle/prod_arch_20260910.md) | Oracle 免费 ARM 实例生产级部署总览（Caddy 边缘 + 3x-ui + 9Router + Cockpit 拓扑/防火墙/目录） | 2026-09-10 | ✅ 已闭环 |
| [oracle/3xui_reality_20260910.md](oracle/3xui_reality_20260910.md) | 3X-UI + VLESS/Reality 节点踩坑（dest 证书超限/Min Client Ver/订阅 server 回退 bug/端口对齐） | 2026-09-10 | ✅ 已闭环 |
| [oracle/cockpit_deploy_20260910.md](oracle/cockpit_deploy_20260910.md) | Cockpit 运维面板部署（反代/死循环/firewalld/插件装法/Docker 管不了结论） | 2026-09-10 | ✅ 已闭环 |
| [uniapp/uniapp_pitfalls_20261106.md](uniapp/uniapp_pitfalls_20261106.md) | uni-app 小程序坑清单：心智模型对照、Pinia 专项坑、分包与单例/独立分包、微信合规坑、样式与构建坑、报错定位表 | 2026-11-06 | ✅ 已闭环 |
| [uniapp/uniapp_tooling_debug_release_20261106.md](uniapp/uniapp_tooling_debug_release_20261106.md) | uni-app 工具链选型（VSCode/HBuilderX/微信开发者工具/CLI）+ 调试面板 + 发版流程 + miniprogram-ci + Jenkins 流水线建议 | 2026-11-06 | ✅ 已闭环 |
| [uniapp/uniapp_cheatsheet_20261106.md](uniapp/uniapp_cheatsheet_20261106.md) | uni-app 速查：pages.json/manifest.json 片段、生命周期、条件编译、API 表、request 封装、路由守卫、user store 模板、库选型、性能清单 | 2026-11-06 | ✅ 已闭环 |
| [uniapp/uniapp_official_links_20261106.md](uniapp/uniapp_official_links_20261106.md) | uni-app + 微信小程序官方文档入口清单（含已验证直达链接、第三方平台接口归属判定、站内检索关键词表） | 2026-11-06 | ✅ 已闭环 |

> 收纳标准：仅限**对用户本人有学习/使用价值的文档**。任务产物摘要（`task-summary_*.md`）、agent 自身学习笔记（如 rms-log-decrypt 的 learn 笔记）等只服务于 agent 运行的内容，不归入本目录，留在 OpenClaw workspace。

## 目录约定

- 命名格式：`<主题>_<YYYYMMDD>.md`，便于按时间排序和定位。
- 新增笔记建议沿用同款命名，并在上表登记一行，保持索引可查。

## Git

本目录为独立 git 仓库，仅纳管技术笔记，不影响 `Documents/work` 下的其他内容。

```bash
git init            # 首次
git add .
git commit -m "init: technical-notes 归档"
# 关联远程后：
git remote add origin <repo-url>
git push -u origin main
```
