# uni-app 小程序常用配置 / API / 代码模板速查

> Vue3 + TS + Vite CLI 工程 + Pinia（组合式）。面向已经会写 Flutter/iOS、只缺 uni-app 侧对照信息的读者。

## 1. `pages.json` 常用片段

```jsonc
{
  "pages": [
    { "path": "pages/index/index", "style": { "navigationBarTitleText": "首页", "enablePullDownRefresh": true } },
    { "path": "pages/login/login", "style": { "navigationStyle": "custom" } }
  ],
  "subPackages": [
    // root 是目录名；pages 里的 path 不带 root 前缀；跳转 url 必须带全路径 /root/path
    { "root": "packageOrder", "pages": [{ "path": "pages/list/list" }, { "path": "pages/detail/detail" }] },
    // 独立分包：只在微信端有效，其他端会忽略或直接报错，需要条件编译
    { "root": "packageAct", "pages": [{ "path": "pages/lottery/lottery" }], "independent": true }
  ],
  "preloadRule": {
    "pages/index/index": { "network": "wifi", "packages": ["packageOrder"] }
  },
  "tabBar": {
    "custom": false,                       // true 则走自定义 tabBar 组件（微信端）
    "color": "#999", "selectedColor": "#07C160", "backgroundColor": "#fff",
    "list": [
      { "pagePath": "pages/index/index", "text": "首页", "iconPath": "static/tab/home.png", "selectedIconPath": "static/tab/home-on.png" }
    ]
  },
  "easycom": {
    "autoscan": true,
    "custom": { "^wd-(.*)": "@wot-ui/wot-design-uni/components/wd-$1/wd-$1.vue" }
  },
  "globalStyle": {
    "navigationBarTextStyle": "black", "navigationBarBackgroundColor": "#fff",
    "backgroundColor": "#F5F5F5", "app-plus": { "background": "#F5F5F5" }
  },
  "condition": {                           // 仅开发者工具用的启动页参数，不影响产物
    "mp-weixin": { "current": 0, "list": [{ "name": "订单详情", "path": "packageOrder/pages/detail/detail", "query": "id=1" }] }
  }
}
```

## 2. `manifest.json` → `mp-weixin` 常用片段

```jsonc
{
  "name": " MyApp",
  "appid": "__UNI__XXXXXXX",              // uni-app 的 DCloud appid（App 云打包用）
  "vueVersion": "3",
  "mp-weixin": {
    "appid": "wx1234567890abcdef",        // 微信小程序 appid
    "setting": {
      "urlCheck": false,                  // 开发期 false，上线构建必须 true
      "es6": true, "enhance": true, "postcss": true, "minified": true,
      "minifyWXSS": true, "minifyWXML": true,
      "lazyCodeLoading": "requiredComponents"
    },
    "optimization": { "subPackages": true },
    "usingComponents": true,
    "__usePrivacyCheck__": true,
    "permission": {
      "scope.userLocation": { "desc": "用于展示你附近的门店" }   // 文案会显示在授权弹窗
    },
    "requiredPrivateInfos": ["getLocation", "chooseLocation"],
    "requiredBackgroundModes": [],
    "plugins": {},
    "group": "todo"
  }
}
```
> 编译后 **一定要看 `dist/build/mp-weixin/app.json` 确认字段是否透传**（`lazyCodeLoading` / `optimization` / `__usePrivacyCheck__` 在不同 uni-app 版本上表现不一致）。这是 30 秒的验证，省掉上线后的一小时排查。

## 3. 生命周期

| 层级 | 钩子 | 时机 | Flutter 类比 |
|---|---|---|---|
| 应用 | `onLaunch(options)` | 冷启动一次，**独立分包不触发** | `main()` |
| 应用 | `onShow(options)` | 每次前台（含热启动，**这里要重读 storage**） | `AppLifecycleState.resumed` |
| 应用 | `onHide` / `onError` / `onPageNotFound` / `onUnhandledRejection` | — | — |
| 页面 | `onLoad(query)` | 页面创建，拿到路由参数 | `initState` |
| 页面 | `onShow` | 每次显示（含返回时） | `didShow` |
| 页面 | `onReady` | 首次渲染完成（**非首屏数据请求放这里**） | `build` 首帧后 |
| 页面 | `onHide` / `onUnload` | 隐藏 / 销毁（`onUnload` 不可靠） | `dispose` |
| 页面交互 | `onPullDownRefresh`（要 `stopPullDownRefresh`）/ `onReachBottom` / `onPageScroll` / `onResize` / `onTabItemTap` / `onShareAppMessage` / `onShareTimeline` / `onBackPress` | — | — |

