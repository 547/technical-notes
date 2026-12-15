# ctxkit 上下文治理

Codex 的 prompt 不执行 shell，请直接运行下面对应命令（把 <参数> 替换成实际值），然后报告输出：

- 查看全部开关/上限：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json config`
- 切开关(handle|dedup|budget|note|autoNote|enabled)：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json config set <功能> <on|off>`
- 设上下文上限 KB：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json config set budgetbytes <KB>`
- 生成 thread ID：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json thread --new [--prefix 名]`
- 看 thread ID：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json thread`
- 列 notebook 分区：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json note --list`
- 看某章节最后 20 条：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json note --show <章节> --last 20`

## 项目地图（map）
- 开地图：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json config set map on`（关：off）
- 地图状态：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json map status`
- 首建地图：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json map init`
- 看提炼素材：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json map facts`
- 提炼完成后标记已沉淀：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json map merged`
- 地图在会话开启时自动读取全文注入（无需命令；旧 map sync 已移除）
- 指向项目已有的地图文件：`python3 /Users/momo/Documents/work/codes/technical-notes/loopforge/ctxkit/ctxkit.py --config /Users/momo/.ctxkit/config.local.json config set mapfile <路径>`（相对项目根或绝对路径）
