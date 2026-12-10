# macOS 清理自启项（launchd 残留）正确步骤

> 适用：卸载软件后，系统「登录项与扩展」/ 后台仍残留的旧服务项。
> 关键结论：**只删 plist 文件不够干净，必须先 `unload` 再删文件。**

---

## 一、先搞清楚 plist 在哪（两类位置，权限不同）

| 目录 | 级别 | 删除是否需要 sudo | 典型来源 |
|---|---|---|---|
| `~/Library/LaunchAgents/` | **用户级**（仅当前用户） | 不需要 | 用户装的个人软件 |
| `/Library/LaunchAgents/` | 系统级（所有用户） | 需要 sudo | 全局安装的软件 |
| `/Library/LaunchDaemons/` | 系统级**守护进程**（无 UI，开机就跑） | 需要 sudo | 系统服务 / 管控软件 / 远程桌面类 |

> Daemons（守护进程）比 Agents 更"底层"：它不依赖用户登录就跑，通常对应后台服务（数据库、远程控制、虚拟化 helper 等）。

### 定位命令（只读，安全，先跑这个看清楚）
```bash
find /Library/LaunchAgents /Library/LaunchDaemons ~/Library/LaunchAgents \
     -name "*.plist" 2>/dev/null | grep -iE "关键词"
# 例：查 orbstack / teamviewer / hoptodesk 残留
find /Library/LaunchAgents /Library/LaunchDaemons ~/Library/LaunchAgents \
     -name "*.plist" 2>/dev/null | grep -iE "orbstack|teamviewer|hoptodesk"
```

---

## 二、正确清理顺序：先 unload，再删文件

**只 `rm` 文件的后果**：文件删了，但内存里对应进程可能还活着；部分 helper 下次登录还会被别处引用重新注册 → 等于没删干净。

**正确三步（以系统级为例，需 sudo）：**
```bash
# 1) 停掉服务（让系统注销该服务 + 杀掉内存里的进程）
sudo launchctl unload /Library/LaunchDaemons/<名字>.plist

# 2) 再删文件
sudo rm /Library/LaunchDaemons/<名字>.plist

# 3) 注销或重启一次，确认没复活
```
- 用户级（`~/Library/LaunchAgents/`）把 `sudo` 去掉、路径换成 `~/Library/...` 即可。
- 加载用 `launchctl load`，但我们是清理，所以只用 `unload`。

---

## 三、本次实际清理记录（2026-08-13，momodeMac-mini）

### 残留项（均在 `/Library/LaunchDaemons/`，系统级守护进程）
```
dev.orbstack.OrbStack.privhelper.plist      # OrbStack 私有 helper（已卸载 OrbStack）
com.teamviewer.UninstallerHelper.plist      # TeamViewer 卸载助手（TV 主程序已不在）
com.teamviewer.Helper.plist                 # TeamViewer helper
com.hoptodesk.HopToDesk_service.plist       # HopToDesk 远程桌面服务
```

### 执行命令
```bash
sudo launchctl unload /Library/LaunchDaemons/dev.orbstack.OrbStack.privhelper.plist
sudo launchctl unload /Library/LaunchDaemons/com.teamviewer.UninstallerHelper.plist
sudo launchctl unload /Library/LaunchDaemons/com.teamviewer.Helper.plist
sudo launchctl unload /Library/LaunchDaemons/com.hoptodesk.HopToDesk_service.plist

sudo rm /Library/LaunchDaemons/dev.orbstack.OrbStack.privhelper.plist
sudo rm /Library/LaunchDaemons/com.teamviewer.UninstallerHelper.plist
sudo rm /Library/LaunchDaemons/com.teamviewer.Helper.plist
sudo rm /Library/LaunchDaemons/com.hoptodesk.HopToDesk_service.plist
```
清理后建议**重启或注销再登录**，确认这些项不再出现。

---

