# 甲骨文云免费 A1 实例部署开源压缩大模型（可行性 + 选型，2026-09-07）

## 结论
能跑，但硬限制是 **12GB 内存 + 无 GPU**（ARM Ampere CPU 推理）。磁盘 200GB 免费池绰绰有余。

## 实例配置（Always Free 现行）
- 2 OCPU（Ampere A1 ARM）+ 12GB RAM
- 块存储池 200GB（boot volume 可扩到 200GB，免费）
- 无 GPU → 走 llama.cpp / Ollama 的 **CPU 推理**

## 模型选型（按内存天花板）
| 模型（量化） | 文件大小 | 内存占用 | 可行性 |
|------|------|------|------|
| Qwen2.5-3B / Qwen3-1.7B Q4 | ~2GB | ~3GB | ✅ 轻松，20~40 tok/s |
| Qwen2.5-7B-Instruct Q4_K_M | ~4.7GB | ~6GB | ✅ 能跑，3~8 tok/s |
| Qwen2.5-14B Q4 | ~9GB | ~11GB | ⚠️ 内存边缘，不推荐 |
| 32B+ | — | 超 12GB | ❌ 跑不了 |

## 部署方式
- Ollama（ARM64 官方支持，一行装）：`curl -fsSL https://ollama.com/install.sh | sh` → `ollama run qwen2.5:7b`
- API 默认 `:11434`；可叠 OpenWebUI 做网页聊天
- 之前 OpenList 若不用，可 `docker rm -f openlist` 释放资源（二选一，12GB 下别同时扛俩重服务）

## 与 OpenList 的关系
用户反馈 OpenList 用处不大，考虑把实例改做 LLM 服务。两种：
1. 共存（OpenList 占内存少，但 12GB 建议二选一）
2. 拆 OpenList 专跑模型

## 待确认
- [ ] 用户是否要真部署（3B 还是 7B）
- [ ] 是否保留 OpenList 还是拆掉
- [ ] 要不要 OpenWebUI 网页界面
