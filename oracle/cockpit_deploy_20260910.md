# Cockpit 运维面板部署（Oracle 免费 ARM 实例，2026-09-10）

## 结论
Oracle Ubuntu 24.04 最小镜像默认不带 Cockpit，但它在 Ubuntu 官方源内，`apt install` 一条命令即可。
Cockpit 用于：网页跑终端、图形看文件、看系统服务/防火墙状态。轻量（常驻 ~50-80MB）。

## 安装（已落地）
```bash
# 最小化装, 不拉 storaged/packagekit/networkmanager(recommends)
sudo apt-get install -y cockpit cockpit-system
# 文件管理插件(官方), 注意版本坑见下
sudo apt-get install -y -t noble-backports cockpit-files cockpit-bridge
# 软件包/磁盘 UI(可选)
sudo apt-get install -y -t noble-backports cockpit-packagekit cockpit-storaged
sudo systemctl enable --now cockpit.socket
```

## 防火墙命令（firewalld，已迁移接管 iptables）
> 不开 NetworkManager，只用 `firewall-cmd` CLI 管理。改完务必 `--permanent` + `--reload` 双写，否则重启丢失。

```bash
# 放行单个 TCP 端口(临时生效)
sudo firewall-cmd --add-port=8443/tcp
# 放行并永久保存(重启不丢)
sudo firewall-cmd --add-port=8443/tcp --permanent
# 放行 UDP 同理: --add-port=8443/udp

# 放行预设服务(ssh/http/https 等, 等价放行对应端口)
sudo firewall-cmd --add-service=http --permanent   # 80
sudo firewall-cmd --add-service=https --permanent  # 443

# 查看某 zone 当前规则(默认 public)
sudo firewall-cmd --list-all
# 查看所有 zone
sudo firewall-cmd --list-all-zones

# 删除已放行端口(临时)
sudo firewall-cmd --remove-port=8443/tcp
# 删永久
# sudo firewall-cmd --remove-port=8443/tcp --permanent

# 重载使永久规则生效(改 --permanent 后必须跑)
sudo firewall-cmd --reload

# 容器反代宿主进程(如 Cockpit 9090)必须放行 docker 网段->宿主
# 否则容器访问宿主端口报 Host unreachable(见坑1)
sudo firewall-cmd --zone=docker --set-target=ACCEPT --permanent
# 更精细: 仅允许 docker 网段(172.16.0.0/12)访问 9090
sudo firewall-cmd --add-rich-rule='rule family="ipv4" source address="172.16.0.0/12" port port="9090" protocol="tcp" accept' --permanent
```

> 当前 public zone 已放行：services `dhcpv6-client http https ssh` + ports `8443/tcp`；docker zone `target=ACCEPT`（容器↔宿主全通）。OCI 云层安全列表另需放行对应端口（22/80/443/8443 已放）。

## 反代（Caddy 边缘层，不暴露 9090 公网）
- 域名 `ops.wlab.de5.net`（Cloudflare 橙云 → Caddy :443 → 宿主 Cockpit :9090）
- Caddyfile 片段：
```
ops.wlab.de5.net {
    tls /etc/caddy/certs/origin.pem /etc/caddy/certs/origin.key
    reverse_proxy 172.17.0.1:9090 {
        flush_interval -1
    }
}
```
- **反代目标必须写 `172.17.0.1:9090`（docker0 网关=宿主地址），不能写 `cockpit:9090`** —— Cockpit 是宿主进程不是容器，Docker 网络里查不到 `cockpit` 这个容器名。

## 关键坑

### 坑1：firewalld 迁移后容器→宿主 9090 被拦
- 启用 firewalld 后，容器访问宿主 `172.17.0.1:9090` 报 `Host is unreachable`（443 因 docker -p 映射能通，9090 不能）。
- 修复：`sudo firewall-cmd --zone=docker --set-target=ACCEPT --permanent` + reload（永久放行 docker 网段↔宿主流量）。

