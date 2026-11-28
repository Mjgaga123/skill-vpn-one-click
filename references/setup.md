# 登录、安装与配置

先完成 [系统与网络预检](preflight.md)。本页 shell 示例适用于 Linux，具体命令按实际发行版、权限和部署方式调整；Windows 使用上游对应发行包与官方说明，不能执行这里的 Linux 安装脚本。将示例主机、用户名和端口替换为自己的值。示例 IP 来自文档专用地址段。

## 1. 登录和检查现状

以下连接命令由助手在可用的执行通道中运行，不要求新手复制。先按 [首次连接与登录](connection.md) 使用已有授权连接或实际可用的凭据通道；首次主机记录、后续一致性与变更处理由助手承担。供应商提供可信主机指纹时自动核对；普通首次接入可按该页的首次记录策略处理。已有 SSH 密钥交给 OpenSSH 或 agent 使用，密码通过真实可用的安全通道输入。

```sh
ssh -p 22 -o StrictHostKeyChecking=accept-new -o ForwardAgent=no vps-user@192.0.2.10
```

在 VPS 终端检查系统、权限、服务、监听和防火墙。可先运行技能中的只读 `scripts/preflight.sh`；没有把技能复制到 VPS 时，也可逐项执行检查。以下权限与服务命令以 Linux + systemd 为例，root 无需 `sudo`；无 systemd 时按实际服务管理器或容器检查。

```sh
cat /etc/os-release
uname -m
id -u
command -v x-ui
systemctl is-active x-ui
ss -lntup
```