## 四、安全提醒（动手前看）
1. **公司强制软件别删**：列表里若含远程桌面 / 管控 / 安全类（如公司配的 HopToDesk、TeamViewer 若是 IT 要求），删了可能导致 IT 连不上或触发合规告警。**确认是自己装的、已卸载的残余**才清。
2. **别动系统自带项**：`/System/Library/LaunchDaemons/` 里的是 macOS 自己的，千万别碰。我们只处理 `/Library/`（不含 System）和 `~/Library/`。
3. **优先用软件自带卸载器**：正规软件（OrbStack、Docker Desktop 等）先跑官方卸载流程，往往能自动清掉自己的 launchd 项，比手动干净。
4. **删前可先备份**：`sudo cp <文件> ~/Desktop/` 留个底，万一误删可恢复。

---

## 六、案例：com.github.facebook.watchman.plist（文件监听守护进程）

### 它是什么
- **Watchman** = Facebook/Meta 出品的**文件系统监听守护进程**。监视文件夹，文件一变动就立刻通知开发工具，让「热重载 / 自动重编译」秒级生效。
- 典型依赖方：React Native / Expo / Metro / Jest `--watch` / 各类打包工具。
- **与本项目（ai-notes 后端学习）无关**：Go + PostgreSQL + FastAPI 完全不碰 watchman；纯 Flutter 在 macOS 上用系统原生 FSEvents，也不依赖它。

### 本机实况（momodeMac-mini，2026-08-13）
- 位置：`~/Library/LaunchAgents/com.github.facebook.watchman.plist`（**用户级**，不用 sudo）
- 可执行：`/usr/local/Cellar/watchman/2025.05.26.00/bin/watchman` → 由 **x86/Rosetta 版 Homebrew**（`/usr/local`）安装
- plist 关键字段：`RunAtLoad=true`（登录自启）+ `KeepAlive{Crashed:true}`（崩了自动重启）+ `Nice -5`（略高优先级）；log/sock/state 放在 `/var/folders/.../momo-state/`
- 来源判定：非单一 app 专属，而是被前端/移动端工具共用的底层能力；本机 PATH 含 flutter / Huawei flutter / DevEco-Studio / Node，最可能是 React Native 类项目或曾经 `brew install watchman` 带入。

### 是否要删
- **无害、合法**，仅占用少量内存（守护进程约 20–50MB）。
- 做过 / 会做 **React Native** → 留着（删了 RN 热重载会报错）。
- 只做 **Flutter + Swift + Go 后端学习** → 当前零用处，但留着也基本无感。
- 决策：本例选择**先不删**（用户决定）。

### 如需停掉（用户级，不需 sudo）
```bash
# 稳妥法：先 unload 停掉，保留文件随时可恢复
launchctl unload ~/Library/LaunchAgents/com.github.facebook.watchman.plist
# 彻底删文件（确认无工具报错后再做）：
rm ~/Library/LaunchAgents/com.github.facebook.watchman.plist
# 某工具报 Watchman error 时恢复：
launchctl load ~/Library/LaunchAgents/com.github.facebook.watchman.plist
```
> 原则：对这种「不确定还用不用」的第三方自启项，**先 unload 观察一段，确认无依赖报错再删文件**，比直接 rm 更稳，避免误伤开发工具链。

---

## 五、常见坑
- **「登录项与扩展」里没有 ⓘ / 右键无反应** → 那是系统对「受管理（managed）后台项」的锁定表现，说明是系统级/MDM 部署项，普通用户无右键菜单，属正常，不代表有问题（例：`Orbital Labs, LLC (U.S.)` 这类公司后台项即是如此，勿强行删）。
- **unload 报 "Could not find specified service"** → 服务已停或 plist 路径错，核对 find 出来的真实路径即可。
- **删了又复活** → 多半还有主程序/安装器在跑，或 MDM 策略重新下发；前者清主程序，后者属公司管控，动不了。
