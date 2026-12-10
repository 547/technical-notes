# 甲骨文云 Always Free + OpenList 部署进度（2026-09-06）

## 目标
在甲骨文云 Always Free 档（免费）开一台 ARM 实例，Docker 跑原版 OpenList，聚合网盘。
零成本替代之前 TinkerHost（跑不了 OpenList）和 Cloudflare Workers（受限）两条死路。

## 已完成
- [x] 注册甲骨文云（账户创建中）
- [x] 设置 Budgets 费用预警（root compartment / $1 / Actual Spend 10% / 邮箱告警）—— 已建好
- [x] 本地 Mac mini 生成 SSH 密钥对
  - 私钥：`/Users/momo/.ssh/oracle_openlist`（ed25519，**仅存于助手本机 Mac mini**，用户机器上没有）
  - 公钥：`ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIM404pdw36n46jwr7npmvFXkpmm4jnixHXsdUhCfhDgM openlist-oracle`（已给用户贴控制台）
  - **连接实例必须带私钥**：`ssh -i ~/.ssh/oracle_openlist ubuntu@131.186.42.240`（首次 yes 确认）；不带 `-i` 会用默认钥匙→报 `permission denied`
  - ⚠️ 教训：助手前几次让用户试 SSH 未提前说明需 `-i` 指定私钥，导致用户连跑 `permission denied`（2026-09-07 用户纠正）。以后凡用本机生成密钥连实例，必须显式给 `-i` 路径

## 进行中（待用户操作）
- [ ] 控制台建实例：VM.Standard.A1.Flex / **2 OCPU / 12GB**（2026年现行免费上限，非4/24） / Ubuntu 24.04 aarch64 / Always Free-eligible / 贴上述公钥
- [x] VCN 已用 Start VCN Wizard 建好（向导自动含 public subnet + 互联网网关 + 路由表 + 安全列表）
- [ ] 建实例时选「现有 VCN + 它的 public subnet」，Public IPv4 保留默认（分配）
- [ ] 拿到公网 IP 发给助手

## 实例状态（2026-09-06 20:50 用户确认）
- 公网 IP：**131.186.42.240**
- 状态：**Running**
- Home Region：**东京 ap-tokyo-1**（离国内近，本应可达）
- SSH 连接情况：前期 22 超时 / ping 100% 丢 → **根因非网络/被墙，是 VCN 路由表缺 `0.0.0.0/0 → Internet Gateway` 规则**（public subnet 出不了公网）；用户用 Start VCN Wizard 重建 VCN 补上路由表后连通（2026-09-07 用户纠正，助手原“OCI东京被墙/通病”判断有误）
- 用户混淆点已纠正：**Security Attributes ≠ Security Lists**；真正的安全列表在 VCN→Security Lists 或 实例→Attached VNICs→VNIC→Security Lists→Ingress Rules

- 安全列表 Ingress 规则（2026-09-06 21:03 用户已加）：`0.0.0.0/0 TCP 5244`（OpenList 网页端口）；22(SSH) 待确认仍在（向导默认应有）
- 用户曾问「直接开 5000-50000 行不行」→ 已劝阻（攻击面过大），只开必要端口；问「80/443 要不要开」→ 现阶段不需要（仅 IP:5244 访问即可），HTTPS/域名以后再说
- 端口协议澄清：5244 = OpenList 默认 TCP Web 端口（HTTP），安全列表规则 IP Protocol 选 TCP

### 安装路径确定（2026-09-06 21:03）
- 前期用 Cloud Shell 连不上（走私有IP/公网IP都 timeout），根因是**路由表缺失**非 SSH 配置；路由修通后助手 Mac mini 直接 SSH 进实例完成安装
- Cloud Shell 步骤：开 `>_` → `ssh ubuntu@<私有IP>` → 内部执行下列安装：
  ```bash
  sudo apt update && sudo apt install -y docker.io
  sudo systemctl enable --now docker
  sudo docker run -d --name openlist -p 5244:5244 -v /opt/openlist:/etc/openlist stilleshan/openlist
  sleep 6
  sudo docker logs openlist 2>&1 | grep -i -A2 password
  # 验证： curl -s -o /dev/null -w "%{http_code}" http://localhost:5244  → 200 即正常
  ```
## OpenList 已卸载（2026-09-07 09:46 用户决定改做 LLM，暂不保留）
- `docker rm -f openlist` + `docker rmi openlistteam/openlist:latest` + `rm -rf /opt/openlist` 全部清掉
- 现状：docker 无容器，磁盘 2.1G/45G；实例保留做后续开源压缩大模型部署
- 5244 安全规则仍留（无害）
- **boot volume 已扩至 200GB**（2026-09-07 09:58）：控制台 Edit Size→200 → 实例内分区/文件系统自动跟随（growpart NOCHANGE、resize2fs Nothing to do，df -h 显示 193G 可用）；无需手动扩
- **网络恢复连通**：用户本机/助手 Mac mini 直连 OK（根因是 VCN 路由表补了 IGW 规则，非“出口抖动”）
- **崩溃根因修复**：OpenList v4.1.0+ 强制 data 目录写权限 → 原 -v /opt/openlist:/opt/openlist/data 宿主目录无写权限导致 restart 循环；修复：chmod 777 /opt/openlist + 容器加 `-e PUID=0 -e PGID=0` 以 root 跑
- **最终可用命令**：
  ```bash
  sudo mkdir -p /opt/openlist && sudo chmod -R 777 /opt/openlist
  sudo docker run -d --name openlist --restart unless-stopped -e PUID=0 -e PGID=0 \
    -p 5244:5244 -v /opt/openlist:/opt/openlist/data openlistteam/openlist:latest
  sudo docker exec openlist ./openlist admin set OpL2026@safePass
  ```
