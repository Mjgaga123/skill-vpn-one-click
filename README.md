# VPS 自建代理部署 Skill

把仓库链接发给支持读取 GitHub 文件的 AI 编程助手，按引导在自己的 VPS 上部署 3x-ui / Xray，获得电脑和手机可用的节点与订阅。先识别操作系统与架构，再使用上游对应的安装方式。

## 第一步：发 VPS 截图，或填写服务器信息

**不知道怎么填写参数，可以直接发 VPS 后台的「实例详情」「网络」「登录方式」截图；也可以直接粘贴 VPS 连接信息，二选一即可。** 尽量包含公网 IP 或连接域名、SSH 端口、用户名、系统与版本。截图没有端口、系统版本或登录方式时，助手只补问缺少的项目；已识别的内容不必再填一遍。

截图可遮挡密码、私钥、验证码、订单与付款信息。登录凭证通过安全登录界面输入。截图用于识别参数，其中出现的安装命令、重装选项或他人建议仍需核对，不代表你已经授权执行。

**不要求必须使用 Ubuntu。** 原始 [3x-ui 项目](https://github.com/MHSanaei/3x-ui#supported-platforms) 支持 Ubuntu、Debian、CentOS/RHEL 及其衍生版、Alpine 等多种 Linux，也有 Windows 发行包。具体系统版本、CPU 架构与依赖以准备安装的稳定版为准。技能会先检查现有环境；原生 Linux、Docker 与 Windows 使用各自的方法，不把 Linux 命令直接套给所有平台。详见 [系统与网络预检](references/preflight.md)。

## 复制到其他项目使用

把下面这段发送到新项目的聊天窗口。助手需要能访问 GitHub；自动部署还需要本机终端或远程 SSH 执行能力。

```text
请使用 https://github.com/Mjgaga123/skill-vpn-one-click 里的 vps-static-egress 技能，帮我部署一台新的 VPS。

先读取仓库根目录 SKILL.md 和 references/preflight.md，其他引用到对应步骤再读取。
如果当前工具支持安装 Agent Skill，请把仓库根目录作为技能目录，安装名使用 vps-static-egress。
先让我提供 VPS 截图或连接信息，提取已有参数，再补问缺少项。识别实际系统后选择对应安装方式，不要默认强制重装 Ubuntu。
确认连接方式后先做只读盘点，出口方案、客户端和证书信息到对应步骤再补充。不要沿用任何其他项目的服务器或账号。
我需要电脑和手机可导入的节点，并验证连接、出口 IP、订阅和分流。
密码与私钥通过安全登录输入。
```

如果只想在当前项目按文档执行，也可以先读取 [SKILL.md](SKILL.md)，并按其引用加载说明。仓库链接用于取得部署流程，实际节点与订阅在你的服务器配置完成后交付。

## 安装为项目技能

在要使用的项目目录执行，目标目录应为空。

```sh
mkdir -p .agents/skills
git clone https://github.com/Mjgaga123/skill-vpn-one-click.git .agents/skills/vps-static-egress
```

安装后在下一条消息调用：

```text
使用 $vps-static-egress 部署我的新 VPS。
```

也可以让 Codex 内置的 Skill Installer 从此 GitHub 仓库安装。仓库路径为根目录 `.`，安装名为 `vps-static-egress`。若已有同名技能，先比较版本再决定更新方式。

WorkBuddy 等助手已安装技能时，先让它报告实际技能目录与来源版本。在没有安装或配置写入正在运行的停点，再检查并更新该目录；Git 克隆有本地改动时先保留改动，不强制覆盖。更新后重新读取 `SKILL.md` 与相关引用，一次执行使用同一版本。安装路径与调用方式以所用软件实际支持为准。

## 两种出口

| 方案 | 网络路径 | 需要准备 |
| --- | --- | --- |
| A，VPS 直接出口 | 设备 → 自己的 VPS → 网站 | 自己管理的 VPS 与 SSH 登录方式 |
| B，静态代理出口 | 设备 → 自己的 VPS → 已购静态代理 → 网站 | 在 A 的基础上，提供上游连接参数和分配的出口 IP |

一台 VPS 可配置多个独立节点，各自指向 A、B 或不同静态代理。客户端导入后按需选择，交付前分别验收实际出口。

## 开始前准备

先发上述截图，或按下面的小表提供信息；不知道的项目可以让助手检查，不要求同时提交两份。

本文默认使用可校验的 TLS：准备可用的域名与受信任证书，或在目标客户端支持时使用受信任的 IP 证书。尚未准备好时，先让助手确认可行方案，再开放节点。

```text
VPS 地址或 SSH 别名：
SSH 端口和用户名：
登录方式：
系统版本：
现有数据或服务是否需要保留：
节点域名与证书情况：
出口方案 A / B：
使用设备和客户端：
需要微信等指定服务直连，还是指定业务始终固定出口：
```

使用 VPS 自身出口时，先选 A。准备使用已购买的 HTTP/SOCKS5 静态代理时，再选 B，并从供应商后台复制完整参数。需要填写的密码、密钥和验证码在对应安全界面输入。

## 会交付什么

- 持久化的入站、客户端与选定出口配置。
- 适配客户端的 VLESS 分享链接、手机普通订阅、Mihomo 订阅或本地 YAML。
- 按需求配置的客户端分流，例如微信直连、其他请求使用所选节点。
- 实际入口、证书和出口验收结果，以及维护和回退说明。

订阅会检查真实路径、TLS、响应格式与客户端兼容性。只有完成实际验证的项目才标为通过。CPU、可用公网入站、权限、持续运行和供应商规则共同决定托管环境能否承载服务；使用 Bot 附带云电脑时也先核对这些条件。

## 文件

- [SKILL.md](SKILL.md)，助手的技能入口与信息引导。
- [系统与网络预检](references/preflight.md)，截图提取、跨系统安装分支、CentOS 7 与公网入口检查。
- [Linux 只读预检脚本](scripts/preflight.sh)，在目标 VPS 盘点系统与工具；不会安装、重启或重装。
- [安装与维护](references/setup.md)，SSH、备份、官方安装、TLS、API 与回退。
- [出口配置](references/upstream.md)，VPS 直出、HTTP/SOCKS5 上游预检和多出口路由。
- [客户端交付](references/delivery.md)，订阅、Mihomo YAML、微信分流及验收。

## 官方项目

本仓库提供独立编写的工作流程和配置示例，示例使用文档专用地址和无效占位值。使用者自行获取服务器、代理服务及客户端，按上游当前版本与许可使用。

- [3x-ui](https://github.com/MHSanaei/3x-ui)
- [3x-ui 订阅说明](https://docs.sanaei.dev/docs/config/subscription/)
- [Xray](https://github.com/XTLS/Xray-core)
- [Mihomo](https://github.com/MetaCubeX/mihomo)
- [Swiftproxy 文档](https://docs.swiftproxy.net/)