```ts
// Vue3 组合式：从 @dcloudio/uni-app 导入，写在 setup 里
import { onLoad, onShow, onReady, onUnload, onReachBottom, onPullDownRefresh } from '@dcloudio/uni-app'

onLoad((query) => { /* query 已解码；数字要自己转 */ })
onReady(() => { loadComments() })       // 首屏之后的请求
onPullDownRefresh(async () => { await refresh(); uni.stopPullDownRefresh() })
```

## 4. 条件编译语法（写错不报错，静默失效）

```ts
// #ifdef MP-WEIXIN
wx.someWxOnlyApi()
// #endif

// #ifndef MP-WEIXIN
uni.showToast({ title: '非微信端' })
// #endif

// #ifdef MP-WEIXIN || MP-ALIPAY
// #endif

// #ifdef H5 || APP-PLUS
// #endif
```

```css
/* #ifdef H5 */
.h5-only { color: red; }
/* #endif */
```

```html
<!-- #ifdef MP-WEIXIN -->
<button open-type="share">分享</button>
<!-- #endif -->
```

平台标识常用：`APP-PLUS`、`APP-PLUS-NVUE`、`H5`、`MP-WEIXIN`、`MP-ALIPAY`、`MP-BAIDU`、`MP-TOUTIAO`、`MP-QQ`、`MP-KUAISHOU`、`MP-JD`、`MP-LARK`、`MP`（所有小程序）、`VUE3`、`QUICK-WEB-PROMO`。
`uni-app x` 的 uts 语法另有一套（`APP` 端为 `APP-ANDROID`/`APP-IOS`），做小程序用不到。

## 5. API 速查（按用途，★=企业项目高频）

**路由** ★
```js
uni.navigateTo({ url: '/packageOrder/pages/detail/detail?id=1' })  // 栈≤10，不能去 tabBar 页
uni.redirectTo({ url })          // 替换当前页
uni.reLaunch({ url })            // 清栈，登录页跳首页用它
uni.switchTab({ url })           // 只能 tabBar 页
uni.navigateBack({ delta: 1 })
uni.openType                    // 组件式：<navigator open-type=...>
```

**网络** ★
```js
uni.request({ url, method, data, header, timeout, dataType })
const task = uni.request({ ... }); task.abort()              // 需要取消时保留 task
uni.uploadFile({ url, filePath, name, formData })
uni.downloadFile({ url })                                     // 域名白名单：downloadFile
uni.createSocketTask({ url })
```

**存储** ★
```js
uni.setStorageSync(key, value)     // 同步；容量约 10MB/小程序；value 必须 JSON 可序列化
uni.getStorageSync(key)            // 不存在返回 '' 而不是 undefined（判空注意）
uni.removeStorageSync(key); uni.clearStorageSync()
uni.getStorageInfoSync()           // { keys, currentSize, limitSize } —— 排查超限
```

**交互/导航栏** ★
```js
uni.showToast({ title, icon: 'none', duration: 2000 })   // 与 showLoading 互斥，记得 hideToast/hideLoading
uni.showModal({ title, content, confirmText, cancelText, success })
uni.showLoading({ title, mask: true })
uni.showActionSheet({ itemList })
uni.setNavigationBarTitle / uni.setNavigationBarColor / uni.hideHomeButton
```

