# 本机 CLI、上游预检与路由

本页 shell 示例用于 Linux / Bash 环境。Windows 使用对应的原生步骤；运行 curl 参数示例时先确认调用的是真正的 `curl.exe`，避免将 PowerShell 的旧版 `curl` 别名当成同一程序。认证输入与临时文件权限按目标系统处理。

## VPS 直接出口

方案 A 使用已有 `freedom` 出站。在保留管理 API 与适用的私网拒绝规则后，用专用入站的真实 `inboundTag` 指向该直连出站。核对出站实际 tag，避免沿用旧配置的静态代理规则。

```json
{
  "type": "field",
  "inboundTag": ["in-8443"],
  "outboundTag": "direct"
}
```

先从 VPS 强制直连回显服务取得基线，再经客户端验证出口相同。云厂商使用 NAT 时按实测公网地址判断。方案 A 无需上游代理账户。切换到方案 B 时，再收集相应代理参数并完成预检。

## 仅本机 CLI

在本机终端先查目标工具支持的代理方式。已有可用的 HTTP/SOCKS5 上游时，可按命令指定。如果使用 VLESS，则先让本机兼容客户端以已验证的节点连接 VPS，并启用其回环 HTTP 或 SOCKS 端口。将下面端口替换成该客户端实际监听的端口。

