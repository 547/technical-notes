# uni-app 工具链选型 / 调试 / 发版 / Jenkins（小程序）

> 前提：你已有 iOS + Flutter 的 Jenkins 流水线经验（Xcode、签名、蒲公英、企微通知），本文档会拿这套做对照。

## 1. 三个工具不是竞争关系，先分清职责

| 工具 | 职责 | 你是否必装 |
|---|---|---|
| **VSCode** | 写代码、TS/Vue 语言服务、git、格式化 | 主力编辑器 |
| **微信开发者工具** | 小程序**运行时**：模拟器、真机调试、性能与体积面板、上传入口 | **本机必装**（预览/调试只有它有）；**上传和送审都有纯 API 路径，CI 机器不用装** → 见 1.5 |
| **HBuilderX** | DCloud 自家 IDE：内置编译、**App 云打包/证书/wgt 热更新**、uniCloud、可视化 manifest | 只做小程序 → **可以不装**；要做 iOS/Android App → 装上，但仍可只用它的云打包 |
| **CLI（`@dcloudio/uni-preset-vue` vite 模板）** | 用 npm 驱动编译，产物在 `dist/` | **企业项目 + CI 必选** |

### 结论（按你的情况）

```
VSCode（编辑） + CLI（编译，npm script） + 微信开发者工具（预览/调试/上传）
→ 需要发 App 时再装 HBuilderX，且只用来点「发行 → 原生App-云打包」
```

理由：
1. **CI 只能走 CLI**。HBuilderX 有 CLI（`cli compile`）但依赖 GUI 安装、版本黑盒、难以在 Jenkins 上锁版本；`miniprogram-ci` + `npm run build:mp-weixin` 是纯 node，Linux agent 直接跑。
2. **代码评审要能看懂 diff**。HBuilderX 的可视化 `manifest.json`/`pages.json` 编辑器会重排 JSON、写注释、生成 `.hbuilderx/` 目录；多人混用两种工程形态时 diff 噪音很大。
3. **依赖必须锁版本**。HBuilderX 工程没有 `package.json`，编译器版本跟着 IDE 走，升级 IDE = 隐式升级整条工具链（等价于用 Xcode 自带工具链而不是 SwiftPM 锁版本）。CLI 工程 `npm ci` 可复现。
4. **混用是大坑**：同一个仓库一会儿 HBuilderX 编译一会儿 CLI 编译，会出「装了 npm 包但产物里没有」「两个 node_modules」这类问题。**团队内先约定一种，写进 README。**
5. `.gitignore` 补：`dist/`、`.hbuilderx/`、`unpackage/`、`keys/`、`.env.local`。

### VSCode 插件（Vue3 + uni-app）

| 插件 | 作用 |
|---|---|
| `Vue.volar` | Vue3 语言服务。**必须禁用 Vetur**，否则双 LSP 打架 |
| `uni-helper.uni-app-schemas-vscode` | `pages.json` / `manifest.json` 的 JSON Schema 补全与校验（性价比最高） |
| `uni-helper.uni-app-code-snippets` | uni-app 组件/API snippets |
| `uni-helper.uni-helper-vscode` | 文档搜索 |
| `uni-helper.uni-ui-vscode` / `uni-helper.wot-design-uni-vscode` | UI 库组件提示（按你选的库） |
| `dbaeumer.vscode-eslint` + `esbenp.prettier-vscode` + `editorconfig` | 规范 |
| `antfu.iconify` | 图标 |

> **未验证（装之前自己确认）**：网上流传的"微信官方 VSCode 扩展可在 VSCode 里预览/调试小程序"，其可用性与维护状态我没有实测。
> 但有一条是确定的：**任何 VSCode 集成路径底层都是连本机开发者工具的服务端口**（设置 → 安全设置 → 服务端口），
> 不存在绕开开发者工具的 VSCode 调试 —— 小程序运行时只有微信提供。想省掉 IDE 窗口只能用它自带的 `cli` 去驱动它：
> ```bash
> /Applications/wechatwebdevtools.app/Contents/MacOS/cli open    --project dist/dev/mp-weixin
> /Applications/wechatwebdevtools.app/Contents/MacOS/cli auto    --project dist/dev/mp-weixin --auto-compile
> /Applications/wechatwebdevtools.app/Contents/MacOS/cli preview --project dist/build/mp-weixin --qr-format terminal --qr-output qr.png
> ```
> `cli login` 建立的是**IDE 登录态**（会过期、会被本机扫码顶掉），所以 CI 上一律用 `miniprogram-ci` 的密钥制，不要用 `cli upload`。