**开放能力**
```js
uni.login({ provider: 'weixin' })                       // 拿 code → 后端换 openid
uni.getSetting({ withSubscriptions }) / uni.openSetting / uni.authorize({ scope })
uni.requestSubscribeMessage({ tmplIds })                // 必须在点击回调里同步调
uni.previewImage({ urls, current })
uni.chooseImage / uni.chooseMedia / uni.saveImageToPhotosAlbum({ filePath })  // 需相册授权
uni.getLocation({ type: 'gcj02' }) / uni.openLocation / uni.chooseLocation     // 需 requiredPrivateInfos
uni.makePhoneCall / uni.setClipboardData / uni.getSystemInfo / uni.onKeyboardHeightChange
uni.requestPayment({ provider: 'wxpay', ... })          // 参数由后端签名生成，前端不参与签名
uni.canvasToTempFilePath({ canvas }, this)              // 新 API：配合 <canvas type="2d">
uni.createIntersectionObserver / uni.createSelectorQuery().select('#x').boundingClientRect()
```

**查询类（布局计算）**：`uni.createSelectorQuery()` 必须 `.exec()`，且要 `.in(this)` 才在组件作用域内查找 —— 忘 `.exec()` 是最常见的"啥都没返回"。

## 6. 请求封装（uni.request 没有拦截器，自己写）

> 为什么不用 `uni.request(...).then()`：部分 uni-app 版本 resolve 的是 `[err, res]` 数组形式而不是 response 对象，跨版本行为不一致。**统一自己包 Promise，行为可控**（等价于你在 Flutter 里宁可用 Dio 也不用 `http` 裸调）。

```ts
// utils/request.ts
import { useUserStore } from '@/store/user'      // 注意：在函数里调，别在模块顶层调

export type ApiResult<T = unknown> = { code: number; msg: string; data: T }

const BASE_URL: string = import.meta.env.VITE_API_BASE
const TIMEOUT = 15000

type Options = {
  url: string
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  data?: Record<string, unknown>
  header?: Record<string, string>
  auth?: boolean          // 默认 true，带上 token
  silent?: boolean        // true 则不弹错误 toast
  retryOn401?: boolean    // 默认 true
}

// 401 刷新去重：并发多个请求同时 401，只刷新一次
let refreshTask: Promise<string | null> | null = null

function refreshToken(): Promise<string | null> {
  if (!refreshTask) {
    refreshTask = raw<ApiResult<{ token: string }>>({
      url: '/auth/refresh', method: 'POST', auth: false, retryOn401: false,
    })
      .then((r) => { const t = r.data?.token; if (t) useUserStore().setToken(t); return t ?? null })
      .catch(() => null)
      .finally(() => { refreshTask = null })
  }
  return refreshTask
}

function raw<T>(o: Options): Promise<T> {
  return new Promise((resolve, reject) => {
    const header: Record<string, string> = { 'content-type': 'application/json', ...o.header }
    if (o.auth !== false) {
      const token = uni.getStorageSync('USER_TOKEN')
      if (token) header.Authorization = `Bearer ${token}`
    }
    uni.request({
      url: BASE_URL + o.url, method: o.method ?? 'GET', data: o.data, header, timeout: TIMEOUT,
      success: (res) => resolve(res as never),
      fail: (err) => reject(err),
    })
  })
}

export async function request<T>(o: Options): Promise<T> {
  try {
    const res = await raw<{ statusCode: number; data: ApiResult<T> }>(o)

    if (res.statusCode === 401 && o.retryOn401 !== false) {
      const fresh = await refreshToken()
      if (fresh) return await request<T>({ ...o, retryOn401: false })
      await useUserStore().logoutAndRedirect()
      throw new BizError('未登录', 401)
    }
    if (res.statusCode < 200 || res.statusCode >= 300) throw new BizError(`HTTP ${res.statusCode}`, res.statusCode)

    const body = res.data
    if (body?.code !== 0) {
      if (!o.silent) uni.showToast({ title: body?.msg || '请求失败', icon: 'none' })
      throw new BizError(body?.msg ?? '业务错误', body?.code)
    }
    return body.data
  } catch (e) {
    // 网络层错误（域名未配白名单、超时、断网）走这里，日志上报挂在这一层
    if (e instanceof BizError) throw e
    if (!o.silent) uni.showToast({ title: '网络异常，请稍后重试', icon: 'none' })
    throw new BizError((e as { errMsg?: string })?.errMsg ?? '网络错误', -1)
  }
}

export class BizError extends Error {
  constructor(message: string, public code: number) { super(message); this.name = 'BizError' }
}
```

