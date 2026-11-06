# uni-app 小程序开发坑清单（面向 iOS/Flutter 背景）

> 场景：企业级微信小程序，uni-app Vue3 技术栈，状态管理用 Pinia（组合式）。
> 分包、单例、独立分包、web-view 相关结论见文末「第 8 节」，是同一轮讨论沉淀的完整版。

## 0. 先把心智模型对齐

| 你熟悉的 | uni-app / 小程序里的对应物 | 关键差异 |
|---|---|---|
| Flutter widget / SwiftUI View | `<view>` `<text>` `<image>` 内置组件 | 编译到小程序就是原生小程序组件；H5 端退化成 `div/span/img`。**没有 DOM**，`document`/`querySelector` 一律不可用 |
| `flutter_screenutil` / AutoLayout | `rpx`（750 设计稿基准） | `1rpx = 屏宽/750`。没有 `MediaQuery`，安全区要自己写 `env(safe-area-inset-bottom)` |
| `setState` / `@Published` | `setData` / Vue 响应式 | 小程序真正的性能瓶颈在 **setData 数据量**，不是渲染。uni-app 帮你 diff，但大数组照样卡 |
| Provider / Riverpod / Bloc | Pinia | 语法更简单，但要处理「进程被回收」导致的内存态丢失 |
| Dio + Interceptor | 自己封装 `uni.request` | **uni.request 没有拦截器机制**，必须手写；`uni.addInterceptor` 只拦 `uni.*` API（路由、request 也能拦，见速查文档） |
| `#if DEBUG` / flavor | 条件编译 `// #ifdef MP-WEIXIN` | 编译期裁剪，不是运行时判断。**写错注释符号不报错、静默失效** |
| On-Demand Resources / 延迟加载模块 | 分包 `subPackages` | 分包是**发布产物物理拆分**，跨包引用受限，比 Flutter 延迟加载严格得多 |
| App Store Connect 提审 + TestFlight + 分阶段发布 | 微信公众平台「版本管理」：开发版 / 体验版 / 线上版 + 分阶段发布 | 流程一模一样，只是快很多（审核通常几小时到几天） |
| `.p12` 证书 + fastlane | 代码上传密钥 `private.key` + `miniprogram-ci` | 无签名、无 provisioning、Linux agent 就能跑，**比 iOS 打包省事一个数量级** |

## 1. 运行时与架构层

1. **JS 单上下文，一个 App 一份内存**。小程序没有 Flutter 的 isolate 概念，主线程跑逻辑、渲染在另一个进程。所以：单例、模块缓存、Pinia 天然全局共享；反过来说**长任务会卡逻辑层**，几十毫秒以上的同步计算要拆到 `setTimeout` 分批，或使用 worker（微信 worker 支持有限，多数团队不用）。
2. **进程会被系统杀掉，且你察觉不到**。切后台久了被回收 → 下次进来是冷启动，内存态全空。`onHide` 不等于一定会回来。**任何"存在内存里的关键状态"都必须在 `onShow` 有从 storage 兜底重读的路径**，这是 Flutter/iOS 上不太需要操心的事。
3. **`data` 有大小限制，setData 单次传输量约 1MB 上限**（数值以官方为准，实践中 >100KB 就该考虑分页/懒加载）。把长列表全塞进 data 是最常见的白屏/卡顿原因。
4. **页面栈最多 10 层**。`navigateTo` 超限静默失败，必须 `redirectTo` / `reLaunch`。tabBar 页不能用 `navigateTo`。
5. **`onUnload` 不可靠**（尤其 App 端和 `navigateBack` 时序）。资源清理放 `onHide` + `onUnload` 双保险，定时器一定 `clearInterval`，否则跨页面还在跑并继续 setState。
6. **没有原生动画/手势体系**。`uni.createAnimation` 已过时，小程序动画靠 CSS transition / `wx.createAnimation` / `worklet`（无）。复杂手势只能拆页面或用 movable-view。做惯 Flutter 自定义动画的人会觉得倒退。
7. **异步回调里的 setData 会被合并节流**，同一 tick 内多次赋值只触发一次，但跨 tick 各触发一次——列表更新频繁时反而更卡。
8. **`getCurrentPages()` 拿到的页面实例可读写其 data**，跨页传值的土办法。别依赖它做架构（分包/多端下脆弱）。