## 1.5 开发者工具到底能不能不装 —— 按环节拆

结论：**本机必装（观测能力只在它里面有），CI 机器上完全不需要。**

| 环节 | 能脱离开发者工具？ | 替代方案 |
|---|---|---|
| 编码 / 类型检查 / lint / 格式化 | ✅ | VSCode + `vue-tsc` + ESLint |
| 本地跑起来看效果（模拟器） | ❌ | 无替代，运行时由 IDE 提供 |
| 真机调试 2.0（断点连真机） | ❌ | 只能在 IDE 内发起 |
| AppData / setData 体积分析、代码依赖分析、体验评分 Audits | ❌ | **IDE 独有，CI 拿不到这些数据** |
| 单元测 / 组件测 | ✅ | `vitest` + `@vue/test-utils`；组件级 `miniprogram-simulate`（jsdom 模拟，非完整运行时） |
| 构建 | ✅ | `npm run build:mp-weixin` |
| 上传代码包 | ✅ | `miniprogram-ci`（private.key + node，Linux 可跑） |
| 预览二维码 | ✅ | `ci.preview` |
| 体验版二维码 | ✅ | 后台「版本管理」里直接查看/下载固定体验版码，与 IDE 无关 |
| 提交审核 | ⚠️ **不是自有小程序能直接调的** | 见下方「想全自动提审要先跨的门槛」 |
| 查审核状态 / 撤回审核 | ⚠️ 同上 | 同上 |
| 发布上线 | ⚠️ 同上 | 同上；即使打通，也建议人在后台点发布或分阶段放量 |
| 后台配置（域名白名单 / 类目 / 隐私指引 / 成员 / 上传密钥 / 错误日志） | ✅ | 微信公众平台**网页**，与 IDE 无关 |

离不开 IDE 的只有三件：**日常改码看效果、真机断点、性能与体积面板**——正好是开发效率里最值钱的部分，所以别指望"纯 VSCode 流"。

### 想全自动提审要先跨的门槛（本文档早期版本的更正）

> 我先前在这里写过「`POST /wxa/submit_audit`、`/wxa/release`、`GET /wxa/get_qrcode` 可以 API 自动」。**这个说法不成立**，
> 已按官方页面核对：提交审核接口现在归在**微信开放平台 →「第三方平台 API / 代商家管理小程序」**体系下，
> 页面明确写"在调用 commit 接口为小程序上传代码后，可以调用本接口"，并要求"接口应在服务器端调用，不可在前端（小程序、网页、APP 等）直接调用"。
> 也就是说它面向**服务商代商家运维**的场景，凭证是 `authorizer_access_token`，不是自有小程序的 `access_token`。

所以企业自有小程序要做全自动提审，前置成本是这样的：

1. 在微信开放平台**创建第三方平台应用**（代小程序实现业务），需要资质并通过审核；
2. 让自家小程序**授权**给这个第三方平台，拿到 `authorizer_refresh_token` 并安全保存、定期刷新 token；
3. 之后才能调用 `submit_audit` / 查审核状态 / 撤回 / 发布这一组接口。

代价远大于收益（提审本身在后台只是点几下），**结论：流水线做到 `upload` + 通知就停，提审和发布留人工。**
如果你的公司已经有第三方平台（比如做服务商/多小程序分发），那这套接口才值得接。

顺带留下两条与登录后端仍然相关的服务端调用要点（`code2Session` 那类自有小程序 API 用得上）：