## 7. 路由守卫 / API 拦截（`uni.addInterceptor`）

```ts
// App.vue 的 onLaunch 里注册一次
const NEED_LOGIN_RE = /^\/(packageOrder|packageMine)\//

uni.addInterceptor('navigateTo', {
  invoke(args: { url: string }) {
    const [path] = args.url.split('?')
    if (NEED_LOGIN_RE.test(path) && !uni.getStorageSync('USER_TOKEN')) {
      uni.redirectTo({ url: `/pages/login/login?redirect=${encodeURIComponent(args.url)}` })
      return false          // 返回 false 取消原跳转
    }
    args.url = args.url.replace(/^([^?]*[^/?])$/, '$1')  // 可在此统一补参数/埋点
    return true
  },
  fail: (err) => console.warn('navigateTo fail', err),   // 栈满/路径错都会到这里
})
```
`addInterceptor` 可拦任意 `uni.*` API（`request` 也能拦），等价于 iOS 的 URLProtocol / Flutter 的 Dio interceptor，但**粒度只在 API 调用层**。

## 8. 用户信息 Pinia store（可直接抄的完整版）

```ts
// store/user.ts —— 文件必须在主包，分包 import '@/store/user' 才共享同一实例
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

const K_USER = 'USER_INFO'
const K_TOKEN = 'USER_TOKEN'

type UserInfo = { id: string; nickname: string; avatar: string; roles: string[] } | null

export const useUserStore = defineStore('user', () => {
  const info = ref<UserInfo>(uni.getStorageSync(K_USER) || null)     // 冷启动兜底
  const token = ref<string>(uni.getStorageSync(K_TOKEN) || '')
  let pending: Promise<UserInfo> | null = null                       // 并发去重

  const isLogin = computed(() => !!token.value)
  const nickname = computed(() => info.value?.nickname || '未登录')

  function setToken(t: string) {
    token.value = t
    t ? uni.setStorageSync(K_TOKEN, t) : uni.removeStorageSync(K_TOKEN)
  }

  function set(next: UserInfo) {
    info.value = next
    next ? uni.setStorageSync(K_USER, next) : uni.removeStorageSync(K_USER)
  }

  async function load(force = false): Promise<UserInfo> {
    if (!force && info.value) return info.value
    if (pending) return pending                                       // 多页同时进只发一次
    pending = request<UserInfo>({ url: '/user/profile' })
      .then((d) => { set(d); return d })
      .finally(() => { pending = null })
    return pending
  }

  function patch(p: Partial<NonNullable<UserInfo>>) {
    set({ ...(info.value as object), ...p } as UserInfo)
  }

  function reset() {                                                  // setup store 没有 $reset
    info.value = null; token.value = null; pending = null
    uni.removeStorageSync(K_USER); uni.removeStorageSync(K_TOKEN)
  }

  async function logoutAndRedirect() {
    reset()
    uni.reLaunch({ url: '/pages/login/login' })
  }

  return { info, token, isLogin, nickname, setToken, set, load, patch, reset, logoutAndRedirect }
})
```

```ts
// main.ts
import { createSSRApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'

export function createApp() {
  const app = createSSRApp(App)
  app.use(createPinia())                // 全局唯一一次 → store 是单例
  return { app }
}
```

```vue
<!-- 分包页面里用 -->
<script setup lang="ts">
import { storeToRefs } from 'pinia'
import { onLoad } from '@dcloudio/uni-app'
import { useUserStore } from '@/store/user'

const user = useUserStore()
const { nickname, isLogin } = storeToRefs(user)   // 解构保持响应式；actions 直接 user.load()
onLoad(async () => { if (isLogin.value) await user.load() })
</script>
```

## 9. 库选型（版本一律装最新稳定版，别照抄网上的旧版本号）

