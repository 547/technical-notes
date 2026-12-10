# VS Code 开发环境配置（ai-notes 项目）

> 适用栈：Go 后端 + Python/FastAPI AI 服务 + Flutter 前端 + Docker/PostgreSQL
> 目标：用 VS Code 一个编辑器搞定全部开发、调试、API 测试、数据库查看

---

## 一、必装插件（核心 6 个）

| 插件 | 作用 | 备注 |
|---|---|---|
| **Go** (golang.go) | Go 语言支持：语法、跳转、调试、自动 `gopls` | 装完首次打开 `.go` 会提示装工具，全点 Install |
| **Python** (ms-python.python) | Python 智能提示、调试、虚拟环境识别 | 同时装 **Pylance** 做类型提示 |
| **Pylance** (ms-python.vscode-pylance) | Python 类型检查/补全增强 | 配 Python 一起 |
| **Flutter** (Dart-Code.flutter) | Flutter/Dart 支持（W11 前端用） | 会顺带装 Dart 插件 |
| **Docker** (ms-azuretools.vscode-docker) | docker-compose 高亮、一键启动容器、附加调试 | 看 PG 容器日志很方便 |
| **REST Client** (humao.rest-client) | 在编辑器里直接发 HTTP 请求测接口 | 替代 Postman，文件化可存档 |

## 二、强烈推荐（提效 6 个）

| 插件 | 作用 |
|---|---|
| **GitLens** (eamodio.gitlens) | 看每行谁改的、分支对比，边学边提交神器 |
| **Error Lens** (usernamehw.errorlens) | 把报错直接标在出错的行上，少翻问题面板 |
| **Todo Tree** (gruntfuggly.todo-tree) | 高亮 `// TODO`、`// FIXME`，学习计划里标待办很方便 |
| **Prettier** (esbenp.prettier-vscode) | 前端/配置格式化（Python 用黑、Go 用 gofmt） |
| **DotENV** (mikestead.dotenv) | `.env` 语法高亮（注意别误提交密钥） |
| **SQLite / Database Client** (cweijan.vscode-database-client2) | 图形化连 PostgreSQL，直接看 `notes` 表数据 |

> 数据库插件选 **Database Client** 即可，免费、支持 PG、能连 `localhost:5432`。

## 三、settings.json 配置（增量追加，保留你现有配置）

> **重要**：你已有一份 `settings.json`（含 Dart/FVM/LLDB/各类 AI 工具设置）。
> **不要整段替换**。把下面「新增片段」追加到你现有 json 的平级即可，已有的条目全部保留不动。
> 你现有配置里缺的只是 **Go** 和 **Python** 两个语言块，以及给 **Dart** 显式补一个 `defaultFormatter`。

### 你现有配置里「不用动」的部分（确认保留）
- `[dart]` 整块、`dart.flutterSdkPath`(FVM)、`lldb.*`(iOS 调试)、`files.autoSave: afterDelay`
- `[javascript]`/`[vue]` prettier、`[dockercompose]`/`[github-actions-workflow]` yaml
- `material-icon-theme`、`Lingma/QoderCN/claudeCode/trae` 等 AI 工具设置
- `java.project.*`（Android/Java 残留，无害）

### 需要「新增 / 补一行」的片段（追加到现有 json）

```json
// ===== 后端学习新增：Go =====
"go.formatTool": "gofmt",
"go.lintTool": "golangci-lint",
"[go]": {
  "editor.defaultFormatter": "golang.go",
  "editor.formatOnSave": true,
  "editor.rulers": [100]
},

// ===== 后端学习新增：Python =====
"[python]": {
  "editor.defaultFormatter": "ms-python.black-formatter",
  "editor.formatOnSave": true,
  "editor.codeActionsOnSave": { "source.organizeImports": "explicit" }
},
"python.analysis.typeCheckingMode": "basic",

// ===== Dart：在你现有 [dart] 块里补这一行（其余不动）=====
//   "editor.defaultFormatter": "Dart-Code.dart-code"
```

> Dart 那行是「补进你已有的 `[dart]` 块」里，不是新建块。装了 Flutter 插件后 `Dart-Code.dart-code` 自带，无需额外装。

### 最终「语言块全家福」（核对用）
| 语言块 | defaultFormatter | 来源 |
|---|---|---|
| `[dart]` | `Dart-Code.dart-code` | 本次补 |
| `[go]` | `golang.go` | 本次新增 |
| `[python]` | `ms-python.black-formatter` | 本次新增（需装 Black Formatter 扩展 + `pip install black`）|
| `[javascript]`/`[vue]` | `esbenp.prettier-vscode` | 你原有 |
| `[dockercompose]`/`[github-actions-workflow]` | `redhat.vscode-yaml` | 你原有 |

要点：
- Go 用 `gofmt`、Python 用 `black`、Dart 用官方 formatter，全部保存即格式化。
- `python.analysis.typeCheckingMode: basic` 开基础类型检查，Swift 党对类型敏感会喜欢。
- ⚠️ **坑**：`[python]` 里填 `ms-python.black-formatter` 前，**必须先在扩展商店装好 Black Formatter 扩展**（id `ms-python.black-formatter`）。没装就填这个值，VS Code 会报「值不被接受」——这是扩展 id 不存在，不是 JSON 写错，装扩展即解决。
- 你那条看起来错乱的 `QoderCN.aI Chat.commandAllowlistInAgentMode`（值里混入 `⭐⭐⭐⭐` 等聊天内容）不影响后端开发，可在设置界面搜 `QoderCN` 重置/清空，不处理也无功能问题。

