# ai-notes 项目 env 配置说明

> 适用：ai-notes 后端（backend-go）。讲清 `.env` 怎么用、有哪些变量、改法、优先级。
> 更新：2026-08-13

---

## 一、`.env` 是什么 / `.env` vs `.env.example`

- **`.env`** = 真实环境变量文件（含账号密码等密钥）。**写进 `.gitignore`，绝不提交 git**。
- **`.env.example`** = 脱敏模板（变量名 + 占位值），**提交 git**，当说明书告诉同事要配哪些变量。
- 代码 `internal/config/config.go` 只调 `godotenv.Load()`（读 `.env`）。**改 `.env.example` 无效**，必须先：
  ```bash
  cp .env.example .env     # 首次才有这步，之后改 .env
  ```

## 二、变量清单（当前项目）

| 变量 | 默认值 | 含义 | 何时改 |
|---|---|---|---|
| `PORT` | `8080` | 服务监听端口 | 8080 被占用时改（本机改 `8081`，避开 java PID 5285） |
| `DATABASE_URL` | `postgres://postgres:postgres@localhost:5432/ainotes?sslmode=disable` | PG 连接串 | 换库名/密码、上远程、W6 容器主机名变化 |
| `GIN_MODE` | `debug`（代码默认，不设即 debug） | gin 运行模式 | 上线（W6）设 `release`；学习期保持 debug |

### `DATABASE_URL` 逐段
```
postgres://postgres:postgres@localhost:5432/ainotes?sslmode=disable
└协议┘└用户┘└密码┘└─主机─┘└端口┘└库名┘└─────参数────┘
```
- 对应 W1 建库：`CREATE ROLE postgres ...`（账号/密码）+ `CREATE DATABASE ainotes OWNER postgres`（库名）
- `?sslmode=disable` = 关 SSL（本地开发不必加密；远程才开）

### `GIN_MODE` 取值
- `debug`：默认。打印路由表/详细日志/panic 堆栈，适合开发（**学习期就用这个**）
- `release`：生产。关调试输出、不暴露 `/debug` 路由、略快，W6 部署再设
- `test`：gin 内部测试用，日常不用
- 写错值（如 `prod`）→ 不认，按 debug 跑
- 参考：gin 文档 https://gin-gonic.com/docs/

## 三、读取优先级
```
命令行环境变量  >  .env 文件  >  代码默认值
```
- 持久改：`cp .env.example .env` → 改 `.env` 里的值
- 临时覆盖（不动文件）：`PORT=8081 GIN_MODE=release go run ./cmd/server`
- 多环境文件（`.env.dev`/`.env.test`）：当前代码不支持，需改 `godotenv.Load(".env.dev")`，W1 不必

## 四、常用操作
```bash
# 起服务（前台，Ctrl+C 停）
cd ai-notes/backend-go
cp .env.example .env && sed -i '' 's/^PORT=.*/PORT=8081/' .env   # 首次
go run ./cmd/server
# 另开终端验
curl http://localhost:8081/health
```

## 五、参考链接
- godotenv（读取 .env 的库）：https://github.com/joho/godotenv
- gin 官方文档：https://gin-gonic.com/docs/
- gorm 官方文档：https://gorm.io/docs/
- PostgreSQL 连接串格式：https://www.postgresql.org/docs/current/libpq-connect.html#LIBPQ-CONNSTRING
