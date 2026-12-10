# 12 周冲刺清单（每周 = 学 + 做 + 验收）

> 配套代码在 `ai-notes/`。每周保持「先跑通再完美」，Git 常提交。
> 命令里的路径均相对仓库根目录。

### 本仓库配套参考文档（都在 `backend-learning/` 下）
- `go-cheatsheet_20260813.md` — **Go 学习手册 / 概念速查**（go.mod/go.sum、go run、gopls、Swift→Go 心智映射、推荐学习链接）
- `ai-notes-env-config_20260813.md` — 本项目 env 配置（`.env`/`.env.example`、`PORT`/`DATABASE_URL`/`GIN_MODE`）
- `env-setup-macos_20260813.md` — macOS 环境搭建与踩坑（go 代理、GOPATH、launchd 清理、Colima）
- `macos-launchd-cleanup_20260813.md` — 清理自启项（launchd 残留 / watchman 案例）

---

## Phase A：地基 + 项目骨架（W1–W2）

### W1 后端地基 + 第一个接口
**学**
- REST 概念：资源 / 动词 / 状态码（200/201/400/401/404/500）（学习链接: https://restfulapi.net/ / https://developer.mozilla.org/zh-CN/docs/Web/HTTP/Status）
- Cookie vs Session vs Token(JWT) 的区别（先建立概念，W3 才实做）（学习链接: https://jwt.io/introduction / https://auth0.com/docs/secure/attack-defense/authentication-vs-authorization）
- Git：`rebase`/`stash`/`.gitignore`（学习链接: https://git-scm.com/docs / https://www.atlassian.com/git/tutorials）；Linux：`ls cd grep ps kill tail`（学习链接: https://linuxjourney.com/）
- Docker 是什么：镜像 vs 容器 vs volume（学习链接: https://docs.docker.com/get-started/docker-concepts/）

**做**
```bash
# 环境（用 Homebrew；路线 B：本地 PostgreSQL，不装 Docker，开发期最省心也合规）
# 注：go / postgresql 已装好；docker 用不到（W1–W5 不需要容器）
# 起本地数据库（登录自启，只需跑一次；重启/重新登录会自动拉起，不用再手动起）
brew services start postgresql@18
# brew 默认只有 momo 角色，没有 postgres，补一个超级用户 + 库
psql -d postgres -c "CREATE ROLE postgres WITH LOGIN PASSWORD 'postgres' SUPERUSER;"
psql -d postgres -c "CREATE DATABASE ainotes OWNER postgres;"
# 跑已给的骨架（.env 连接串已是 postgres://postgres:postgres@localhost:5432/ainotes?sslmode=disable）
cd ai-notes/backend-go
# 端口被占用时：复制 .env.example 为本地 .env 并改 PORT（见下方「.env 说明」）
cp .env.example .env && sed -i '' 's/^PORT=.*/PORT=8081/' .env
go run ./cmd/server
curl http://localhost:8081/health   # 端口随 .env 的 PORT 改
```

**验收**：`/health` 返回 `{"status":"ok","db":"up"}`。

#### 附录：`.env` vs `.env.example` 与端口指定
- **`.env`** = 真实配置/环境变量文件（含密钥），写进 `.gitignore`，**绝不提交 git**。
- **`.env.example`** = 脱敏的「样例/模板」（只有变量名+占位值），提交 git，当说明书告诉同事要配哪些变量。
- ⚠️ 程序只 `godotenv.Load()`（读 `.env`），**改 `.env.example` 无效**，必须先 `cp .env.example .env` 再改 `.env`。
- 端口读取优先级（config.go）：① 命令行环境变量 > ② `.env` 文件 > ③ 代码默认值（PORT 默认 8080）。
  - 持久改：`cp .env.example .env` 后改 `.env` 的 `PORT=8081`
  - 临时覆盖（不动文件）：`PORT=8081 go run ./cmd/server`
  - 想多环境文件（`.env.dev`/`.env.test`）：需改代码 `godotenv.Load(".env.dev")`，W1 不必。