## 四、调试配置（launch.json）

在 `projects/ai-notes/.vscode/launch.json` 建文件（仓库级，团队/你自己复用）：

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Launch Go server",
      "type": "go",
      "request": "launch",
      "mode": "auto",
      "program": "${workspaceFolder}/backend-go/cmd/server"
    },
    {
      "name": "Launch AI service (uvicorn)",
      "type": "debugpy",
      "request": "launch",
      "module": "uvicorn",
      "args": ["main:app", "--reload", "--port", "8000"],
      "cwd": "${workspaceFolder}/ai-service",
      "env": { "PYTHONPATH": "${workspaceFolder}/ai-service" }
    }
  ]
}
```

这样左侧「运行和调试」里能一键断点调试 Go 和 Python，不用记命令行。

## 五、API 测试文件（rest.http）

在 `ai-notes/` 建 `rest.http`，用 REST Client 插件直接发请求：

```http
### 健康检查（Go）
GET http://localhost:8080/health

### AI 摘要（Python，mock 模式免 key）
POST http://localhost:8000/summary
Content-Type: application/json

{
  "title": "Go 入门笔记",
  "content": "今天学了 goroutine 和 channel，并发模型很优雅。"
}
```

保存后在每个请求上方点「Send Request」即可，比开 Postman 快。

## 六、推荐目录打开方式

- **整个 `ai-notes` 当根目录打开**（monorepo）：Go / Python / Flutter 都在一个窗口，跨服务跳转方便。
- Flutter 部分（W11）VS Code 可能会提示「多个 Dart 项目」，在 `settings.json` 加：
  ```json
  "dart.projectRoots": ["frontend"]
  ```
  （等你建了 `frontend/` 目录再加）

## 七、安装一条命令（mac，Homebrew）

编辑器里装好插件后，运行环境也要有：

```bash
brew install go postgresql      # Go + psql 客户端
# Docker Desktop 去官网下（含 docker-compose）
# Python 用系统自带 3.x 即可，虚拟环境用 venv
# Flutter SDK 按官网装（W11 才需要）
```

## 八、踩坑提醒

1. **Go 工具链弹窗**：首次打开 `.go` 文件右下角会问 install tools，全点「Install All」，否则没补全/跳转。
2. **Python 解释器选 .venv**：左下角选 `ai-service/.venv/bin/python`，否则找不到 `fastapi` 包。
3. **Database Client 连 PG**：先 `docker compose up -d` 起库，再连 `localhost:5432`，用户/库名看 `docker-compose.yml`（默认 postgres/postgres/ainotes）。
4. **`.env` 别提交**：装了 DotENV 只是高亮，真实密钥已在 `.gitignore` 忽略，提交前 `git status` 确认无 `.env`。

### 8.5 Python venv 三个常见坑（必看，最容易卡）

**坑 A：`zsh: command not found: pip`**
- 较新 macOS 上系统 Python 只带 `pip3`，没有 `pip` 别名。
- 但若**已激活 venv**，`pip` 就存在（指向 venv 的 Python3），直接用 `pip` 即可。
- 没激活 venv 又要用系统 Python 时才用 `pip3` 或 `python3 -m pip`。

**坑 B：`source: no such file or directory: .venv/bin/activate`**
- 说明 `.venv` 还没建，就直接去激活了——顺序反了。
- 正确顺序（在 `ai-service` 目录内）：
  ```bash
  python3 -m venv .venv        # 先“建”环境（只需一次）
  source .venv/bin/activate    # 再“进”环境（每次新终端都要）
  pip install -r requirements.txt
  pip install black
  ```
- 激活成功后终端提示符前会出现 `(ai-service)` 前缀，看到它才说明进去了。

**坑 C：装依赖时 VS Code 弹窗「是否创建虚拟环境隔离依赖？」**
- 这是 **VS Code 的提示**（它没检测到你已激活的 venv），不是终端报错，不用慌。
- **不要点“创建”**——你已有 `.venv`，让它再建一个会变成两个隔离环境。
- 原因：VS Code 选中的解释器还是系统 Python，不知道你终端里已激活 `.venv`。
- 解决：
  1. 关掉弹窗（不创建）；
  2. `Cmd+Shift+P` → `Python: Select Interpreter` → 选 `./ai-service/.venv/bin/python`；
  3. 指定后弹窗消失，调试/格式化都用这个 venv。
- 验证包装对地方：激活终端里 `pip show fastapi`，看 `Location:` 是否含 `.venv` 路径。

> 记忆口诀：建 `venv`(一次) → 激活(每次) → 再用 `pip`；VS Code 弹“新建”一律拒绝、手动指定 `.venv` 解释器。

---

## 九、最小安装路径（只想先跑起来）

如果今天就想跑 W1，只装这 3 个就够：
1. **Go** 插件
2. **Docker** 插件
3. **REST Client** 插件

Python / Flutter / 数据库插件等用到那一周再装，避免一开始装一堆用不上。