| 用途 | 推荐 | 说明 |
|---|---|---|
| UI 组件 | **uni-ui**（官方，兼容性最稳） / **wot-design-uni**（Vue3+TS 体验最好） | uview-plus / uv-ui 也常用。**选型只看：TS 类型完备度、维护活跃度、按需引入、包体积**，别看 star |
| 状态 | **Pinia**（你已用） | 别用 Vuex 新项目 |
| 工程化插件 | `@uni-helper/vite-plugin-uni-pages`（自动生成 pages.json）、`vite-plugin-uni-manifest`、`vite-plugin-uni-layouts`、`@uni-helper/uni-app-types`（组件 TS 类型） | 文件路由 + 类型提示，对从 Flutter 来的人体感提升明显 |
| 请求 | 自封装（见第 6 节）或 `luch-request` | 别引 axios/fetch 库，**小程序端没有 XHR 和 fetch** |
| mock | 在 request 层做开关 + 本地 json | `msw`/`mockjs` 依赖 XHR/fetch，小程序端跑不了 |
| 日期 | `dayjs` | moment 体积大，别引 |
| 校验 | 自写规则或 `zod`（注意体积） | 表单校验量大时优先自写 |
| 类型 | `@dcloudio/types` + `miniprogram-api-typings` | 否则 `wx.xxx` 全是 any |
| 单测 | `vitest` + `@vue/test-utils`，`uni.*` 全局 mock | 逻辑层（store/utils）测试价值最高，UI 层测试性价比低 |
| e2e | `@dcloudio/uni-automator` | 需要开发者工具配合，CI 上慎用 |

```ts
// vite.config.ts 常见形态
import { defineConfig } from 'vite'
import uni from '@dcloudio/vite-plugin-uni'
import UniPages from '@uni-helper/vite-plugin-uni-pages'

export default defineConfig({
  plugins: [
    UniPages({ dir: 'src/pages', exclude: ['**/components/**'], homePage: 'pages/index/index' }),
    uni(),
  ],
  build: { chunkSizeWarningLimit: 500 },
})
```

## 10. 性能清单（按收益排序）

1. **`lazyCodeLoading: requiredComponents`（按需注入）** —— 冷启动收益最大的一项，成本几乎为零。
2. **分包 + `preloadRule`** —— 主包控制在 1.5M 以内；高频路径预下载。
3. **setData 瘦身** —— 列表分页、只更新变化字段（局部路径更新）、别把无关数据塞进 data。开发者工具 AppData 面板看每次 setData 体积。
4. **首屏接口合并 / 骨架屏** —— `onLoad` 只请求首屏，非首屏推到 `onReady` 或滚动到可视区（`createIntersectionObserver`）。
5. **图片** —— CDN + 尺寸裁剪 + `image` 的 `mode` 写对 + `lazy-load`。本地大图是主包超标的头号原因。
6. **长列表** —— 超过 ~50 项就上虚拟列表 / `recycle-view`；避免每项都 `v-if` + 深层组件。
7. **别在 `onPageScroll` / `onShow` 里同步调 `uni.getSystemInfoSync()`** —— 缓存到模块变量或 store。
8. **依赖按需** —— 别 `import _ from 'lodash'`（全量 ~70KB），用 `lodash-es` 具名导入或 `es-toolkit`。
9. **定时器/监听器成对释放**，`onUnload` + `onHide` 都清。
10. **后台「性能监控」看启动耗时分布**，低端 Android 才是真瓶颈机型，别只看手上 iPhone。

## 11. 常用命令

```bash
npm run dev:mp-weixin           # watch 编译，产物 dist/dev/mp-weixin（开发者工具打开它）
npm run build:mp-weixin         # 生产构建，产物 dist/build/mp-weixin
npx @dcloudio/uvm@latest        # 统一升级 uni-app 全家桶版本号（升级前先锁 lockfile 备份）
npx @dcloudio/uvm@latest <ver>  # 切到指定版本
npm i -D sass                   # 用 scss 就必须装，注意与 uni-app 版本匹配
npm run type-check              # vue-tsc
node -e "console.log(require('./package.json').dependencies)"   # 查版本组合
```

**升级 uni-app 的正确姿势**：`@dcloudio/*` 所有包版本必须一致（`uvm` 就是干这个的）。只升 `vite-plugin-uni` 或只升 `pinia` 造成的报错通常表现为"编译产物缺文件"或"运行时 undefined"，排查成本极高。**升版本单独开分支，跑一遍全端构建再合。**
