# 后端学习 · macOS 环境搭建决策（2026-08-13）

> 机器：公司 Mac mini（momodeMac-mini），**内存不富裕**，**公司电脑**（许可边界敏感）
> 适用项目：ai-notes（Go 后端 + Python AI 服务 + PostgreSQL）
> **最终决策：开发阶段走「路线 B（本地 PostgreSQL）」，Docker 留到 W6 部署阶段按需再上。**

---

## 〇、核心认知（先读这段，避免绕路）

### Docker 是什么侧的能力
- Docker 本质是**打包/部署/交付**工具（DevOps / 运维侧），核心卖点："我本地能跑 = 服务器也能跑"。
- **开发期用 Docker 主要是起依赖服务**（PG、Redis、MQ），图团队环境一致；**部署期才把它当"打包镜像丢服务器"用**。
- 它**不是写业务代码的核心能力**。本项目 W1–W5（REST / SQL / JWT / CRUD / 测试）都不依赖容器，纯本地就能学扎实；**W6 才是 Docker 化部署**，那时再碰。
- 结论：先把业务写扎实，Docker 作为"怎么部署出去"的工具单独学，**不学 Docker 也不影响成为能写后端的人**。

### 容器运行时在本机的角色
- Mac 不是 Linux，跑容器要靠一个 **Linux 虚拟机（VM）** 当底座。
- OrbStack / Docker Desktop / Colima 都是"提供这个 VM + 容器守护进程"的运行时；`docker` 命令靠它们才真正可用。
- `brew install docker` 只装**命令行空壳**（无 VM、无 compose 插件），等于"有遥控器没电视"。

---

## 一、最初装了什么
```bash
brew install go postgresql docker
```
三个都装了：
- `go` (1.26.5) ✅ 后端语言本体，**必须留**
- `postgresql@18` ⚠️ 本地 PG 服务（brew 起），路线 B 直接用它
- `docker` (29.7.2) ⚠️ **只是 CLI 空壳**：无 daemon、无 compose → `docker compose` 报 `unknown shorthand flag: 'd'`

> 重要线索：日志里路径是 `/usr/local/Cellar/...`、`/usr/local/bin/docker` → **`/usr/local` 是 Intel/Rosetta 版 Homebrew**（Apple Silicon 原生应在 `/opt/homebrew`）。你整条 brew 链是 x86/Rosetta 模式，这是后面架构坑的源头。

---

## 二、容器运行时三方案 · 许可证对比（公司电脑视角）
| 方案 | 许可证 | 公司环境能用？ | 内存 | 备注 |
|---|---|---|---|---|
| **Docker Desktop** | 大公司（≥250人 **或** ≥$10M）须付费，会弹许可检查 | ⚠️ 合规风险 | 重（1–4GB） | 最"较真"查许可 |
| **OrbStack** | 个人使用免费，商业环境灰色 | ⚠️ 边界模糊 | 轻 | Apple Silicon 版需手动选，x86 brew 会下错 |
| **Colima** | **Apache 2.0 完全开源** | ✅ **任意商业用途免费** | 轻（可调） | 无 GUI 的轻量 Docker Desktop，想学 Docker 的合规首选 |

**结论**：公司电脑上，Docker Desktop / OrbStack 都有许可顾虑；**Colima 是唯一"公司环境也理直气壮免费"的容器方案**。但三者都仍要跑 VM、占内存——而开发阶段其实用不到它们（见路线 B）。

---

## 三、最终路线决策
| 阶段 | 方案 | 原因 |
|---|---|---|
| **W1–W5 开发期（当前）** | **路线 B：本地 `postgresql@18`** | 零许可风险、零额外内存、不碰 Rosetta/架构坑；后端核心能力全在这阶段 |
| **W6 想学 Docker 部署时** | 可选 **Colima**（合规）或确认公司政策后上 Docker Desktop/OrbStack | 那时才需要容器，且业务代码不变，只加打包配置 |

> 路线 B 完全够用：Go 连的还是同一个 PostgreSQL，FastAPI 跑的还是同一个 uvicorn，业务代码一行不改。B 与 A 的唯一差别是本机有没有容器运行时。

---