1. 取 token 用 `POST /cgi-bin/stable_token`（**别用 `GET /cgi-bin/token`**，后者多实例会互相踢掉），约 2 小时有效、要自己缓存。
2. **调用方出口 IP 必须加进后台「开发设置 → IP 白名单」**，否则取不到 token（报 `40164`）；Jenkins 走 NAT/代理时加的是公网出口 IP。
3. `AppSecret` 与 `private.key` 同级对待：只放 Jenkins 凭据 / 后端配置中心，不进仓库、不打日志、绝不下发到前端。

### E2E 的唯一硬约束

`@dcloudio/uni-automator` / `miniprogram-automator` 的实现方式是**启动开发者工具并以 `--auto` 驱动它**，而开发者工具只有 Windows/macOS。
→ 小程序 E2E 必须跑在 mac agent 上，且该机要常驻 GUI + 登录态。性价比远低于 iOS 的 XCUI。
**建议：小程序侧只做单测 + 包体积门禁，E2E 先不上。**

## 2. 工程初始化与目录

```bash
# 只用这个方式建工程（CLI），不要用 HBuilderX 的可视化新建
npx @dcloudio/uvm@latest                     # 版本管理工具（可选）
npm create @dcloudio/uni-app@latest my-app   # 选 vue3 + ts + vite
cd my-app && npm i
```

`package.json` 关键脚本（vite 模板自带）：

```json
{
  "scripts": {
    "dev:mp-weixin": "uni -p mp-weixin",
    "build:mp-weixin": "uni build -p mp-weixin",
    "dev:h5": "uni",
    "type-check": "vue-tsc --noEmit"
  }
}
```

产物目录（**微信开发者工具要打开这个目录，不是源码根目录**）：

```
dist/dev/mp-weixin      ← npm run dev:mp-weixin   （watch，带 sourcemap）
dist/build/mp-weixin    ← npm run build:mp-weixin （产物压缩，上传用这个）
```

```
src/
  main.ts            # createSSRApp + createPinia（只这一处）
  App.vue            # 应用级生命周期；在这里 import 一次共享模块，把 vendor 钉在主包
  pages.json         # 路由/分包/tabBar/条件编译（对应小程序 app.json）
  manifest.json      # appid、各端配置、权限声明（对应 project.config.json + app.json）
  env.d.ts / .uni-app-types
  store/             # Pinia —— 只放主包
  utils/             # request 封装、常量、工具 —— 只放主包
  components/        # 全局组件
  pages/             # 主包页面
  packageOrder/      # 分包：root = packageOrder，pages 内路径不带 root 前缀
  static/            # 静态资源（会打进包，大图一律 CDN）
```

## 3. 调试

### 3.1 日常回路（等价于 Flutter hot reload 的位置）

```
VSCode 改代码 → dist/dev/mp-weixin 自动重编（vite watch，通常 1~3s）
             → 微信开发者工具「文件保存时自动编译」自动 reload 模拟器
```

开发者工具设置里必勾（项目设置）：
- 文件保存时自动编译小程序
- 不校验合法域名（仅开发期；体验版前必须关掉验一次）
- ES6 转 ES5 + 增强编译
- 启用多核心编译

### 3.2 各面板干什么用

| 面板 | 用法 | 对标你熟悉的 |
|---|---|---|
| Console | `console.log`，可 filter；错误栈点开进 Sources | Flutter debug console |
| Sources | **支持断点**（需 dev 模式带 sourcemap）。`dist/dev/mp-weixin` 下能看回源码 | Chrome DevTools / Xcode LLDB |
| Network | 看 request 是否被域名校验拦、耗时、header | Instruments Network |
| AppData | 实时看 **data / setData 次数与体积**、storage。**列表卡顿先看这里** | 最有价值的面板，Flutter 无对应 |
| Storage | 看/改 `uni.setStorageSync` 内容 | UserDefaults 面板 |
| Audits / 体验评分 | 自动生成性能与体验建议、包体积问题 | Xcode Metric Organizer |
| 代码依赖分析（详情 → 本地设置） | **每个包/分包体积、模块归属**。分包优化是否生效就看它 | Link Map File |
| Sensor / 位置模拟 | 伪造 GPS | 模拟器 Location |