非 root 时再验证所需 sudo 权限。防火墙检查选择实际存在的 UFW、firewalld、nftables、iptables 或 Windows 防火墙，不为使用示例命令而安装或替换防火墙。使用 Docker 的实例查看容器、端口映射、挂载和运行日志。`x-ui` 缺失或 systemd 查不到服务可能表示 Docker 或自定义安装。检查清楚再选分支。查看面板记录的 3x-ui 与 Xray 版本、TLS 证书、入站列表、出站和规则顺序。检查域名 A/AAAA 记录、VPS 防火墙、云安全组和实际监听。每条 AAAA 记录都需有对应的 IPv6 服务。安装、重启和端口变动前说明影响，生产节点使用约定的维护窗口。 [OpenSSH 手册](https://man.openbsd.org/ssh) · [3x-ui 官方项目](https://github.com/MHSanaei/3x-ui)

## 2. 备份或新安装

**已有面板**。优先用该版本面板提供的数据库导出或数据库原生一致性备份。运行中的 SQLite 使用面板备份或 SQLite Backup API，避免复制活跃的单一数据库文件。PostgreSQL 选用匹配后端的备份方式。另存 Xray 模板、将改动的入站、TLS/反代设置和证书文件的受控备份。确认文件可读、格式正确，记录如何恢复。备份及其目录只向管理员授权，避免进项目目录或公开存储。

修改共享面板前，用获授权的现有客户端记录一条原有入站的可达性和出口基线。新配置应用后，即使新节点验收通过，也复测原有路径。没有对应测试凭据时，明确记录该项需要用户验收。

**新 VPS**。从官方 Releases 选支持该系统、架构与依赖的稳定版本并查看升级说明。Linux 原生安装、Docker 与 Windows 分支见 [安装方式](preflight.md#按系统选择安装方式)，保留已有可工作的安装方式。以下为 Linux 官方脚本的可审阅下载后运行示例，先将 `REPLACE_WITH_STABLE_TAG` 改为真实稳定版本标签。执行安装前如需静态上游，先做上游预检。

```sh
(
  set -eu
  umask 077
  release_tag='REPLACE_WITH_STABLE_TAG'
  test "$release_tag" != 'REPLACE_WITH_STABLE_TAG'
  installer="$(mktemp)"
  trap 'rm -f "$installer"' EXIT
  curl -fsSL "https://raw.githubusercontent.com/MHSanaei/3x-ui/$release_tag/install.sh" -o "$installer"
  if command -v less >/dev/null 2>&1; then less "$installer"; else cat "$installer"; fi
  if [ "$(id -u)" -eq 0 ]; then
    bash "$installer" "$release_tag"
  else
    sudo bash "$installer" "$release_tag"
  fi
)
```

若该标签下安装入口不存在，回到该版本的官方 README 或发布页确认流程。保持当前 SSH 会话，确保新 SSH 会话能连接后再收紧防火墙。安装时记录面板 URL、端口、路径和账户信息，存入密码管理器。检查面板和 Xray 运行状态。管理口优先用回环绑定与 SSH 转发，或用 HTTPS 加来源限制。随机路径只起辅助作用。公网开放实际数据入口和所需的订阅入口。 [安装与平台支持](https://github.com/MHSanaei/3x-ui#quick-start) · [官方 Releases](https://github.com/MHSanaei/3x-ui/releases) · [官方配置指南](https://github.com/MHSanaei/3x-ui/wiki/Configuration)

**本机终端示例**。只有已确认面板后端监听可通过 VPS 的回环访问时，才用以下 SSH 本地转发。将 `18080` 改为本机空闲端口，`2053` 改为实际面板端口。浏览器使用本机转发端口和面板真实路径。若面板启用 HTTPS 或有 Host 限制，保持真实证书域名与主机校验，按当前部署的访问方式配置。

若选择通过 SSH 隧道管理，安装器询问是否仅绑定 `127.0.0.1` 时选择「是」，用 `ss` 确认回环监听，并在云防火墙保持管理口对公网关闭。这个选择只涉及管理面板，仍需单独为节点配置 TLS。

```sh
ssh -N -o ExitOnForwardFailure=yes -o ForwardAgent=no \
  -L 127.0.0.1:18080:127.0.0.1:2053 -p 22 vps-user@192.0.2.10
```

## 3. 绑定 VLESS + TLS

1. **入口与证书**。优先用用户可管理且客户端可解析的域名。无域名时，核对当前版本的 ACME 工具和目标客户端是否都支持验证公网 IP 证书，再选 IP 方案。证书需覆盖客户端实际验证的域名或 IP，配置完整证书链和匹配的私钥，确保 Xray 能读取并安排续期后的重载。IP 短期证书要验证自动续期。HTTP-01 需要验证期间从公网访问 TCP 80，端口有冲突时选当前标识支持的挑战方式。如果没有客户端信任的证书或可用的验证条件，先解决 TLS 前置问题，再开放节点。面板 HTTPS、节点 TLS 和订阅 HTTPS 各自检查。 [Let's Encrypt 短期和 IP 证书](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability)
2. **面板 → 入站**。用独立且未占用的端口创建 VLESS 入站，最简路径可选直接 TCP/RAW 加 TLS。记录实际地址、端口、传输类型、SNI 与生成的入站 tag。新建一个独立客户端和随机 UUID，按目标客户端兼容性选择 flow。简单兼容的 TCP + TLS 示例使用空 flow，保留 TLS 校验。配置截止日期和流量限额前确认用户要求。
3. **已有反向代理**。若 TLS 由已有反代终止，保持其原有服务，确认实际转发的传输。普通 HTTP 反向代理需要匹配的 HTTP 类传输（如 WebSocket）及一致的路径和 Host。直接 TCP/RAW 应由 Xray 接收或由兼容的四层代理转发。
4. **应用**。从面板保存并按版本要求验证、应用或重启 Xray。启用状态分入站和客户端。以实际生成配置和监听为准，优先通过面板的源配置持久化，避免直接改由面板重新生成的运行文件。

[VLESS 入站](https://xtls.github.io/en/config/inbounds/vless.html) · [Xray 传输配置](https://xtls.github.io/en/config/transport.html) · [Let's Encrypt 验证方式](https://letsencrypt.org/docs/challenge-types/)

## 4. 面板 API 快查

面板交互适合新手。确实需要自动化时，先从当前实例的 `<面板根地址含基础路径>/panel/api/openapi.json` 或对应版本源码读取方法、字段和认证方式。会话模式用 `POST /login` 取得 Cookie。支持 API Token 的版本可用该操作允许的最小权限 Bearer Token。将会话或凭证保留在权限受限的本地输入或文件里。

| 操作 | 新版官方 OpenAPI 的方法与路径 |
| --- | --- |
| 列出或读取入站 | `GET /panel/api/inbounds/list`、`GET /panel/api/inbounds/get/{id}` |
| 创建或更新入站配置 | `POST /panel/api/inbounds/add`、`POST /panel/api/inbounds/update/{id}` |
| 切换入站启用状态 | `POST /panel/api/inbounds/setEnable/{id}`，JSON 为 `{"enable": true}` 或 `{"enable": false}` |
| 新增或更新独立客户端 | `POST /panel/api/clients/add`；更新端点和字段语义随版本变化，例如 v3.11.0 使用 `POST /panel/api/clients/update/{email}` |
| 导出数据库 | `GET /panel/api/server/getDb` |
| 读写 Xray 模板 | `POST /panel/api/xray/`、`POST /panel/api/xray/update`，写入字段 `xraySetting` 为表单中的 JSON 字符串 |
| 查看已组装运行配置 | `GET /panel/api/server/getConfigJson` |

新版入站 `update` 会保留数据库中的启用状态及客户端列表，传入 `enable` 或 `settings.clients` 也可能返回成功。用独立 `setEnable` 和客户端端点修改，再重新读取状态。旧版可有 `POST /panel/api/inbounds/addClient` 和 `POST /panel/api/inbounds/updateClient/{clientId}` 等路径，按该版契约操作。更新已关联多个入站的客户端前，核对是否会同时影响其他入站，以及当前 API 是全量替换还是只改提交的字段。`settings`、`streamSettings`、`sniffing` 等字段在一些接口中是 JSON 字符串。

检查 HTTP 状态、响应体 `success`、重读字段和实际监听。超时或部分成功时先读回状态并定位影响，防止重复创建和误覆盖现有客户端。用受控测试连接确认成功。 [官方 API 入口](https://github.com/MHSanaei/3x-ui/wiki/Configuration#api-documentation) · [v3.11.0 OpenAPI](https://github.com/MHSanaei/3x-ui/blob/v3.11.0/frontend/public/openapi.json) · [版本变更](https://github.com/MHSanaei/3x-ui/releases)

## 5. 回退

若服务异常、其他入站受影响或链式出口不符，撤回本次路由、出站及入站改动，恢复保存的模板与受影响字段。用面板重载并复测原有服务。数据库级恢复仅在窄范围回退不足时使用，先检查备份之后是否有其他变更。使用匹配版本和后端的恢复工具。最后收回本次新增而已不需要的监听和防火墙规则，保留可用的 SSH 管理路径。