## 四·补、`.env` / `.env.example` 与端口配置
- **`.env`** = 真实环境变量文件（含密钥），应写进 `.gitignore`、**不提交 git**；**`.env.example`** = 脱敏模板（提交 git 当说明书）。
- 代码 `config.go` 只调 `godotenv.Load()`（读 `.env`）。**改 `.env.example` 无效**，必须先 `cp .env.example .env` 再改 `.env`。
- **端口读取优先级**：命令行环境变量 > `.env` 文件 > 代码默认值（PORT 默认 8080）。
  - 持久改：`cp .env.example .env` → 改 `PORT=8081`
  - 临时覆盖：`PORT=8081 go run ./cmd/server`
- 本机 `8080` 被 java 进程（PID 5285）占用 → 改用 `8081`（公司 java 服务勿乱 kill）。

## 四、路线 B 现状与执行（当前就用这套）

### 环境状态
| 包 | 处理 | 原因 |
|---|---|---|
| `go` | **保留** | 后端语言 |
| `postgresql@18` (brew) | **保留并启动** | 路线 B 的主数据库 |
| `docker` (brew 空壳) | 建议卸（若走了路线 A 才需要） | 当前路线 B 用不到；留着无害但易混淆 |
| OrbStack (cask) | **已卸载**（之前下错 Intel 版） | 路线 B 不需要；公司许可也敏感 |

### 启动本地 PG + 跑 W1
```bash
# 1) 起本地 PG（登录自启：只需跑一次，重启/重新登录会自动拉起，不用再手动起）
brew services start postgresql@18
#    停库 / 重启 / 看状态：
#    brew services stop postgresql@18      # 不想常驻、省内存时用；下次要用再 start
#    brew services restart postgresql@18
#    brew services list | grep postgresql  # 看 started/stopped

# 2) 建 postgres 超级用户 + ainotes 库（brew 默认只有 momo 角色，没有 postgres）
psql -d postgres -c "CREATE ROLE postgres WITH LOGIN PASSWORD 'postgres' SUPERUSER;"
psql -d postgres -c "CREATE DATABASE ainotes OWNER postgres;"

# 3) 连接串不用改，.env 里就是：
#    postgres://postgres:postgres@localhost:5432/ainotes?sslmode=disable

# 4) 跑 Go 服务
cd /Users/momo/Documents/work/codes/projects/ai-notes/backend-go
go run ./cmd/server
curl http://localhost:8080/health   # 期望 {"status":"ok","db":"up"}
```

### Python AI 服务（本地 venv，不依赖容器）
```bash
cd /Users/momo/Documents/work/codes/projects/ai-notes/ai-service
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # 默认 LLM_PROVIDER=mock，免 key 可跑
uvicorn main:app --reload --port 8000   # 开 http://localhost:8000/docs 试 /summary
```
> venv 坑见 `vscode_setup_ai-notes_20260813.md` 的 8.5 节：先建 `venv` 再 `source`；VS Code 弹"新建虚拟环境"一律拒绝、手动指定 `.venv` 解释器。

---

## 五、常见坑（已踩过，备查）
1. **`docker compose up -d` 报 `unknown shorthand flag: 'd'`** → `docker` 没识别 compose 子命令 = 没装运行时（Desktop/OrbStack/Colima）或装的是 brew 空壳。
2. **Rosetta 架构坑（OrbStack）**：Intel 版 Homebrew 装的 OrbStack 在 Apple Silicon 上启动时报 `must not be running under Rosetta`；GUI 直接弹「CPU wrong，重新下载」。→ 根因是 x86/Rosetta 环境，不是下载错了版本（但官网要**手动选 Apple Silicon** 的 dmg 才对，别用 x86 brew 重装）。
3. **OrbStack 装完 cask 后 `which docker` 显示 `not found` 是正常的** → cask 只链 `orb`/`orbctl`，真正的 `docker` 要首次打开 App 初始化后才注入 PATH；且**必须新开终端**查。
4. **`orb start` 报 VM exited `must not be running under Rosetta`** → 当前终端在 Rosetta 下；从 Finder 双击打开 OrbStack（原生 arm64）绕过，别从 Rosetta 终端启动。
5. **`postgresql@18` 连接报错 "role postgres does not exist"** → brew 默认只有 `momo` 角色，按上面第 2 步建 `postgres` 超级用户即可。
6. **PG 端口**：brew 版默认 `5432`，与 docker-compose 里的 `postgres:16` 端口一致，所以 `.env` 连接串不用改。