- 本机 8080 被 java 进程（PID 5285）占用 → 用 8081 绕开（公司 java 服务勿乱 kill）。
- **`DATABASE_URL` 逐段含义**（默认 = `postgres://postgres:postgres@localhost:5432/ainotes?sslmode=disable`）：
  - `postgres://` = 协议（PostgreSQL 数据库；类比网页的 `https://`）
  - 第 1 个 `postgres` = **用户名**（W1 建的 `CREATE ROLE postgres ...`）
  - 第 2 个 `postgres`(冒号后) = **密码**（建角色时的 `PASSWORD 'postgres'`）
  - `localhost` = **主机**（数据库在本机；远程则改 IP）
  - `5432` = **端口**（PG 默认）
  - `/ainotes` = **数据库名**（W1 建的 `CREATE DATABASE ainotes`）
  - `?sslmode=disable` = 关 SSL（本地开发不必加密；远程才开）
  - 对应建库两步：`CREATE ROLE postgres ...` 提供账号/密码，`CREATE DATABASE ainotes OWNER postgres` 提供库名 → 与连接串完全匹配。
  - 何时改：换库名/密码改对应段；数据库在远程改 `localhost`；W6 用 Docker 时主机名变 compose 服务名（如 `db`），届时再调。

> 路线说明：W1–W5 走「本地 PostgreSQL」路线（零容器、零许可风险、最省内存）；Docker/容器留到 W6 部署阶段，届时用 **Colima**（Apache 2.0，公司环境合规免费）替代 OrbStack/Docker Desktop。详见 `env-setup-macos_20260813.md`。

### W2 SQL 硬功 + 建表
**学**
- SQL：CREATE TABLE / INSERT / SELECT / UPDATE / DELETE / JOIN / WHERE（学习链接: https://www.postgresql.org/docs/current/tutorial-sql.html / https://www.w3schools.com/sql/）
- 索引（`CREATE INDEX`）、外键、主键选择（学习链接: https://use-the-index-luke.com/）
- 数据库范式（1NF/2NF 知道概念即可）（学习链接: https://en.wikipedia.org/wiki/Database_normalization）

**做**
```sql
-- 在 PG 里手敲（先体会，不靠 GORM 自动生成）
CREATE TABLE users (
  id SERIAL PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);
```
- 给 `model.Note` 加 `UserID` 外键字段，让 GORM AutoMigrate 自动建 `notes` 表
- 用本地 `psql` 连进去 `SELECT * FROM notes;` 验证空表存在（连本地库：`psql -U postgres -d ainotes`）

**验收**：两张表都存在；Go 启动不报错。

---

## Phase B：Go 后端核心（W3–W6）

### W3 用户与 JWT 鉴权
**学**：JWT 结构（header.payload.signature）（学习链接: https://jwt.io/introduction）、`bcrypt` 哈希（学习链接: https://pkg.go.dev/golang.org/x/crypto/bcrypt）、Gin 中间件（学习链接: https://gin-gonic.com/docs/examples/authorization/）
**做**
- `internal/handler/user.go`：POST /register、POST /login
- `internal/middleware/auth.go`：校验 JWT，注入 userID 到 context
- 受保护路由包一层 `r.Group("/api", authMiddleware)`
**验收**：无 token 访问 `/api/notes` → 401；带 token → 通过。

### W4 笔记 CRUD + 校验
**学**：Gin 请求校验（struct tag `binding:"required"`）（学习链接: https://gin-gonic.com/docs/examples/binding-and-validation/）、分层（handler/service/repo）（学习链接: https://github.com/bxcodec/go-clean-arch）
**做**
- `POST/GET/GET/:id/PUT/DELETE /api/notes`
- 只返回当前 userID 的笔记（从 context 取）
- 统一错误返回结构 `{"error": "..."}`
**验收**：完整 CRUD；非法输入返回 400 + 错误信息。

### W5 单测 + 配置 + 日志
**学**：`testing` 包（学习链接: https://go.dev/doc/tutorial/add-a-test）、`testify`（学习链接: https://github.com/stretchr/testify）；配置用 `.env`（学习链接: https://github.com/joho/godotenv）；结构化日志（学习链接: https://pkg.go.dev/log/slog）
**做**
```bash
go get github.com/stretchr/testify
# 给 /health 和一个 handler 写单测
go test ./...
```
- 把端口/数据库走 `config.Load()`（已给）
- 引入 `log/slog` 替换 `log.Printf`
**验收**：`go test ./...` 通过；改配置不碰代码。

### W6 Docker 化 + 部署初体验
**学**：Dockerfile 多阶段构建（学习链接: https://docs.docker.com/build/building/multi-stage/）；docker-compose 编排（学习链接: https://docs.docker.com/compose/）
**做**
- `backend-go/Dockerfile`：build 阶段 `golang:1.22` → run 阶段 `alpine`
- 在 `docker-compose.yml` 加 `server` 服务（依赖 postgres）
```bash
docker compose up --build
curl http://localhost:8080/health
```
**验收**：一条 `docker compose up` 起服务+库，接口可用。

---

## Phase C：Python AI 微服务（W7–W10）