## 2. Pinia 专项坑

```ts
// ❌ 模块顶层调用 store —— 报 "getActivePinia() was called but there was no active Pinia"
import { useUserStore } from '@/store/user'
const user = useUserStore()          // 此时 app 还没 use(createPinia())
export const foo = () => user.name

// ✅ 在函数体内调用
export const foo = () => useUserStore().name
```

其余要点：

1. **`createPinia()` 全局只调一次**（`main.js`）。分包页面 `useUserStore()` 拿到的是同一实例——前提是 store 定义文件在**主包**且用的是普通分包。
2. HBuilderX 项目 `main.js` 必须 `return { app, Pinia }`（App 端多实例场景要拿得到 pinia）；CLI 项目也建议保持这个写法，跨端一致。
3. **`$reset()` 只有 options 写法的 store 才有**。setup 写法（`defineStore(id, () => {...})`）必须自己实现 `reset()`。企业项目 logout 全靠它，别漏。
4. **setup store 里的 `computed` 依赖链过长会有性能问题**，getters 别返回新数组（每次访问都新建，配合 `v-for` 触发大量 diff）。
5. **`storeToRefs` 只解构 state/getters**，actions 直接拿；解构出来的 ref 改了要经 `$patch` 或 action，直接赋值给 state 对象属性可行但破坏「所有变更可追溯」的团队约定。
6. **持久化插件不能直接用 web 版**（`pinia-plugin-persistedstate` 默认走 `localStorage`/`window`，小程序端没有）。正确做法：自写 adapter 注入 `storage: { getItem: uni.getStorageSync, setItem: uni.setStorageSync, removeItem: uni.removeStorageSync }`，或 `$subscribe` 手动落盘。
7. **持久化不要存 Map/Set/Date/函数/组件实例**。`uni.setStorageSync` 走 JSON 化，Map/Set 会变空对象、Date 变字符串。state 只用 plain object / array / 原始值。
8. **不要把 `canvas` 实例、`VideoContext`、`SelectorQuery` 结果放进 store**。跨页面持有原生对象引用是内存泄漏和「页面销毁后回调炸了」的主要来源。
9. **store 之间循环 import**（user ↔ order 互相 `useXxxStore()` 在顶层）在小程序端会出现 undefined，务必在函数内调用。
10. 用户信息建议 **store 为唯一真源，storage 为镜像**：写 store 的同时写 storage，冷启动时 store 从 storage 初始化。两边都改 = 必然不一致。

## 3. 分包与单例（含前面聊的结论）

### 3.1 方向性规则，一张图记住

```
主包 js / 组件 / 图片  →  任何普通分包        ✅
分包 A               →  主包                 ✅（主包必然已加载）
分包 A               →  分包 B               ❌
主包                 →  分包                 ❌（分包可能未下载）
独立分包             →  主包任何东西          ❌
```

- 普通分包和主包**共用一个 JS 上下文**，模块级单例、Pinia、`getApp().globalData` 全都跨分包生效。
- **冷启动直接落地到分包页也没问题**：用户扫码/点分享卡片直达分包内页面时，微信会先下载并加载主包（`app.js` + vendor）再进分包，所以放主包的 user store 依然可用。
- 微信有「分包异步化」（`require.async` / `usingComponents` 的 `placeholder`），uni-app 支持程度有限，**不要当作依赖共享方案**。

### 3.2 独立分包（`independent: true`）

| 维度 | 普通分包 | 独立分包 |
|---|---|---|
| 依赖主包 | 依赖，进分包先加载主包 | 完全不依赖，可单独运行 |
| 主包 js/组件/图片 | 可用 | **不可用**，必须自带 → 重复打包 |
| App 实例 / `globalData` | 同一个 | **没有主包的**，独立分包不存在 `app.js`，无 `onLaunch/onShow` 应用级生命周期，`getApp()` 拿不到主包实例 |
| 内存单例（模块 / Pinia） | 全局唯一一份 | 各跑各的，`useUserStore()` 是另一份空 state |
| `uni.setStorageSync` | ✅ | ✅ **同一份 storage**（按 appId 隔离，不分包） |
| 启动耗时 | 受主包体积影响 | 只加载自己，秒开 |
| 平台支持 | 各端都支持分包 | **微信独有概念**，支付宝等端需条件编译或忽略 |

