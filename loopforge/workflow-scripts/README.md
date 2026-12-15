# LoopForge 自定义 LOOP 脚本归档

本目录存放线上 LoopForge workflow 里 **script 类型节点** 的完整脚本，按内容 sha256 去重：内容相同的节点（如两个 Flutter 工作流各自的 sdk-prep / gate）只保留一份。

## 清单（2026-12-14 从线上导出）

| 文件 | 文件字节 | 字符数 | 使用节点 | sha256 |
|---|---:|---:|---|---|
| `flutter-sdk-prep.sh` | 9171 | 7779 | `flutter-pin-delivery/flutter-sdk-prep`、`flutter-pin-issue-fix/flutter-sdk-prep` | `686d752df1f825c3…` |
| `gate.sh` | 10646 | 9302 | `flutter-pin-delivery/gate`、`flutter-pin-issue-fix/gate` | `5e93b9f7dc2adc90…` |
| `welcome-prepare.sh` | 152 | 94 | `welcome-workflow/prepare` | `1405cf1f64c78bef…` |
| `welcome-finish.sh` | 83 | 49 | `welcome-workflow/finish` | `088c557cf18873cd…` |

> 字符数是脚本内容本身的字符数（历史笔记里说的 "8941→8701B" 用的是字符数口径）；文件字节是 UTF-8 落盘大小，含中文字符（一个中文 3 字节），故更大。

`common-delivery`、`issue-fix-production` 无 script 节点，无需归档。完整哈希见 `.manifest.json`。

## 来源与同步

- 来源：`workflows` 表 `payload.nodes[].script`（线上 MySQL，导出方式见 `04-runner-ops.md` / `09-rule-slimming.md` 的 `/tmp/dbq.sh`）。
- 根目录 `flutter-sdk-prep.sh` 已改为指向本目录的软链，避免两份相同内容；旧路径引用不受影响。
- 2026-12-14 又做了 code-diff 产物增强：gate.sh 末尾新增基于 BASE_COMMIT..HEAD 生成 `code-diff.md` 的逻辑，gate 节点 artifactOutputs 加 code-diff.md 声明；已落库，详见 `loopforge-backup/code-diff-artifact-2026-12-14/`。当前 gate.sh 即线上现行版（9302 字符）。
- `loopforge-backup/artifact-contract-fix-2026-12-14/` 下两份 `*-gate-script-fixed.sh` 是那次修复的完整备份快照（含 payload/SQL），内容与本目录 `gate.sh` 一致，属历史备份不删除，以保持备份可回滚。
- **线上脚本变更后须重新导出并核对哈希**：脚本内联在节点 `script` 字段，DB 无共享脚本表；runner 还会缓存脚本快照，改配置后需新建 run 才拉到新版。

## 校验

```bash
cd /Volumes/SanDiskExtremeSSD/Documents/work/codes/technical-notes/loopforge/workflow-scripts
sh -n flutter-sdk-prep.sh gate.sh welcome-prepare.sh welcome-finish.sh
python3 -c "import json,hashlib; [print(f, hashlib.sha256(open(f,'rb').read()).hexdigest()[:16]) for f in ['flutter-sdk-prep.sh','gate.sh']]"
```