### 3.3 真机

- **预览**（扫码，开发版，只有项目成员可用）：改完即时生效，适合日常。
- **真机调试 2.0**：本机 DevTools 连真机，**可断点、可看网络、能复现只在线上出现的问题**（键盘遮挡、iOS 渲染、性能）。优先用它而不是加一堆 log。
- **远程调试**：体验版/线上版可开 `wx.setEnableDebug({enableDebug:1})` 或在后台开实时日志。
- **体验版**：上传后在后台设为体验版，二维码给非开发同事（体验成员需在「人员管理」里加，人数有上限）。

**模拟器 ≠ 真机**，和 iOS 模拟器一样的教训：键盘弹起顶页面、`position:fixed` + 安全区、`scroll-view` 弹性、`input` focus、长列表帧率、iOS 上的 WKWebView 渲染差异——**关键页面上真机验一遍**。

### 3.4 日志与线上监控（企业项目必备，别等出事再补）

1. **实时日志**：`uni.getRealtimeLogManager?.()`（对应 `wx.realtimeLogManager`）把关键链路打到公众平台「开发管理 → 运维中心 → 实时日志」。有配额，用完会被限，只打 error 与关键节点。
2. **错误上报**：`App()` 里挂 `onError` / `onUnhandledRejection` / `onPageNotFound`，加上 request 失败统一上报。
3. **微信后台自带**：「错误日志 / 性能监控 / 崩溃」，能看基础库版本分布、启动耗时分布。**上线第一周天天看**。
4. **APM**：阿里云 ARMS 小程序 SDK / 神策 / GrowingIO，看你们公司现有埋点体系，优先复用。
5. **本地日志开关**：包一层 `logger.info/warn/error`，用 `import.meta.env.DEV` 关 log，避免生产把用户数据打出来（隐私合规红线）。

## 4. 发版

### 4.1 版本三态（照 TestFlight 的心智模型套）

| 形态 | 谁能访问 | 怎么产生 |
|---|---|---|
| 开发版 | **仅项目成员**（管理员 + 开发者） | 两条不同路径：① 预览动作（IDE 预览 / `cli preview` / `ci.preview`）出**临时二维码**，不写进后台版本列表；② `upload` 上传的包才进「开发版本」列表 |
| 体验版 | 项目成员 + 体验成员 | 后台把某个已上传的开发版本**设为体验版**（同一 appid 只有一个槽位） |
| 线上版 | 所有用户 | 提交审核 → 通过后发布（可分阶段放量） |

> 术语提醒：微信官方**没有"预览版"这个形态**，"预览"只是产生开发版临时包的动作。口语里的"预览版"= 那个扫码即开、有效期很短的开发版包。

流程：
```
build → ci.upload（带版本号 + 描述）→ 后台验证体验版
      → 后台提交审核（人工；API 自动化属于第三方平台体系，见 1.5）→ 审核通过
      → 发布：全量 release 或 分阶段发布（按百分比灰度）
      → 出问题：版本管理里「回退」到上一个线上版本
```

### 4.2 开发版（预览包）vs 体验版 —— 提测该用哪个

| 维度 | 开发版 / 预览包 | 体验版 |
|---|---|---|
| 二维码 | 临时码，**有效期很短**（几十分钟量级），每次预览可能变 | **固定码**，可长期贴群里/文档里 |
| 可访问人 | 仅项目成员；**体验成员扫了提示无权限** | 项目成员 + 体验成员 |
| 版本可回溯 | 否，下次预览就顶掉 | 有限——只有当前一个，设新的顶掉旧的 |
| 进后台版本列表 | 预览动作不算，`upload` 才算 | 由 upload 的版本设来 |
| 适用 | 开发自测、给产品看一眼某个改动 | 提测、回归、验收、对外演示 |

