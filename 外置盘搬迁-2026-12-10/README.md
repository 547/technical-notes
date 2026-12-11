# 外置盘搬迁记录（2026-12-10）

> 一句话背景：Mac mini 频繁弹「应用程序内存耗尽」，根因是**内置盘满了**（95%，剩 23G）导致 macOS 交换空间（swap）无法扩展，不是内存条不够。外置盘不能当内存用，但把数据搬过去腾出磁盘后弹窗即消失。

## 基本信息

| 项 | 值 |
|---|---|
| 内置盘 | 460G（Macintosh HD） |
| 外置盘 | SanDisk Extreme SSD 500G，APFS 格式 |
| 挂载点 | `/Volumes/SanDiskExtremeSSD` |
| 实测速度 | 写 ~345 MB/s / 读 ~382 MB/s |
| 搬迁后水位 | 95% → 69%（可用 23G → 130G） |

## 迁移方法（全部目录统一流程）

```
rsync 完整复制到外置盘 → 文件数逐一校验一致 → 原件移入废纸篓 → 原路径创建软链接（symlink）指向外置盘
```

所有工具（Gradle/CocoaPods/npm/pub/IDE/Jenkins）路径不变、无感知，实体数据在外置盘。

## 软链接清单（排查问题先看这里）

**开发缓存 → `/Volumes/SanDiskExtremeSSD/DevCache/`：**

| 软链接（原路径） | 指向 | 大小 |
|---|---|---|
| `~/.gradle` | DevCache/gradle | 37G |
| `~/.android/avd` | DevCache/android-avd | 14G |
| `~/.cocoapods` | DevCache/cocoapods | 10G |
| `~/.npm` | DevCache/npm | 6.8G |
| `~/.dartServer` | DevCache/dartServer | 4.8G |
| `~/.pub-cache` | DevCache/pub-cache | 3.4G |
| `~/fvm`（Flutter 多版本 SDK） | DevCache/fvm | 6.8G |

**Documents → `/Volumes/SanDiskExtremeSSD/Documents/`（65G，428,396 个文件）：**

- macOS 系统保护：`~/Documents`、`~/Downloads`、`~/Desktop` 这三个文件夹**本身**不允许移动/替换（终端也 Permission denied），所以采取「文件夹保留在原处，内部子目录逐个搬走 + 原位置放软链接」的方式
- 现在 `~/Documents` 里面全部是指向外置盘的软链接（work、AutomaticWorkflow、flutter_packages 等）
- `~/Downloads`、`~/Desktop` 里的旧内容已清空（副本在外置盘 `Downloads/`、`Desktop/`，校验一致后才清的）

## 已直接删除（原件在废纸篓兜底）

| 目录 | 大小 | 删除理由 |
|---|---|---|
| `~/gradle` | 12G | 2024 年遗留的 GRADLE_USER_HOME（caches 9.6G），全盘无引用，活跃用户目录是 `~/.gradle` |
| `~/.lingma` | 6.3G | 灵码 AI 缓存，近 4 个月零活动、无插件无进程 |
| `~/.jenkins.backup` | 2.6G | 2025-12 的旧备份，活跃 Jenkins（`~/.jenkins`）未受影响 |
| `~/Library/ScreenRecordings` | 1.3G | 2024-12 的屏幕录像 |
| `~/.marscode` / `~/.agent-browser` | 713M / 705M | 数月零活动（先搬到外置盘，后确认删除，含软链接一并清理） |

## 明确没动的

- **微信/企业微信容器 23G**（`com.tencent.xinWeChat` 15G、`com.tencent.WeWorkMac` 8.1G）：**明确不动**。历史数据锁在沙盒里，企微 Mac 版无备份功能、微信 4.1.7 无文件位置选项，搬/清都可能丢聊天记录，详见「微信/企微的重要说明」
- `.agentflow-runner` 8.7G（agentflow 活跃使用，12 月有 6.5 万文件变动）
- `.codex` / `.workbuddy` / `.codebuddy`（AI 工具正在运行，搬了拔盘即失效）
- `.claude`（9.5M，太小不值得折腾）
- `~/.jenkins`（Jenkins 服务正常运行中）

