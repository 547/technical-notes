# 通知机制与 Bot 502 排查（2026-12-09）

## 设置位置
- **工作流通知事件**：工作流编辑器 → 通知配置（前端 `web/app/notification-editor.js`），数据存在 `workflows.payload.notifications[]`，每条绑定含 `botId / scope / events[]（succeeded|failed|waiting）/ contentMode / template`。事件漏勾只会导致"该事件不通知"，不会报错。
- **Bot 本体**（ID/Secret/接收会话）：平台机器人管理页；库表 `notification_bots`（channel / external_app_id / credential_version 等），凭据版本号 `credential_version` 变更会触发重新验证。

## Bot 测试报 502 的真相
- **502 是平台自己包装的**：`internal/httpapi/notifications.go` 的 `providerError()` 把企业微信 provider 错误统一 `c.JSON(502, {"error", "code"})` 返回，不是网关/网络故障。
- 根因看返回的 `code`（也是企微 errcode），平台 `internal/notification/provider.go failure()` 给出了对照：
  | code | 含义 | 处理 |
  |---|---|---|
  | 850002 | 机器人从未授权「消息」能力 | 创建者在企微「工作台→智能机器人→对应机器人→授权管理」授权，部分企业需管理员审批 |
  | 850003 | **消息使用权限已过期**（授权过、后来失效） | 创建者重新授权 |
  | 851009 | 授权已提交等管理员审批 | 等 |
  | 853004 | 凭据/访问令牌失效 | 重新验证 Bot ID/Secret（平台会自动刷新一次再试） |
- 投递状态 `awaiting_authorization` = 上述 4 个码的统称；恢复授权后积压通知在「机器人 → 记录 → 发送记录」点「重试」补发。

## 本机实例实录（2026-12-09）
- `notification_deliveries` 里 12-08 13:17 起所有投递（含今天两次测试）状态全是 `awaiting_authorization`，last_error = **850003 消息使用权限已过期**。Bot ID/Secret 没问题（853004 才是凭据问题）。
- 教训：12-08 排查"通知没发"时只补了 events 订阅（succeeded→succeeded/failed/waiting），订阅补齐后事件确实触发了（waiting/failed 投递记录都有），但发送通道本身在企微侧已经过期——**排查通知问题要先看 deliveries 表的 status/last_error 分清"没触发"和"触发但发不出去"**。