**结论：不要拿预览包给测试团队。** 三个硬阻塞：
1. 测试同学通常是体验成员，**开发版根本打不开**；
2. 二维码短命，每个用例都要找开发重新出码；
3. 包被悄悄顶掉后 bug 归属说不清，回归没有基线。

正确路径：`CI 上传 → 测试负责人自己在后台「设为体验版」→ 扫固定体验版码`。
**「设为体验版」必须下放给测试负责人**（项目成员权限即可），否则每次提测都卡在等人操作。

配套实操：
- 测试负责人装微信内的 **「小程序助手」**，手机上就能看开发版本列表、切体验版，不用开电脑进后台。
- 设体验版时填**指定页面路径 + 参数**，测试直达深层页，省掉每次从首页点十步。
- 开发版/体验版右上角有形态水印，胶囊菜单里可「打开调试」起 vConsole；线上问题走 `wx.setEnableDebug` + 后台实时日志。

**并行提测的真问题**：一个 appid 只有一个体验版槽位，两条分支同时提测必然互相顶掉。解法按成本排序：
1. 约定提测节奏，同一时刻只有一个体验版（最便宜，先把串行流程跑顺）；
2. **多 appid**（dev / stage / prod 各一个，必要时给测试再开一个）——彻底解决，代价是域名白名单、隐私指引、类目、上传密钥每套都要各配一遍；
3. `ci.upload` 的 `robot` 参数**只标记上传来源**，不会多出体验版槽位，解决不了并行问题。

两类成员数量都有上限（数字以后台「成员管理」为准；项目成员名额少、权限高，体验成员名额宽松），所以"把测试全加成项目成员"不是可持续方案。

### 4.3 `miniprogram-ci`（官方 node 包，取代手动点上传）

前置（公众平台 → 开发管理 → 开发设置）：
1. **小程序代码上传 → 生成上传密钥**，下载 `private.<appid>.key`。**不进 git**，放 Jenkins credentials。
2. 决定是否开启「IP 白名单」。开了就必须把 CI 出口 IP 加进去（内网 Jenkins 走 NAT/代理时注意实际公网 IP）。
3. AppID 与密钥一一对应，多套环境多个 appid 就多个 key。

```js
// scripts/mp-upload.mjs
import ci from 'miniprogram-ci'

const appid = process.env.WX_APPID
const project = new ci.Project({
  appid,
  type: 'miniProgram',                            // 小程序；插件是 plugin
  projectPath: 'dist/build/mp-weixin',            // 产物目录，不是源码
  privateKeyPath: process.env.WX_KEY_PATH,        // 从凭据注入
  ignores: ['node_modules/**/*'],
})

const uploadResult = await ci.upload({
  project,
  version: process.env.BUILD_VERSION,             // 自己维护的版本号字符串
  desc: process.env.BUILD_DESC,                   // 会显示在后台版本列表，写清「改了啥 + 谁改的」
  robot: Number(process.env.CI_ROBOT ?? 1),       // 1~30，多台 CI 并发时区分
  setting: {
    es6: true, enhance: true, minified: true, postcss: true,
    urlCheck: false,                              // 生产必须 true（校验合法域名）
    lazyCodeLoading: 'requiredComponents',
  },
  onProgressUpdate: (p) => console.log('[ci]', p),
})
console.log('uploaded', uploadResult)

// 预览码（开发版二维码，临时用；体验版二维码走后台设置）
const qrcode = await ci.preview({ project, scene: 'pages/index/index', copyRetryCount: 2 })
```

注意：
- **uni-app CLI 工程不需要 `ci.buildNpm`**（那是给原生小程序用 `node_modules` 的；vite 已经把依赖打进 vendor）。
- **提审/发布不要指望 `miniprogram-ci` 或自有小程序的服务端 token**：`ci` 只覆盖上传与预览；提交审核那一组接口属于第三方平台体系，要建第三方平台应用并让小程序授权才能调（详见 1.5）。所以流水线终点就是 `upload` + 通知，提审按钮留给人点。
- 后端服务调用自有小程序 API（`code2Session` 等）时，用 `client_credential` 换的 `access_token` **全局唯一，多实例会互相刷掉**，要集中缓存（Redis 或稳定 token 接口 `/cgi-bin/stable_token`）。