## 应用下载/保存位置设置

| 应用 | 设置方式 | 还原方式 |
|---|---|---|
| Chrome | 已用命令写入：`defaults write com.google.Chrome DownloadDirectory -string "/Volumes/SanDiskExtremeSSD/Downloads"`，重启 Chrome 生效 | `defaults delete com.google.Chrome DownloadDirectory` |
| macOS 截屏 | 已用命令写入：`defaults write com.apple.screencapture location -string "/Volumes/SanDiskExtremeSSD/Desktop"`（已 killall SystemUIServer） | `defaults delete com.apple.screencapture location` |
| Safari | 手动：Safari 设置 → 通用 → 文件下载位置 → 选外置盘 | 同界面改回 |
| 微信（本机 4.1.7） | **Mac 版无「文件保存位置」选项**（找不到的原因是版本没暴露此设置，不是漏查），历史数据无法导出；只能靠 App 内「备份与迁移」整包备份 | 无 |
| 企业微信 | App 内：设置 → 通用 → 文件存储位置，同样会弹授权 | App 内改回 |

### 微信/企微的重要说明（2026-12-10 核实结论，别再按旧说法操作）

**已核实的事实：**
- 本机微信版本 **4.1.7**（`CFBundleShortVersionString`），Mac 版**没有「文件保存位置」设置项**——你找不到是正常的
- 企业微信（WeWorkMac）**Mac 版没有「聊天记录备份/迁移」功能**（只有 Windows 版有），历史数据没有官方导出通道
- 两者都**没有**在默认配置里写死外部路径，历史数据全锁在沙盒容器内

**数据构成（重要，别清错）：**

| 位置 | 大小 | 性质 | 能不能动 |
|---|---|---|---|
| 企微 `Documents/cefcache` | 3.4G | 企微内嵌 Chromium 浏览器数据（Cookies、登录态、`.db`、隐私沙箱） | **不能删**——删了要重登、部分 H5/文档会话丢失，不是死缓存 |
| 企微 `Documents/Profiles` | 4.0G | **聊天记录本体**（主账号占 3G） | **不能搬**——Mac 无备份兜底，搬坏=真丢 |
| 企微 `Library` | 642M | 数据库+配置，与 Profiles 耦合 | **不能动** |
| 微信 `Documents/xwechat_files` | 11G | **聊天记录本体** | **不能搬** |
| 微信 `Library` | 2.9G | 数据库+缓存混合 | **不能清**（与消息体耦合，清了你会有重要记录） |

**结论（最终定论）：**
1. 微信、企业微信的**历史数据一个字节都别动**——搬/清都可能导致聊天记录丢失且无法恢复（微信有重要记录、企微无备份兜底）
2. 两个 App 收发的**新文件**之前通过设置落到外置盘 `Downloads/企业微信`、`Downloads/微信`，存量只是不增长的历史包袱，不动不碍事
3. 微信想腾空间（可选）：用 App 内「设置 → 通用 → 备份与迁移」把重要会话**整包备份**到外置盘，再按需清；但既然有重要记录，最稳是**不碰**
4. **永远不要**对 `~/Library/Containers/...` 做软链接——沙盒 + TCC 下会导致 App 数据错乱

### 企业微信「文件储存位置」改回内置盘（2026-12-10 结论，含纠错）