### 坑2：Cockpit 反代重定向死循环（ERR_TOO_MANY_REDIRECTS）
- 现象：浏览器 `ERR_TOO_MANY_REDIRECTS`，curl 返 301 循环，Location 跳到 `https://172.17.0.1:9090/`。
- **不是防火墙 9090 没开**（9090 早放行，301 本身证明请求已到 Cockpit）。
- 根因：Caddy 已 HTTPS 终结（CF→Caddy 是 HTTPS），内部用 HTTP 转给宿主 Cockpit:9090；Cockpit 收到 HTTP 认为不安全，强制跳 HTTPS → 又被 Caddy 转回 HTTP → 死循环。
- 修复 `/etc/cockpit/cockpit.conf`：
```
[WebService]
Origins = https://ops.wlab.de5.net
ProtocolHeader = X-Forwarded-Proto
AllowUnencrypted = true
```
重启 `cockpit.socket` 后正常（Mac 侧返 200）。

### 坑3：ubuntu 账号无密码导致登录失败
- Cockpit 走系统 PAM 认证，用 SSH 密钥登录的 ubuntu 默认密码是 `L`（locked），无法用密码登。
- 修复：`sudo passwd ubuntu` 设密码；登录用 `ubuntu` + 该密码。

### 坑4：证书挂载路径错导致 Caddy 重启循环
- 重写 edge compose 时把 certs 挂成 `./certs:/etc/caddy/certs`，实际证书在 `./origin.pem`+`./origin.key`，Caddy 找不到证书崩→重启循环。
- 修复：分别挂 `./origin.pem:/etc/caddy/certs/origin.pem:ro` 和 `./origin.key:/etc/caddy/certs/origin.key:ro`。
- 最终用 `docker run` 重建 edge（绕开 compose 网络标签冲突警告）。

## 服务页（Services）展示什么
- 列的是**宿主机 systemd 单元**，不是 Docker 容器。能看到：ssh / docker / firewalld / cockpit.socket 等的状态、启停、日志。
- **你的 edge/3xui/9router 容器不会出现在服务页**（Cockpit 只认 systemd，不认 Docker）。

## 插件装法 & 选型

### 怎么看 Cockpit 有哪些插件可装
```bash
# 方式A: 列出源里所有 cockpit-* 包(候选插件)
apt-cache search '^cockpit-'
# 方式B: 看已装哪些(已加载的模块)
dpkg -l | grep -E '^ii.*cockpit'
# 方式C: 进 Cockpit 网页 → 左上角 "Applications" / 各页面, 已装模块自动出现
```
> 注意版本坑：Ubuntu 24.04 主源 cockpit-bridge 是 314，但 cockpit-files 39 要求 bridge>=318，
> 直接 `apt install cockpit-files` 会报依赖错误。必须加 `-t noble-backports` 连 bridge 一起升（见安装段）。

### 候选插件一览（apt-cache search 实测）
| 插件 | 作用 | 建议 |
|------|------|------|
| cockpit-packagekit | 网页装/更新软件包 | ✅ 已装 |
| cockpit-storaged | 磁盘/卷管理 | ✅ 已装 |
| cockpit-pcp | 历史性能曲线 | ⚪ 可选 |
| cockpit-sosreport | 诊断报告 | ⚪ 不用 |
| cockpit-machines | 虚拟机 | ❌ 免费 ARM 无 KVM |
| cockpit-podman | Podman 容器 | ❌ 见下 |
| cockpit-networkmanager | 网络/防火墙 UI | ✅ 已装（用户 09-13 实测无网络问题；注意它需要 NetworkManager，但 Cockpit 网络页也走 firewalld 可正常用） |

### ⚠️ Docker 容器管理：Cockpit 没有官方 Docker 插件
- 教程说的 `cockpit-docker` 在 Ubuntu 24.04 源里**已不存在**（早废弃下架）。
- `cockpit-podman` **只认 Podman，不认 Docker**（后端连 podman socket，你跑的是 Docker 29.1.3，podman 没装，装了也看不到容器）。
- **Docker 容器网页管理正确做法**：装 Portainer（独立容器，走 Caddy 反代，域名如 port.wlab.de5.net），非 Cockpit 插件。
- 现在临时用命令行：`docker ps` / `docker logs -f <名>` / `docker restart <名>`。

## 登录
- URL：`https://ops.wlab.de5.net/`
- 账号：`ubuntu` + 系统密码（PAM）
- 进去点 "Turn on administrative access" 输密码解锁管理功能