### 4.4 审核前自检清单

```
□ 类目与实际功能一致；需要的资质材料齐（营业执照/行业许可）
□ 《用户隐私保护指引》已配置并声明所有采集项（位置/相册/手机号/昵称头像）
□ 服务器域名五类全部配置，且体验版在关闭「不校验合法域名」下跑通
□ requiredPrivateInfos / permission 文案与后台一致
□ 提供测试账号（后台「版本管理 → 审核信息」里填），且账号能进到有内容的页面
□ iOS 无虚拟支付引导；无诱导分享文案
□ 所有页面有内容、无空壳页；首屏不白屏
□ 体验版在 iOS + Android 真机各跑一遍主流程（登录/支付/授权/分享）
□ 版本号 + desc 规范（例如 vX.Y.Z-20261106-需求单号）
□ 灰度计划：分阶段发布比例与观察指标（错误率、启动耗时、转化）
```

## 5. Jenkins：建议用，但边界划清楚

### 5.1 结论

**用。** 而且比你的 iOS/Flutter 流水线简单得多——**没有 Xcode、没有签名、没有证书链、Linux agent 就能跑**。

建议边界：

| 阶段 | 自动化 | 原因 |
|---|---|---|
| install / lint / type-check / test | ✅ | 纯 node |
| build:mp-weixin | ✅ | 纯 node |
| 包体积检查与告警 | ✅ **强烈推荐**，主包 2M 是硬墙，早拦比打包失败早知道 | 脚本解析产物目录 |
| `ci.upload` 上传代码包 | ✅ | 官方 CI 包。注意产出的是**开发版本**条目，体验版槽位不会自动切换（见 5.3 第 9 条） |
| 体验版二维码 + 变更说明推企微 | ✅ | 复用你现有的企微通知 |
| 提交审核 | ❌ 手动（后台点） | 提审/发布那组接口属于**第三方平台体系**，自有小程序直连不上（见 1.5）；而且 desc、测试账号信息本来就要人写 |
| 发布 / 分阶段放量 | ❌ 手动 | 影响线上用户，必须人在环 |
| 回滚 | ❌ 手动（但把入口和步骤写进 runbook） | 同上 |

### 5.2 流水线骨架

```groovy
pipeline {
  agent { label 'node22' }                 // 与本地一致的 node 大版本
  options { timestamps(); disableConcurrentBuilds() }
  parameters {
    choice(name: 'APP_ENV', choices: ['development', 'staging', 'production'])
    string(name: 'BUILD_VERSION', defaultValue: '', description: '留空则自动 git describe')
    string(name: 'BUILD_DESC', defaultValue: '', description: '后台版本列表显示')
    booleanParam(name: 'UPLOAD', defaultValue: true)
  }
  environment {
    NPM_CONFIG_REGISTRY = 'https://registry.npmmirror.com'
    CI_ROBOT = "${env.NODE_NAME?.take(4) ?: '1'}"
  }
  stages {
    stage('Prepare') {
      steps {
        script {
          env.BUILD_VERSION = params.BUILD_VERSION ?: sh(
            script: "git describe --tags --always", returnStdout: true).trim()
          env.WX_APPID = ["development":"wx_dev_appid",
                          "staging":"wx_stage_appid",
                          "production":"wx_prod_appid"][params.APP_ENV]
        }
      }
    }
    stage('Install')     { steps { sh 'npm ci' } }
    stage('Type check')  { steps { sh 'npm run type-check' } }
    stage('Lint')         { steps { sh 'npm run lint' } }
    stage('Build')       { steps { sh "npm run build:mp-weixin --mode ${params.APP_ENV}" } }
    stage('Size gate')   { steps { sh 'node scripts/size-check.mjs --max-main-mb 1.9' } }
    stage('Upload') {
      when { expression { params.UPLOAD } }
      steps {
        withCredentials([file(credentialsId: "wx-mp-key-${env.WX_APPID}", variable: 'WX_KEY_PATH')]) {
          sh 'node scripts/mp-upload.mjs'
        }
      }
    }
  }
  post {
    always  { archiveArtifacts artifacts: 'dist/build/mp-weixin/**', fingerprint: true }
    success { sh 'node scripts/notify-wecom.mjs ok' }
    failure { sh 'node scripts/notify-wecom.mjs fail' }
  }
}
```