### 本轮（2026-08-13 跑 W1）新踩的 3 个坑
7. **`go run` 报 `missing go.sum entry`** → 骨架刚建没拉依赖。跑 `go mod tidy` 补全。
8. **`go mod tidy` 报 `could not create module cache: /Users/momo/go/pkg/mod: not a directory`** → `/Users/momo/go` 本是 GOPATH，却被误建成一个 **0 字节普通文件**，Go 无法在其中建 `pkg/mod`。修复：`mv /Users/momo/go /Users/momo/go.old-emptyfile.bak && mkdir -p /Users/momo/go/pkg/mod`（备份误建文件，建真正目录）。
9. **依赖下载 `dial tcp ... proxy.golang.org i/o timeout`**（公司网屏蔽 Google 源）+ `sum.golang.google.cn` 也连不上** → 改国内代理并关校验：
   ```bash
   go env -w GOPROXY=https://goproxy.cn,direct
   go env -w GOSUMDB=off      # 开发环境可接受；校验库连不上才关
   ```
   之后 `go mod tidy` 顺利拉完所有包（gin / gorm / gorm postgres driver / godotenv 等）。
   > 注：本机 `go version go1.26.5 darwin/amd64`（Intel/Rosetta brew 装的 go，非 arm64）。
10. **`go run ./cmd/server` 首次会编译几十秒**，期间 `/health` 返回空、日志未刷；耐心等，进程起来后 `curl http://localhost:8081/health` 即返回 `{"db":"up","status":"ok"}`（端口已避开被 java 占用的 8080）。

---

## 六、若以后想学 Docker（W6 阶段）· 推荐 Colima
```bash
# 前提：确认公司允许 / 或纯个人；Colima 本身 Apache 2.0 任意商用免费
brew install colima docker docker-compose-plugin
colima start --cpu 2 --memory 2     # 起 Linux VM，可限制资源（内存紧就给小）
docker compose version              # 验证可用
# 然后 backend-go 里的 docker-compose.yml 才能 docker compose up -d
```
- Colima 无 GUI、轻量、许可干净，是公司环境学 Docker 的首选。
- 届时若改用容器 PG，记得 `postgresql@18` 可停掉（`brew services stop postgresql@18`）省内存。

---

## 六·补、Go 服务怎么停（没有 `go stop`）
- **Go 本身没有“关服务”命令**：`go run` 只是“编译 + 像普通程序一样运行”，进程跑起来后 Go 就退场，不持有句柄、不提供 stop 接口（不像 `flutter run` 有带控制台的会话）。
- **前台跑（推荐开发期）**：直接 `go run ./cmd/server`，停服务按 **Ctrl+C**（发 SIGINT，gin 优雅退出）。**不要加 `&` / `nohup`**，否则会留后台幽灵进程占端口。
- **后台进程要手动杀**（OS 级，非 Go 命令）：
  - 查谁占端口：`lsof -i :8081` → 拿到 PID
  - 停掉：`kill <PID>`（正常 SIGTERM）；顽固则 `kill -9 <PID>`（强杀）
  - 一键杀（按命令行关键词，连父 `go run` + 子 `server` 一起干掉）：`pkill -f "cmd/server"`
  - 一行杀端口占用进程：`lsof -ti :8081 | xargs kill`
- **踩过的坑**：W1 验收时曾用 `nohup ... &` 后台起服务留作幽灵进程，导致用户自己 `go run` 报 `address already in use`（:8081 被占）。→ 约定：验服务只用前台 + Ctrl+C，绝不后台残留。

---

## 七、一句话总结
**开发期（W1–W5）：本地 `postgresql@18` + Go + Python venv，零容器、零许可风险、最省内存。Docker/部署 留到 W6，想学时用 Colima（合规、轻量）替代 OrbStack/Docker Desktop。**