电脑已有 Mihomo 且可以直连上游时，可在本地 YAML 添加供应商的 HTTP 或 SOCKS5 节点并实际核对出口。字段按官方语法填写，真实认证仅留在本地配置。供应商有源 IP 白名单时先确认电脑网络符合要求。 [Mihomo HTTP 配置](https://wiki.metacubex.one/en/config/proxies/http/) · [Mihomo SOCKS5 配置](https://wiki.metacubex.one/en/config/proxies/socks/)

```sh
# 运行这条命令时，支持代理环境变量的程序可使用本机 HTTP 代理
http_proxy=http://127.0.0.1:7890 HTTPS_PROXY=http://127.0.0.1:7890 \
  YOUR_CLI_COMMAND
```

工具可能采用自己的代理设置，或对 SOCKS 和 `ALL_PROXY` 的支持有差异。HTTP 代理与 SOCKS 代理须选用相符的端口和协议。检查 `NO_PROXY` 及应用自身的绕行规则。以目标命令发起实际请求验证，按需记录哪些子命令继承设置。凭证通过该工具的受控配置或交互方式设置。命令级测试不会自动改变其他应用或手机。 [curl 代理环境变量](https://curl.se/docs/manpage.html#ENVIRONMENT)

## 在 VPS 上验证上游

1. 在供应商后台确认套餐是已分配的静态地址，获取实际连接端点、协议、认证方式和预期出口 IP。代理接入地址可以是网关，出口可能不同。通过白名单认证时，用 VPS 对供应商实际呈现的源地址核对白名单，按供应商要求加入最小范围。白名单、账号密码或组合方式以实际产品为准。
2. 用用户允许的 HTTPS 回显服务，例如 [ipify](https://www.ipify.org/) 的 `https://api.ipify.org/`，其响应是一个纯文本公网 IP。分别从 VPS 直连和明确经过上游访问。把示例里的无效域名换成选定地址。每次新连接记录实际 IP，并与供应商订单的分配值精确比对。IPv4 与 IPv6 分开核对，IPv6 用规范化后的地址比较。
3. 认证失败、连接失败、IP 不符、无法独立确认预期 IP 时暂停改动。固定 IP 的期限、轮换条件、速率和协议以订单为准，几次测试只说明当时观测结果。

**VPS 终端**。先记录直连基线。 `-q` 跳过默认 curl 配置，`--noproxy '*'` 强制直连。

```sh
check_url='https://ip-check.example.invalid'
curl -q --noproxy '*' --fail --silent --show-error \
  --connect-timeout 8 --max-time 20 "$check_url"
```

用受控临时文件输入上游参数，避免凭证进入命令行历史。不要启用命令跟踪、curl 详细请求日志或终端录屏。示例按本机有 `nano` 的环境编写，也可以使用其他不会同步或保留副本的本地编辑器。

```sh
(
  set -eu
  umask 077
  proxy_config="$(mktemp)"
  trap 'rm -f "$proxy_config"' EXIT
  nano "$proxy_config"
  curl -q --config "$proxy_config" --noproxy '' \
    --fail --silent --show-error --connect-timeout 8 --max-time 20 "$check_url"
)
```

在编辑器中填入与供应商一致的内容，以下示例均为无效值。HTTP CONNECT 代理用 `http://`。仅在供应商明确提供加密的 HTTPS 代理端点时用 `https://` 并校验证书。SOCKS5 需由上游解析目标时用 `socks5h://`。只使用 IP 白名单认证时省略 `proxy-user`。如果账号含反斜杠或引号，按 curl 配置文件的转义规则填写。

```text
proxy = "http://192.0.2.20:3128"
proxy-user = "INVALID_EXAMPLE_USER:INVALID_EXAMPLE_PASSWORD"
```

SOCKS5 套餐将第一行换为 `proxy = "socks5h://192.0.2.20:1080"`，并使用供应商分配的实际端口和认证信息。

HTTP 407 优先查账号、端口和认证方式。SOCKS5 认证失败查用户名、密码和认证支持。超时先查供应商白名单、VPS 对外访问和地址/端口。响应页面成功但出口不符时确认套餐、静态端点及代理是否被绕行。明文 HTTP/SOCKS5 不提供从 VPS 到供应商这一段的传输加密。网站 HTTPS 仍应端到端校验。 [Swiftproxy 文档](https://docs.swiftproxy.net/) · [静态产品入口](https://docs.swiftproxy.net/proxies/static-residential-proxies) · [curl 手册](https://curl.se/docs/manpage.html)

## 配置专用 Xray 出站

在 3x-ui 的 Xray 设置中新增一个唯一出站 tag，协议选择 `http` 或 `socks`。写入经预检的连接端点和凭证。如果该供应商提供经过 TLS 的 HTTP 代理，按所装核心支持的方式在出站上配置并验证上游 TLS。核对面板生成的字段，旧核心可能使用 `servers` 和 `users` 数组。新版字段示例如下，合并进既有 `outbounds` 时保留现有出站和顺序。

```json
{
  "tag": "static-upstream",
  "protocol": "http",
  "settings": {
    "address": "192.0.2.20",
    "port": 3128,
    "user": "INVALID_EXAMPLE_USER",
    "pass": "INVALID_EXAMPLE_PASSWORD"
  }
}
```

SOCKS5 使用同样的新版 `address`、`port`、`user`、`pass` 字段，将 `protocol` 换为 `"socks"`，端口换为上游 SOCKS5 端口。以该核心版本的官方文档和面板生成结构为准。

在 Routing 中使用专用 VLESS 入站真实 `inboundTag` 指向这个出站。Xray 按第一条命中的规则转发，无匹配时可能走第一个出站。保留现有管理 API、其他入站和适用的私网拒绝规则，检查广泛的直连规则是否抢先匹配此入站。对严格的固定出口，避免为该流量配置直连回退。也应阻止通过入站访问未经授权的本地、内网或云元数据地址，结合域名解析位置验证拒绝策略。此处只演示专用入站使用上游的 TCP 规则和 UDP 拒绝规则，`in-8443` 与 `blocked` 必须替换成已存在的实际入站 tag 和 `blackhole` 出站 tag。

```json
[
  {
    "type": "field",
    "inboundTag": ["in-8443"],
    "network": "tcp",
    "outboundTag": "static-upstream"
  },
  {
    "type": "field",
    "inboundTag": ["in-8443"],
    "network": "udp",
    "outboundTag": "blocked"
  }
]
```

HTTP 上游只转发 TCP。SOCKS5 的 UDP 支持要独立向供应商确认和实测。HTTPS 出口测试只验证其覆盖的连接，不能推断系统 DNS、IPv6、UDP 或所有应用走同一路径。DNS 查询按客户端和上游实际解析方式单独检查，尤其在只接受固定出口的场景。设备只需 VLESS 访问凭证，上游认证信息留在 VPS。VLESS 公网入站使用独立认证，HTTP/SOCKS 调试监听只绑定本机回环，避免公开未认证的通用代理。

保存前比较差异，保留备份，用面板验证并应用配置。检查实际生成配置的入站 tag、出站和规则顺序。按 [端到端验收](delivery.md#端到端验收) 复核。 [Xray HTTP 出站](https://xtls.github.io/en/config/outbounds/http.html) · [Xray SOCKS 出站](https://xtls.github.io/en/config/outbounds/socks.html) · [Xray 路由](https://xtls.github.io/en/config/routing.html)

## VPS 命令行接入

仅在用户需要时，为 VPS 命令行增加一个绑定 `127.0.0.1` 的专用 HTTP 入站，使用空闲端口，例如 `17890`。用独立 tag 将该回环入站的 TCP 请求路由到同一静态出站。共享 VPS 上如有不可信本地用户，回环监听也需做访问控制，或改用受控的按命令代理方式。不要对公网开放该端口。

先在 VPS 终端显式指定回环代理请求回显地址，确认出口。只给当前命令用时传代理参数或在该命令前设置代理环境变量。用户要求登录后默认使用时，在其自己的登录 shell 配置中设置 `http_proxy` 和 `https_proxy` 并保留适用的 `no_proxy`，然后用新 SSH 会话验收。撤掉这两项配置即可撤回。验证针对遵守代理变量的工具，SSH、系统服务及其他程序各自走原有规则。