`scripts/size-check.mjs` 思路：递归统计 `dist/build/mp-weixin` 下主包目录 vs 各分包 root 目录的字节数，超阈值 `process.exit(1)`。这样"主包塞了大图/大依赖"会在 PR 阶段就被拦，而不是上传时才发现超 2M。

### 5.3 会踩的 CI 专属坑

1. **`--mode` 不生效时**：uni CLI 对 vite `--mode` 的透传在部分版本有差异。退路是显式传环境变量：`VITE_APP_ENV=staging uni build -p mp-weixin`，并确保 `NODE_ENV=production`（否则产物不压缩）。构建后 `grep` 一下产物里的 `VITE_API_BASE` 值确认真的替换了——这一步放进流水线当断言。
2. **凭据**：`private.key` 用 Jenkins `file` 凭据（不要写进 env 字符串），`keys/` 目录进 `.gitignore`，密钥定期轮换。
3. **IP 白名单**：开启后 CI 出口 IP 不在名单 → 报 `invalid ip`。固定 agent 或固定代理出口，把公网 IP 加进后台。
4. **多套小程序 = 多 appid**：`development/staging/production` 建议是三个独立小程序 appid（而不是同一 appid 覆盖上传），否则体验版会互相顶掉、测试同学和线上用户看到的是同一个包。**企业项目最常见的混乱来源**。
5. **node_modules 缓存**：`npm ci` + Jenkins node_modules 缓存目录按 lockfile hash 做 key；uni-app 编译对 node_modules 敏感，缓存坏了排查半天，宁可慢也别乱。
6. **构建产物要归档**：出问题能回看那次上传的包到底是什么（对应 iOS 归档 dSYM 的习惯）。
7. **小程序没有"增量上传"**：每次都是整包（含分包）上传，构建时长 ≈ vite 编译时长，1~3 分钟正常，别指望像 ipa 那样很久。
8. 微信开发者工具在 CI 上**完全不需要**（GUI，且需要登录态）。任何"要在 Jenkins 里 open 微信开发者工具"的想法都是多余的。
9. **`upload` 成功 ≠ 测试能拿到新包**。上传只在后台「开发版本」列表里加一条，**体验版槽位不会自动切换**；自动切版需要「版本管理」那组接口，而它属于第三方平台体系、自有小程序直连不上（见 1.5）。所以这一步只能人工：电脑后台点，或手机「小程序助手」切。流水线通知措辞要写成"新开发版本 vX.Y.Z 已就绪，请测试负责人切体验版"，而不是"已提测"。

### 5.4 与现有移动端流水线的关系

你已经有 iOS/Flutter 的 Jenkins + 蒲公英 + 企微通知。小程序这边：
- **不要走蒲公英分发**。蒲公英是 App 包分发；小程序的对应物是「体验版二维码 + 体验成员」。
- 企微通知复用同一套机器人，卡片内容：appid/环境、版本号、**后台那张固定体验版二维码**（长期不变，可以配成固定图片链接）、本次变更 commit 列表、包体积、以及一句"新开发版本已就绪，请测试负责人切体验版"。
  `ci.preview` 出的预览码只发给开发自己看真机——它是短命临时码，而且体验成员打不开（见 4.2），**不要贴进提测通知**。
- Jenkins job 结构建议平行新增（`mp-weixin-dev/stage/prod`），不要塞进 App 的 job——触发时机和审批人完全不同。

## 6. 一句话建议汇总

> VSCode 写、CLI 编译、微信开发者工具跑和传、Jenkins 只做 build+upload+通知、发布留给人。HBuilderX 只在你决定发原生 App 的那天再装。
