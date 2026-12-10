# iOS 转全栈/后端 + AI —— 项目驱动 12 周学习计划

> 目标：转全栈/后端（提升就业面）+ 做 AI/LLM（快速出原型）
> 策略：同一个项目从小到大长出来，边学边做，最终交付一个可演示的作品集项目
> 预计投入：每周约 10–15 小时（在职学习），可弹性伸缩

---

## 一、项目设定：智能笔记 / 收藏助手（AI Notes）

**一句话**：用户保存笔记/链接，AI 自动总结 + 自动打标签 + 支持"向我的笔记提问"（RAG 对话）。

**为什么选它**：
- 覆盖后端全部核心（REST、鉴权、数据库、缓存、部署）
- 自然集成 AI（摘要、打标、向量检索、对话）
- 前端简单（列表 + 详情 + 聊天），能把精力放后端
- 面试可现场演示，比证书管用

**架构（最终形态）**：
```
Flutter App (iOS/Web)
      │  HTTPS / JSON
      ▼
Go 主服务 (Gin + GORM)  ─── gRPC/HTTP ──▶ Python AI 服务 (FastAPI)
      │                                        │
      ├── PostgreSQL (笔记 / 用户)              ├── LLM API (OpenAI/Claude/国内模型)
      └── pgvector (向量)                       └── 向量 embedding
```

---

## 二、技术选型与理由

| 层 | 技术 | 理由 |
|---|---|---|
| 主后端 | **Go + Gin + GORM** | 岗位旺、强类型、并发优雅，Swift 转 Go 心智成本低 |
| 数据库 | **PostgreSQL** | SQL 硬功必学；+ pgvector 做 AI 向量 |
| 缓存 | **Redis**（后期） | 会话/限流，进阶用 |
| AI 服务 | **Python + FastAPI** | AI 生态垄断语言，FastAPI 异步 + 自动文档 |
| 向量 | **pgvector** | 不引入新组件，复用 PG |
| 前端 | **Flutter**（或 SwiftUI 备选） | 一个代码库演示 iOS+Web，展示全栈广度 |
| 部署 | **Docker / Docker Compose** | 本地编排多服务，云上同理 |
| 鉴权 | **JWT** | 无状态，前后端分离标配 |

---

## 三、12 周周计划（每周 = 学 + 做 + 验收）

### Phase A：地基 + 项目骨架（W1–W2）

**W1 后端地基**
- 学：HTTP/REST 原理、状态码、Cookie vs Session vs Token；Git 进阶；Linux 常用命令；Docker 是什么
- 做：本地装好 Go、Docker、PostgreSQL；用 Docker 起一个 PG 容器
- 做：Go 写第一个 API（Gin），返回 "hello"，`go run` 跑通
- 验收：浏览器/Postman 能访问到接口

**W2 SQL 硬功 + 项目初始化**
- 学：SQL 必学——建表、CRUD、JOIN、索引、外键；数据库设计范式入门
- 做：设计 `users` / `notes` 表；用 SQL 脚本建库建表
- 做：Go 项目初始化目录结构（cmd / internal / pkg），接上 GORM 连 PG
- 验收：Go 能连上 PG，打印出一条测试数据

### Phase B：Go 后端核心（W3–W6）

**W3 用户与鉴权**
- 学：JWT 原理；密码哈希（bcrypt）；Go 中间件机制
- 做：注册 / 登录接口；签发 JWT；认证中间件
- 验收：无 token 访问受保护接口被拒，带 token 通过

**W4 笔记 CRUD + 校验**
- 学：请求参数校验（结构体 tag）；分层架构（handler/service/repo）
- 做：笔记的增删改查接口；分页；输入校验与统一错误返回
- 验收：能完整对笔记做 CRUD，错误有统一格式

**W5 工程化与测试**
- 学：Go 单测（`testing`）；配置管理（.env）；日志
- 做：给核心接口写单测；引入 viper/env 配置；结构化日志
- 验收：跑 `go test` 有覆盖；改配置不靠改代码

