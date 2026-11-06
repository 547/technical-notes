# uni-app + 微信小程序官方文档入口清单

> 采集时间 2026-11-06。**分两栏**：A 栏是本次搜索逐条命中、可直接点开的页面；B 栏只给站内检索关键词——
> 深层 URL 微信/DCloud 会改版重命名，我不想给你猜出来的地址。凡是要拿去说服同事/写进方案的，点 A 栏的链接原文核对。

## A. 已验证可直达的官方页面

### 微信小程序框架 / 能力

| 链接 | 查什么 | 对应我们踩的点 |
|---|---|---|
| [独立分包](https://developers.weixin.qq.com/miniprogram/dev/framework/subpackages/independent.html) | 独立分包的行为边界：不加载主包、无 `app.js`、`getApp()` 拿不到主包实例、依赖需自带 | 分包双实例、user store 放主包 |
| [小程序框架文档根目录](https://developers.weixin.qq.com/miniprogram/dev/framework/) | 框架总入口（分包加载、性能、组件、API 都从这里进） | 站内检索起点 |
| [协同工作和发布](https://developers.weixin.qq.com/miniprogram/dev/framework/quickstart/release.html) | 开发版 / 体验版 / 线上版三态、成员与权限、发布与回退流程 | 「预览包能不能给测试用」 |
| [头像昵称填写](https://developers.weixin.qq.com/miniprogram/dev/framework/open-ability/userProfile.html) | `chooseAvatar` + `type="nickname"` 的正确做法（`getUserProfile` 已废） | 登录/资料页设计 |
| [微信开发者工具概览](https://developers.weixin.qq.com/miniprogram/dev/devtools/devtools.html) | 工具能力、面板、真机调试、下载入口 | 「能不能不装 IDE」 |
| [miniprogram-ci](https://developers.weixin.qq.com/miniprogram/dev/devtools/ci.html) | CI 上传/预览的官方说明、密钥与配置项 | Jenkins 集成 |
| [miniprogram-ci · npm](https://www.npmjs.com/package/miniprogram-ci) | 版本发布记录、`Project/upload/preview` 参数实况（以这里为准） | 锁版本、看 API 变更 |
| [微信小程序平台运营规范](https://developers.weixin.qq.com/miniprogram/product/) | 诱导分享、虚拟商品、类目与资质等审核红线 | 送审前自检 |

### 版本管理类开放接口（⚠️ 属于「第三方平台」体系，不是自有小程序直连）

| 链接 | 说明 |
|---|---|
| [提交代码审核（openApi / 代商家管理小程序）](https://developers.weixin.qq.com/doc/oplatform/openApi/miniprogram-management/code-management/api_submitaudit.html) | 原文分类是**第三方平台 API**；写明"在调用 commit 接口为小程序上传代码后，可以调用本接口"、"接口应在服务器端调用，不可在前端直接调用" |
| [提交审核（第三方平台 2.0）](https://developers.weixin.qq.com/doc/oplatform/Third-party_Platforms/2.0/api/code/submit_audit.html) | 同一能力的第三方平台文档，凭证是 `authorizer_access_token` |
| [获取体验版二维码（第三方平台 2.0）](https://developers.weixin.qq.com/doc/oplatform/Third-party_Platforms/2.0/api/code/get_qrcode.html) | 体验版二维码接口也在第三方平台体系内 |
| [开放接口文档总览](https://developers.weixin.qq.com/doc/oplatform/openApi/OpenApiDoc/) | 判断"某个接口到底是谁能调的"就看它的分类归属 |

> **结论**：企业自有小程序想 API 自动提审，前置是「开放平台建第三方平台应用 + 自家小程序授权」，成本远大于收益。
> 流水线做到 `ci.upload` + 通知为止，提审和发布留人工。（这条更正了我早前文档里"`/wxa/submit_audit` 可自动"的错误说法。）

### uni-app（DCloud）

| 链接 | 查什么 |
|---|---|
| [uni-app 文档主站](https://uniapp.dcloud.net.cn/) | 编译器版本、CLI 用法、API/组件兼容表的入口 |
| [pages.json 页面路由](https://uniapp.dcloud.net.cn/collocation/pages.html) | `subPackages` / `independent` / `preloadRule` / `easycom` / `condition` 的字段定义 |
| [uni-app 独立分包](https://zh.uniapp.dcloud.io/tutorial/independent-subpackage.html) | uni-app 侧对独立分包的约束与写法（和微信侧对照着看） |
| [uni-app x · 小程序独立分包](https://doc.dcloud.net.cn/uni-app-x/mp/independent-subpackage.html) | uni-app x 分支的同名说明，注意别和 Vue3 版混淆 |
| [微信小程序插件开发](https://uniapp.dcloud.net.cn/tutorial/mp-weixin-plugin-dev.html) | 真要跨包共享代码时的一条退路（把公共逻辑做成小程序插件） |
| DCloud 官方问答：[跨包加载 js 与异步组件](https://ask.dcloud.net.cn/article/41174) | 分包异步化在 uni-app 里的实际支持程度（我评审过结论：**别当依赖共享方案**） |
| DCloud 官方问答：[隐私协议开发实践](https://ask.dcloud.net.cn/article/40700) | `__usePrivacyCheck__` + 隐私弹窗的落地写法，含现成组件 |
| [uni-app snippets（VSCode 插件页）](https://marketplace.visualstudio.com/items?itemName=uni-helper.uni-app-snippets-vscode) | uni-helper 生态的编辑器插件，含 JSON Schema 校验 |

## B. 用站内检索比记 URL 靠谱的主题

深层链接改名频繁，这些直接在各自主站搜索框里敲关键词：

| 想查的 | 在哪个站 | 关键词 |
|---|---|---|
| 条件编译语法与支持的平台 | uni-app 主站 | `条件编译` |
| `manifest.json` 各端字段（含 `mp-weixin` 全量） | uni-app 主站 | `manifest.json 配置` |
| API/组件的**各端兼容性表** | uni-app 主站 | 具体 API 名，如 `requestSubscribeMessage` |
| `setData` 体积 / 长列表 / 启动优化 | 小程序框架文档 | `性能优化` `长列表` `setData` |
| 包体积上限、分包大小限制 | 小程序框架文档 | `代码包大小限制` `分包加载` |
| 隐私接口与 `requiredPrivateInfos` | 小程序框架文档 | `用户隐私` `requiredPrivateInfos` |
| 手机号快速验证组件与计费 | 小程序框架文档 + 后台公告 | `手机号快速验证` |
| 订阅消息（一次性/长期） | 小程序框架文档 | `订阅消息` |
| 域名校验、业务域名、web-view | 小程序框架文档 | `服务器域名` `web-view` |
| 分阶段发布 / 灰度 / 回退 | 公众平台「版本管理」帮助 | `分阶段发布` |
| 各种"什么时候废弃" | 小程序文档 + **微信开放社区公告栏** | `废弃` `调整公告` |
| 报错码含义（如 `40164` IP 白名单） | 微信开放社区 | 直接搜错误码原文 |

## C. 用链接的正确姿势（企业项目）

1. **数字一律现查**：包体积上限、`setData` 上限、域名修改次数、手机号计费、成员名额——文档页和后台会各自调整，写方案时以**当天截图/后台数值**为准，不要引用本文档或任何博客。
2. **接口归属先看分类**：判断"自有小程序能不能调"只看它在文档里挂的目录（`miniprogram/dev/**` = 自有可用；`oplatform/**` 或"第三方平台"分类 = 需要第三方平台资质 + 授权）。这是最容易踩错的一类"看着像能用"。
3. **博客/CSDN/掘金只当线索**，结论必须回到 A 栏官方页原文。本次搜索里排前的结果有大量二手内容，包括明显过期或机器生成的页面。
4. 需要我把某个主题（比如隐私接口、订阅消息、性能面板）的官方页拉下来做落地摘要，告诉我具体哪一页，我抓原文再整理。