**先纠正前面的推测（以实证为准，别再按旧说法操作）：**
- ~~默认位置是 `Documents/WeWork Files`~~ → 实测**该目录不存在**；容器内 `Documents` 顶层是 `Profiles`/`cefcache`/`Network`/`GYLog` 等。企业微信是让你**选一个文件夹**，它自己进去建 `WXWork Files` 子目录（外置盘那个就是这样来的）。改回时**选任意内置盘文件夹即可**，不必纠结名字，也不用钻深沙盒路径。
- ~~"一定会有数据迁移、别打断否则危险"~~ → 用户改到外置盘时**确实没有迁移过程**。实证：外置盘只有 1.57 MB 的 2026-11/12 新文件，容器内 2024 年的历史文件纹丝不动 → 改存储位置**只改新文件落点，历史数据不跟着走**。官方文档 FAQ 4 印证：迁移**"目前不支持网络磁盘和移动磁盘"**，往外置盘改时企微直接跳过迁移。
- ~~"恢复默认没用是官方缺陷"~~ → 不准确。官方 FAQ 5 原话："若选择了**虚拟磁盘**，会出现保存成功，重启电脑会恢复到原来设置的路径"，指虚拟磁盘场景，不是普遍缺陷。

**真实机制：**

| 项 | 结论 |
|---|---|
| 改存储位置改的是什么 | 只改**新收发文件/缓存**的落点，历史数据不搬 |
| 往移动盘/网络盘改 | 官方不支持数据迁移，所以没有迁移过程（用户观察正确） |
| 往内置盘改 | **可能**触发一次历史数据复制，产生 `_bak` 文件夹；FAQ 6 说确认无误后可删 `_bak`，**不会丢数据**，不用守着 |
| 聊天记录本体 | 一直在容器内 `WXWork/Data/.../message.db`，跟这个设置无关 |
| 当前状态 | 指到外置盘 `/Volumes/SanDiskExtremeSSD/Downloads/企业微信/WXWork Files`，已落 1.57 MB（几张截图 + 1 个 html，非聊天记录） |

**改回操作**（App 内，一步）：企业微信 → 头像 → **设置 → 存储管理 → 文件储存位置 → 更改** → 选一个内置盘文件夹（如 `~/WeWorkFiles`）→ 确认。有没有迁移都安全。

**改回后**：外置盘那 1.57 MB 可用 rsync 原样合并回内置盘目标目录（安全，不动 App 设置）。

**备注**：该设置路径存在企微加密的内部数据库里（搜遍容器只有文件安全日志含 `SanDisk`，无明文配置），Agent 无法也不应手改，只能在 App 内点。

## 日常使用规则（最重要）

1. **编译、打包、跑 iOS/Android 模拟器期间，外置盘必须插着**——拔盘 = 上述所有路径悬空，构建报错
2. 闲置时拔盘没问题；拔盘期间 `ls ~/Documents` 报错属正常现象，**插回即全部恢复**，不要慌
3. 今天所有原件都在**废纸篓**里：清空废纸篓后空间才真正释放（约 155G）且不可恢复；发现误删可在清空前捞回

## 常见问题排查

**构建/模拟器报「路径不存在」类错误：**
```bash
ls /Volumes/SanDiskExtremeSSD          # 看盘挂没挂载（没挂载就重新插上）
ls -ld ~/.gradle                        # 应显示 -> /Volumes/SanDiskExtremeSSD/DevCache/gradle
```

**看磁盘水位 / swap：**
```bash
df -h /System/Volumes/Data              # 内置盘用量
sysctl vm.swapusage                     # swap 总量/已用
```

**想把某个目录从外置盘搬回内置盘：**
```bash
# 以 ~/.gradle 为例
rm ~/.gradle                                                       # 删掉的是软链接，数据还在外置盘
mkdir ~/.gradle
rsync -a /Volumes/SanDiskExtremeSSD/DevCache/gradle/ ~/.gradle/   # 拷回
# 确认无误后再删外置盘目录
```

**外置盘坏了/换新盘怎么办：**
DevCache 和 Documents 里的数据大部分是可再生缓存（gradle/cocoapods/npm/pub 可重新下载），真正独一份的是 Documents（work 项目代码、AutomaticWorkflow 打包仓库）——**建议对这两个另做备份**，外置盘单盘不是备份。

---
生成于 2026-12-10，WorkBuddy 迁移会话。有问题先翻本文「常见问题排查」，再查软链接清单。