> 更正一处早期结论的措辞：独立分包不是"自带 App 实例"，而是**根本没有主包那个 App 实例**，也没有应用级生命周期。`getApp()` 具体返回 undefined 还是空实例与基础库/uni-app 版本有关，落地前实测一次。

**唯一可靠的状态通道**：storage、URL 参数（小程序码的 `scene` 有长度限制，约 32 字符，务必传 ID 而不是 JSON）、一次性凭证。

### 3.3 选型判断树

```
这个分包需要主包的内存状态 / 组件库 / 埋点 SDK 吗？
├─ 需要 → 普通分包（硬拆独立必掉双实例坑）
└─ 不需要 → 是高频外部直达入口、要求秒开、内容独立？
            ├─ 是 → 独立分包
            └─ 否 → 普通分包 + preloadRule 预下载（收益/成本更优）
```

独立分包适合：营销落地页/抽奖页、工具型单页入口、给未登录用户看的投放页。
不适合：canvas 生成分享海报的页面（要商品数据 + 用户信息 + 组件库，硬拆等于复制半个应用）、任何依赖主包鉴权/组件库的页面。

### 3.4 用户信息单例落地形态

- **首选 Pinia store，文件放主包**（`src/store/user.ts`），分包全部 `import '@/store/user'` 引用同一份。
- store 内部做**并发去重**：多个页面同时 `load()` 只发一次请求（`_pending` promise 复用）。
- **写入即落盘**：每次 `set/patch` 同步 `uni.setStorageSync`；`state` 初始化从 storage 读，解决冷启动白屏。
- 校验单例是否真的唯一：模块里导出 `export const INSTANCE_ID = Math.random().toString(36).slice(2)`，主包页面和分包页面各打印一次，一致即共享成立。

### 3.5 分包优化（`optimization.subPackages`）会搬文件

开启后**只被分包 A 引用**的 js 被挪进 A；此时分包 B 再 import 它就变成非法跨包引用。
→ 共享模块（user store、request 封装、常量表）**必须被主包引用一次**（比如在 `App.vue` 或 `main.ts` 里 import），钉它留在主包 common vendor。

## 4. 微信能力与合规坑（企业项目最容易卡住的地方）

1. **拿不到微信昵称头像了**。`wx.getUserProfile` 已废弃，早期代码全要改。现在只有「头像昵称填写能力」：
   ```vue
   <button open-type="chooseAvatar" @chooseavatar="onChooseAvatar">上传头像</button>
   <input type="nickname" placeholder="点击选用微信昵称" v-model="form.nickname" />
   ```
   用户不点就没有，产品要设计成「可选填 + 默认值」，别写「必须授权」的逻辑。
2. **登录是自定义的**。`uni.login` 拿 code → 后端 `code2Session` 换 openid/session_key → **你自己的 session/token**。`session_key` 不能下发给前端，也不能用来直接解密（会失效）。
3. **手机号快速验证**需要**认证的企业主体**，且**按次计费**（有免费额度，资费微信会调整，以「小程序管理后台 → 付费管理」为准）。要提前申请、预算、走审批，别等联调才发现没权限。
4. **订阅消息必须在用户点击回调里同步调用**。
   ```js
   // ❌ await 之后调用，弹窗不出现（用户手势丢失）
   const res = await submitOrder(); uni.requestSubscribeMessage({ tmplIds })
   // ✅ 按钮 handler 里第一时间同步调
   onTap() { uni.requestSubscribeMessage({ tmplIds: [...] }); this.submit() }
   ```
   一次性订阅一次只能发一条；长期订阅仅政务/医疗等特殊类目。用户勾「总是保持以上选择」后不再弹窗，要留重新开启的引导。