**W6 Docker 化 + 部署初体验**
- 学：Dockerfile 写法；多阶段构建；docker-compose 编排 Go+PG
- 做：把 Go 服务打成镜像，用 compose 一键起 服务+PG
- 验收：`docker compose up` 后接口可用；推一次镜像到云/本地 registry

### Phase C：Python AI 微服务（W7–W10）

**W7 FastAPI 入门**
- 学：Python 基础语法回顾（Swift 底子几天上手）；FastAPI 异步、Pydantic、自动文档
- 做：FastAPI 起服务，写 /health、/summary 占位接口
- 验收：访问 /docs 看到 Swagger，能调通

**W8 AI 摘要 + 自动打标**
- 学：调 LLM API（先选一个：OpenAI/Claude/通义/DeepSeek）；Prompt 工程基础
- 做：Go 创建笔记时异步调用 Python 服务 → AI 生成摘要 + 标签，存回 PG
- 验收：新建笔记后，列表里能看到 AI 摘要和标签

**W9 向量化 + 存储**
- 学：embedding 概念；pgvector 安装与用法；相似度检索
- 做：Python 服务把笔记文本转 embedding 存 pgvector；提供 /search 相似笔记接口
- 验收：输入一句话能召回语义相关笔记

**W10 RAG 对话**
- 学：RAG 基本流程（检索→拼接上下文→让 LLM 回答）；上下文长度注意点
- 做：/chat 接口——检索相关笔记 + 调 LLM 回答"关于我笔记的问题"
- 验收：问"我最近在记什么关于 XX 的内容？"能得到基于笔记的回答

### Phase D：前端串联 + 作品集（W11–W12）

**W11 Flutter 前端**
- 学：Flutter 网络层（dio/http）、状态管理（Riverpod/Provider 任选）、JWT 本地存储
- 做：登录/注册页 → 笔记列表 → 笔记详情 → AI 摘要/标签展示 → 聊天页
- 验收：App 能注册登录、 CRUD 笔记、看到 AI 结果、能聊天

**W12 联调 + 打磨 + 部署 + 演示**
- 学：端到端联调；简单的 CI（GitHub Actions）；写 README
- 做：compose 编排 Go+PG+Python 三服务；修复边界 bug；写项目说明与架构图
- 验收：一键 `docker compose up` 全链路跑通；能录屏/现场演示

---

## 四、里程碑与验收清单

- [ ] M1（W2）：Go 连 PG，建表成功
- [ ] M2（W4）：带 JWT 的笔记 CRUD
- [ ] M3（W6）：服务 Docker 化，compose 一键起
- [ ] M4（W8）：AI 摘要/标签自动生成
- [ ] M5（W10）：RAG 对话可用
- [ ] M6（W12）：Flutter 全链路 + 可演示作品集

---

## 五、资源建议（按需取用，不强制）

- Go：官方 Tour of Go；《Go 语言设计与实现》(draveness) 当字典
- SQL：Mode SQL Tutorial / 自带 PG 练手
- FastAPI：官方文档（质量极高，跟着抄即可）
- LLM：先选定一家文档读 "quickstart" 即可，别贪多
- 部署：Docker 官方 get-started
- 社区：遇到坑先 Google / Stack Overflow / GitHub Issues

---

## 六、几条心法

1. **先跑通再完美**：每周目标"能跑"优先，架构优雅放后面。
2. **Git 常提交**：每周一个可回滚节点，踩坑能退。
3. **AI 服务先做假数据**：W7–W8 可先用 mock 返回，先把 Go↔Python 调用链路打通，再接真 LLM。
4. **前端可后补**：若某周时间紧，优先保后端+AI，前端放 W11 集中冲。Swift 党也可改用 SwiftUI，展示原生能力。
5. **记录踩坑**：每阶段记一篇短笔记，既是复习也是博客素材。

---

## 七、下一步可选

- 我把这份计划拆成 **每周更细的 task checklist**（带具体命令/代码片段起点）
- 或直接给你 **Go 后端最小骨架代码**（目录结构 + 连 PG + 第一个接口）
- 或先搭 **Python FastAPI + LLM 的最小可跑 demo**
告诉我想从哪块先动手。