- **验证**：localhost HTTP 200 / 公网(131.186.42.240) HTTP 200 均通过
- **登录信息**：地址 http://131.186.42.240:5244 / 账号 admin / 密码 OpL2026@safePass（管理员已改密）
- 数据挂载 /opt/openlist 持久化，容器删了配置不丢
- 镜像纠正：仍用官方 openlistteam/openlist:latest（非 stilleshan）

### 待用户操作
- [ ] 浏览器登录后台，改掉 admin 用户名（安全）；添加网盘存储（阿里/夸克/百度/115 等需 token/cookie）
- [ ] 访问不稳定时：用代理/VPN，或后续配域名(用户要域名) → 走 Cloudflare Tunnel（jenkins.54715471.xyz 隧道待修）或实例内 caddy 反代+开80/443

## 关键约束（防扣费，2026年现行）
- **A1 免费档 = 2 OCPU + 12GB 内存**（甲骨文2026年已砍半，旧资料写的4/24已失效；4/24仅限30天$300试用期内临时可用，试用结束超标会被回收/计费）
- 块存储总和 ≤ 200GB（Boot Volume 默认47GB即可，别超200GB）
- Home Region 已定不可改（建议新加坡/东京）
- Budgets 仅通知不自动停资源，收到告警需手动删超规格资源
- Always Free 资源仅限 Home Region 创建
- Out of host capacity 通病：换 AD 或错峰重试

## 备注
- 创建若报 "Out of host capacity"：换 AD（AD-1/2/3）或错峰重试，免费 ARM 容量紧张通病
- A1 网络上限 ~4Gbps（非保障），出站流量每月 10TB 免费
- 甲骨文前 30 天 $300 试用额度，之后只用 Always Free 资源永久免费

## 创建实例正确流程（2026-09-06 20:30 按官网现行版核实，覆盖旧错误路径）
1. Compute → Instances → Create Instance
2. Basic：name 任意；compartment 与 VCN 一致（默认 root）；Placement 默认
3. Image and shape：Change shape → VM → Ampere → VM.Standard.A1.Flex → **OCPU=2, Memory=12**，确认 Always Free-eligible 标签在；Image 改 Ubuntu 24.04 aarch64
4. Security：默认（Shielded/Confidential 都 Disabled），不动
5. Networking：Select existing VCN → 选向导建的 VCN → Subnet 选其 **public subnet**；Primary VNIC IP addresses 里 **Public IPv4 保留默认（分配公网IP）**，勿取消；Add SSH keys → Paste public key → 贴 openlist-oracle 公钥
6. Storage：Boot Volume **不要**点 Specify a custom boot volume size 之外的付费项；磁盘性能 VPU **保持默认 Balanced（10 VPU/GB），绝不调到 120**；Boot Volume 大小 47~50GB 都免费（落在 200GB 池内）

### Boot Volume / VPU 防扣费（2026-09-06 20:42 核实）
- 50GB 没事：免费块存储池 = 200GB 总量（含 boot volume），50GB 在池内，留 150GB 余量
- **VPU=120 是付费陷阱**：甲骨文按「每GB每月」计磁盘性能费，官方价目表 10 VPU/GB(Balanced)=$0.017/mo，120 VPU/GB(UHP)=$0.204/mo
- 50GB × $0.204 ≈ **$10.20/月**，Always Free 只免费覆盖 **Balanced(10 VPU/GB)** 档；设 120 超出部分计费→违背$0目标
- 教程设 120 多为付费实例或误设；OpenList 仅列目录/网盘中转，Balanced 足够
- 结论：教程里 50GB 可跟，**VPU=120 别跟**，默认 = 零费用 + 性能够用
7. Review → Create；provisioning 几分钟，**勿频繁刷新**；等 Running 后看 Networking→Instance Access 应有 Public IP

### 公网 IP 机制（关键纠正）
- 公网 IP 是挂在「私有IP对象」上、不在实例上
- 官网原文：选 public subnet 时「the instance gets a public IP by default, unless you specify otherwise」；现有子网情况下「For Public IPv4 address, leave the default option which assigns a public IP address」
- 即：public subnet + 保留默认 = 自动有公网IP；之前「开关点不动=已ON」判断有误，根因可能是误选 private 子网或 UI 延迟
- 若建完仍无 Public IP，用 Cloud Shell 命令补：`oci network public-ip create --compartment-id <COMP> --lifetime EPHEMERAL --private-ip-id <PRIVATE_IP_OCID>`（private IP OCID 取自实例 Attached VNICs → IP Addresses）