5. **用户隐私保护指引**（强制）。后台必须先配置并声明采集的信息类型，否则 `getLocation`、相册、手机号等接口直接返回失败。uni-app 侧：
   - `manifest.json` → `mp-weixin.__usePrivacyCheck__: true`
   - 接隐私弹窗：`wx.onNeedPrivacyAuthorization` / `wx.requirePrivacyAuthorize`，用户点同意前不要调敏感 API。
   - 位置类接口还要在 `requiredPrivateInfos` 声明（`getLocation` / `chooseLocation` / `chooseAddress` 等），并在 `permission` 里写用途文案。
6. **服务器域名五类独立配置**：`request` / `socket` / `uploadFile` / `downloadFile` / `udp`。**必须 HTTPS + ICP 备案**，且修改次数有上限。canvas 里 `drawImage` 网络图、`image` 组件加载图片都受 `downloadFile` 域名约束。开发期在开发者工具勾「不校验合法域名」绕过，**体验版/正式版必须真配**。
7. **iOS 端虚拟商品是审核红线**（会员、课程、虚拟币、打赏）。实物/服务类正常，虚拟支付类目要提前对齐产品方案。
8. **类目与资质**。企业项目常因「实际功能与所选类目不符」被拒；医疗、金融、教育、社交需前置资质材料。
9. **诱导分享/关注**：文案不能出现「分享后解锁」「转发得奖励」。做裂变要改成交互激励（积分）而不是分享门槛。
10. **小程序码 `scene` 长度约 32 字符**，只能传短 ID，不能传 JSON。参数超长是静默截断。
11. **web-view**：
    - **个人主体不支持**，必须企业/组织主体。
    - 需在后台配「业务域名」（HTTPS + 备案 + 根目录校验文件）。
    - **通信单向**：H5 → 小程序只有 `postMessage`，且只在「小程序后退 / 组件销毁 / 分享」这几个时机回传，不是即时；小程序 → H5 没有下行通道，只能改 `src` 重加载。
    - H5 里调不了 `uni.login`/支付/扫码/授权，必须跳回原生页。
    - `web-view` 是原生组件，铺满整页且层级最高，浮层只能用 `cover-view`/`cover-image`。
    - 结论：内容高频改版 + 纯展示 → web-view + H5 省发版省审核；一旦需要登录/领取/支付/埋点，跨 WebView 通信成本会把省下的时间还回去。

## 5. 样式与布局坑

1. **rpx 有最小值取整误差**，1rpx 边框在部分机型渲染成 2px（hairline）。分割线用 `transform: scaleY(.5)` 或直接用 px。
2. **安全区**：`padding-bottom: env(safe-area-inset-bottom)` 在小程序端可用，但 iOS 全面屏 + tabBar 自定义、底部按钮悬浮都需要它；键盘弹起时固定定位按钮会被顶上去，用 `uni.onKeyboardHeightChange` + `adjust-position="{{false}}"` 自己控制。
3. **`position: sticky` 在 scroll-view 内不生效**（老基础库/部分端）。列表吸顶用 `scroll-view` + 手动监听 `scroll`。
4. **`wxss` 里的 `@font-face` 只支持网络地址或 base64**，本地字体文件路径无效。base64 字体膨胀严重（几十 KB 起），优先用系统字体栈。
5. **`wxss` 不能引用本地图片**（背景图必须 base64 或网络图）。图标建议 iconfont 或 SVG（`image` 组件支持 svg 但兼容性需实测，小程序端常出问题）→ 企业项目多数走 CDN PNG。
6. **内置组件行为差异**：`text` 不嵌套块级；`view` 默认无 `display:flex` 需自己写；`image` 必须给宽高否则 320x240 默认值；`scroll-view` 竖向滚动必须给固定高度。
7. **flex 在小程序端的 `min-height` 坑**（部分基础库 `flex:1` 不撑开），保底写 `height:0; flex:1`。
8. **nvue 完全另一套布局**（flex 只能是 column 默认、无继承、样式不能跨文件）。只做小程序就别碰 nvue。

## 6. 工程/构建/依赖坑

