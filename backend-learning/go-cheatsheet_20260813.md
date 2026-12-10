# Go 学习手册（概念速查 · 面向 iOS 转后端者）

> 面向：有 OC/Swift/Flutter 底子、正在学 Go 做后端的同学。
> 定位：把踩过的概念沉淀成"词典"，遇到陌生术语回来翻。非系统教程。
> 更新：2026-08-13

---

## 一、模块与依赖（对应 Flutter 的 pubspec）
| Go | Flutter | 说明 |
|---|---|---|
| `go.mod` | `pubspec.yaml` | 声明依赖 + 模块名 + Go 版本 |
| `go.sum` | `pubspec.lock`(哈希部分) | 记录精确版本 + 哈希，防篡改/可复现 |
| `go mod tidy` | `flutter pub get` + 删多余 | 补缺依赖 + 清多余，**自动维护别手改** |
| `go get <pkg>` | `flutter pub add <pkg>` | 加单个依赖 |

- **GOPATH 坑**：`/Users/momo/go` 应是 GOPATH 目录。本机曾被误建成 0 字节文件，致 `pkg/mod: not a directory` → 备份误建文件 + `mkdir -p /Users/momo/go/pkg/mod`。
- **代理**：公司网屏蔽 `proxy.golang.org` → `go env -w GOPROXY=https://goproxy.cn,direct`；校验库连不上 → `go env -w GOSUMDB=off`（开发期可接受）。

## 二、运行与构建
| 命令 | 作用 | 类比 |
|---|---|---|
| `go run ./cmd/server` | 编译+运行 cmd/server 包 | 跑入口 |
| `go run main.go` | 指定文件运行 | — |
| `go run .` | 跑当前目录 main 包 | — |
| `go build ./...` | 只编译不运行 | `flutter build` 思路 |
| `go mod tidy` | 整理依赖 | — |

- `go run` **无 `go stop`**：它只是编译+当普通程序跑，跑起来后 Go 退场。停服务靠 **Ctrl+C（前台）或 kill（后台）**。
- **前台跑推荐**：直接 `go run ./cmd/server`，Ctrl+C 优雅退出；别加 `&`/`nohup`，会留后台幽灵进程占端口。
- **后台进程杀法**：`lsof -i :8081` 查 PID → `kill <PID>` / `kill -9`；或 `pkill -f "cmd/server"`、`lsof -ti :8081 | xargs kill`。
  - 注意：`go run` 起父子两进程，真正占端口的是编译后的 `server` 子进程，命令行里可能不含 `cmd/server`，故 `lsof -i :端口` 最准。

## 三、语言心智映射（Swift → Go）
| Swift | Go |
|---|---|
| `struct` | `struct`（值类型，类似） |
| `protocol` | `interface` |
| 异步/await | `goroutine` + `channel` |
| `throw` / `try?` | `value, err := f()`（多返回值显式报错） |
| 可选 `?` | 零值（0/""/nil）约定 + `ok` 惯用法 |
| 闭包 `{ ... in }` | `func` / 匿名函数 |

- Go 没有继承，靠**组合（struct 嵌套）**；错误是值不是异常，函数末位返回 `error`。
- 包（package）即命名空间；`main` 包 + `main()` 函数是可执行入口。

## 四、本项目用到的库
- **gin**：HTTP 框架（路由/中间件）。模式 `GIN_MODE=debug|release`。文档 https://gin-gonic.com/docs/
- **gorm**：ORM（操作数据库）。文档 https://gorm.io/docs/
- **gorm postgres driver**：`gorm.io/driver/postgres`
- **godotenv**：读 `.env`。https://github.com/joho/godotenv

## 五、推荐学习链接（通用参考，非本项目专属）

### 中文资源（按梯队，入门优先）
1. **Go 语言之旅 Tour（中文，可访问镜像）**：
   - https://go-tour-zh.appspot.com/ （原 tour.go-zh.org 常连不上，用这个镜像）
   - https://go.dev/tour/zh-cn/ （官方英文 Tour 的中文版，最稳，推荐首选）
   - 本地离线版：`go install golang.org/x/tour@latest` 后跑 `tour`（不用联网）
   - 边做边学，半天过完基础（变量/struct/interface/goroutine/channel）
2. **Go by Example 中文版**：https://gobyexample-cn.github.io/ —— 代码样例驱动，看例子秒懂（适合有 Swift/Flutter 底子）
3. **《Go 语言圣经》中文版 GoPL**：https://books.studygolang.com/gopl-zh/ —— 系统教材，想吃透类型/接口/并发时翻
4. **Go 语言设计与实现**：https://draveness.me/golang/ —— 深入运行时/调度/内存，进阶用（W3+）
5. **StudyGolang 社区**：https://studygolang.com/ —— 中文文档/博客聚合，搜中文 Go 问题常用
6. **菜鸟教程 Go**：https://www.runoob.com/go/go-tutorial.html —— 语法速查
7. **七米 Go 基础（视频）**：GitHub https://github.com/qcrao/Go-Questions + B站搜「go 语言基础 七米」—— 视频党友好

### 英文权威（最终真相源，配中文一起看）
- **Effective Go（官方）**：https://go.dev/doc/effective_go —— 写出地道 Go 的风格指南
- **Go 官方文档站**：https://go.dev/doc/ —— 总入口
- **Go 官方 Tour（英文原版）**：https://go.dev/tour/ —— 比中文镜像更稳
- **pkg.go.dev（查任意包文档）**：https://pkg.go.dev/
- **gin 文档**：https://gin-gonic.com/docs/
- **gorm 文档**：https://gorm.io/docs/

### 推荐路径
`go.dev/tour/zh-cn`（过基础） → `gobyexample-cn`（回查+练） → 卡概念翻 `gopl-zh`（书） → 进阶看 `draveness`；英文 Effective Go / pkg.go.dev 当权威佐证。

## 六、本机环境确认
- go 1.26.5 darwin/amd64（Intel/Rosetta brew 装，非 arm64）
- 相关文档：env-setup-macos_20260813.md（安装/代理/踩坑）、ai-notes-env-config_20260813.md（本项目 env）