### W7 FastAPI 入门（已给骨架）
**学**：Python 语法速过（学习链接: https://docs.python.org/3/tutorial/）；FastAPI 异步、`Pydantic`、`/docs` 自动文档（学习链接: https://fastapi.tiangolo.com/）
**做**
```bash
cd ai-notes/ai-service
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && cp .env.example .env
uvicorn main:app --reload --port 8000
```
**验收**：`/docs` 打开；POST /summary（mock）返回摘要+标签。

### W8 AI 摘要 + 自动打标（接真 LLM）
**学**：调 LLM API（学习链接: https://platform.openai.com/docs/guides/text-generation / https://api-docs.deepseek.com/）；Prompt 工程（让模型只回 JSON）（学习链接: https://www.promptingguide.ai/）
**做**
- 编辑 `ai-service/.env` 填 key（OpenAI/DeepSeek 任选）
- Go 新建笔记时 **HTTP 调 Python** `/summary`，把结果存回 `notes.summary/tags`
- 加 `go mod` 依赖 `github.com/go-resty/resty/v2` 发请求
**验收**：新建笔记后，列表显示 AI 摘要与标签。

### W9 向量化 + 存储
**学**：embedding 概念（学习链接: https://www.pinecone.io/learn/embeddings/）；`pgvector` 安装与 ` <-> ` 余弦距离（学习链接: https://github.com/pgvector/pgvector）
**做**
- `ai-service` 加 `/embed` 用同一 LLM 底座的 embedding 接口
- PG 装 pgvector（本地库路线 B）：`brew install pgvector` 后 `psql -U postgres -d ainotes -c "CREATE EXTENSION IF NOT EXISTS vector;"`（W6+ 若已切 Colima 容器，则 `docker compose exec db psql -U postgres -d ainotes -c "CREATE EXTENSION vector;"`）
- `notes` 表加 `embedding vector(1536)`；`/search` 相似检索
**验收**：输入一句话召回语义相关笔记。

### W10 RAG 对话
**学**：RAG 流程（检索→拼上下文→LLM 回答）（学习链接: https://www.pinecone.io/learn/retrieval-augmented-generation/）；上下文长度（学习链接: https://platform.openai.com/docs/guides/condition-requests）
**做**
- `POST /chat`：先 `/search` 取 top-k 笔记 → 拼进 prompt → 调 LLM
- Go 暴露 `POST /api/notes/chat` 转发到 Python
**验收**：问"我最近记了什么关于 X 的内容？"得到基于笔记的回答。

---

## Phase D：前端串联 + 作品集（W11–W12）

### W11 Flutter 前端
**学**：`dio` 网络层（学习链接: https://pub.dev/packages/dio）；状态管理（Riverpod）（学习链接: https://riverpod.dev/docs/getting_started/）；JWT 本地存储（`flutter_secure_storage`）（学习链接: https://pub.dev/packages/flutter_secure_storage）
**做**：登录/注册 → 笔记列表 → 详情（含 AI 摘要/标签）→ 聊天页
**验收**：App 能注册登录、CRUD、看 AI 结果、能聊天。

### W12 联调 + 部署 + 演示
**学**：端到端联调；GitHub Actions 基础 CI（学习链接: https://docs.github.com/en/actions）；写 README（学习链接: https://www.makeareadme.com/）
**做**
- `docker-compose.yml` 编排 Go + PG + Python 三服务
- 修边界 bug；录一段演示视频；写架构图
**验收**：一键 `docker compose up` 全链路跑通；可现场演示。

---

## 每周命令速查（常用）
```bash
# 后端
cd ai-notes/backend-go && go run ./cmd/server
go test ./...
go build ./...

# AI 服务
cd ai-notes/ai-service && source .venv/bin/activate
uvicorn main:app --reload --port 8000

# 数据库（本地 PG，路线 B；W6+ 若用 Colima 则改回 docker compose 起的容器）
brew services start postgresql@18      # 起库（登录自启，只需跑一次，之后常驻）
brew services stop postgresql@18       # 停库（不想常驻 / 省内存时；下次要用再 start）
brew services restart postgresql@18    # 重启
brew services list | grep postgresql   # 看状态（started/stopped）
psql -U postgres -d ainotes            # 连库看表
psql -U postgres -d ainotes -c "SELECT * FROM notes;"
```

> W6 起要学 Docker 时，用 Colima 提供运行时：`brew install colima docker docker-compose-plugin` → `colima start --memory 2` → 再回到 `docker compose up --build`。

## 卡住时
1. 看服务日志（`docker compose logs` / 终端输出）
2. 简化复现（先 mock，再接真服务）
3. Google / Stack Overflow / GitHub Issues，把报错前 5 行贴进去