1. **动态 `require` 不可用**。`require('./modules/' + name)` 在小程序端直接失败；`import()` 动态加载也只支持静态可分析的路径。从 H5/App 迁代码最阴的一个坑。
2. **`process.env` 运行时不存在**，构建期注入。Vite 下用 `import.meta.env.VITE_XXX` + `.env.development/.env.staging/.env.production`；变量必须以 `VITE_` 开头才会暴露给客户端。**别把密钥写进 env**——小程序包体可被解出来读，任何前端可见的 secret 都等于公开。
3. **`sass` 版本与 uni-app 版本要匹配**，不匹配时报错信息很难读（`Unterminated string` / legacy JS API 弃用警告）。锁死一个团队验证过的版本，`npm ci` 走 lockfile。
4. **node 版本**：uni-app Vue3(vite) 模板要求 node ≥ 18（建议 LTS 20/22，你们环境是 24 也可用）。Jenkins agent 和本机必须一致，否则 lockfile 解析行为差异。
5. **easycom 自动引入**：`pages.json` 里配规则后组件不用 import。踩坑点是 uni_modules 组件路径写错时报 `Component is not found in path "xxx"`，优先查 easycom 规则、大小写、`usingComponents`。
6. **`uni_modules` 是体积大户**。只装实际用到的包，删掉示例页与多语言资源；主包 2M 上限很容易撞。用开发者工具「代码依赖分析」看每个包体积。
7. **包体积上限**（微信，数值会调整，发布前查当前文档）：主包约 2MB、单个分包约 2MB、整包约 30MB。压体积优先级：图片走 CDN → 依赖按需 → 分包 → `lazyCodeLoading: requiredComponents`（按需注入）。
8. **Vue3 + TS 的 `defineProps`/`defineEmits` 泛型写法**要 vite 版本匹配；`<script setup>` 里不能用 `this`，也没有 `mixins`，跨页复用逻辑一律 composable（等价于 Flutter 的 mixin/extension 思维）。
9. **小程序端不支持 `eval`、`new Function`**，靠它做动态模板/规则引擎的方案要换成编译期生成。
10. **`v-for` key 必须稳定唯一**，用 index 时列表插入/删除会渲染错乱（小程序 setData diff 特性放大这个 bug，比 H5 更容易复现）。

## 7. 常见报错 → 定位表

| 报错/现象 | 十有八九是 |
|---|---|
| `Component is not found in path "xxx"` | easycom 规则缺失 / 组件在分包但没配 `usingComponents` / 路径大小写 / uni_modules 未装 |
| `getActivePinia() was called but there was no active Pinia` | 在模块顶层调了 `useXxxStore()` |
| `app.json: 未找到 xxx 页面` | `pages.json` 分包 root 与 path 拼错；path 不要带 root 前缀 |
| `request 合法域名校验出错` | 后台没配 request 域名 / 用了 http / 域名没备案 / 开发工具没勾「不校验合法域名」 |
| `getLocation:fail the api need to be declared in the requiredPrivateInfos` | 没在 `manifest.json → mp-weixin.requiredPrivateInfos` 声明 |
| `errMsg: "can only get result from API within 5 minutes"`（session_key） | session_key 过期，重新 `login` |
| `setData 超过最大长度` | 一次塞了大数组，改分页 + 局部路径更新 |
| 真机白屏、模拟器正常 | JS 语法用了不支持的 ES 特性（勾「ES6 转 ES5」+「增强编译」）/ 分包路径没下载 / 图片域名不在 downloadFile 白名单 |
| 开发者工具正常、真机样式跑偏 | 模拟器是 chromium，真机 iOS 是 WKWebView；flex + 安全区 + 字体的锅 |
| `navigateTo 失败` | 目标 tabBar 页 / 页面栈满 10 层 / 路径缺前导 `/` / 分包页面写成相对路径 |

## 8. 需要你实测确认的点（本文档没验证的部分）

1. 所有**数值限制**（包体积、setData 上限、域名修改次数、手机号计费、提审次数、体验成员数量）都是会变的，写文档时按当前公开资料给的是量级，**上线前以微信官方后台为准**。
2. `lazyCodeLoading`、`optimization.subPackages`、`__usePrivacyCheck__` 在你们锁定的 uni-app 版本里是否透传到产物 `app.json`——编译一次看产物文件即可确认。
3. 分包异步化在你们 uni-app 版本的支持程度，我没有验证，建议不采用。
4. 独立分包里 `getApp()` 的确切返回值随版本变化，若要依赖它请实测。
5. 本文档基于公开机制与常见工程实践，未参考你们实际工程配置。
