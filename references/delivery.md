# 客户端导入与端到端验收

## 选择交付格式

| 用户场景 | 交付及验收 |
| --- | --- |
| 客户端支持单节点导入 | 从 3x-ui 对应客户端的分享菜单获取 `vless://` 链接或二维码。检查地址、端口、TLS、SNI、传输、路径、flow 和客户端 UUID 与实际配置一致。 |
| 手机客户端支持原始订阅 | 从面板获取该客户端的 HTTPS 原始订阅地址。核对手机 App 对纯文本或 Base64 链接列表的支持，按面板设置返回对应格式。 |
| 手机或电脑使用 Mihomo | 从面板获取明确的 Clash/Mihomo HTTPS 订阅。确认客户端运行兼容的 Mihomo 核心，响应是可加载的 YAML 配置。 |
| 订阅未开放或版本不支持 | 用户接受静态导入时交付单节点链接或本地 Mihomo YAML。更新节点后重新导出和导入。用户要求远程更新时，先确认可行的远程发布方式，再改动 VPS。 |

优先使用面板生成的成品。连接域名和端口应为设备实际访问的公网入口，即使后端端口不同。节点导入凭证与订阅令牌是两种独立的访问凭证。通过用户自己的面板或私有文件交付，避免放进公开仓库、截图、在线转换服务或日志。泄露时撤换相应订阅 ID 或节点凭证，并核对旧值已失效。

先核对目标设备上的版本能导入所选格式，再指导安装。常见官方入口包括 [Clash Verge Rev](https://github.com/clash-verge-rev/clash-verge-rev/releases/latest)、[Hiddify](https://hiddify.com/app/How-to-install-Hiddify-app/) 和 [Shadowrocket](https://apps.apple.com/us/app/shadowrocket/id932747118)。应用商店地区与系统版本可能影响安装。

旧面板没有所需的格式时，先核对目标客户端究竟需要完整 YAML 还是代理提供者文件。用户已有受控 HTTPS 发布入口时，可用经授权的入口发布客户端支持的配置，约定由谁在节点变更时更新，并验证客户端刷新。另一条路径是单独获得面板升级授权，按版本要求备份并安排维护窗口。静态文件可先用于验证节点。

## 验证远程订阅

从面板核对订阅功能、公开域名、端口、TLS 与真实路径。原始订阅和 Clash/Mihomo 一般各有路径，可自定义，且可能受客户端 User-Agent 影响。支持这些选项的面板可核对 `subPath`、`subClashEnable` 和 `subClashPath`，用面板生成的 URL 确认实际格式。订阅 HTTPS 可由订阅监听提供或经正确配置的反代终止。只把必要的订阅路径暴露给设备，将完整管理入口留在受限网络。检查反代不会公开记录带 Sub ID 的请求路径，也避免公开缓存凭证响应。

用目标设备能访问的外部网络核对 TLS 与 HTTP GET。校验证书域名和完整链。检查响应确实含该客户端的有效节点列表或兼容 YAML，隐藏完整响应和 URL。浏览器可能收到 HTML 信息页，Base64 也只是编码。HTTP 200、页面能打开或 HEAD 成功，均需进一步验证实际客户端能导入正确节点。检查客户端是否启用、关联入站是否开启且参与订阅、是否有额度或有效期限制。 [3x-ui 订阅说明](https://github.com/MHSanaei/3x-ui/blob/main/docs/content/docs/zh/config/subscription.mdx) · [订阅 API](https://github.com/MHSanaei/3x-ui/blob/main/docs/content/docs/zh/reference/api/subscription-server.mdx)

要求远程更新时，在目标 App 里手动刷新，确认成功拉取且节点仍能使用。另查节点未连接时，设备是否能获取该订阅，避免新设备因依赖该节点而无法完成首次下载。

## 本地 Mihomo YAML

以下是直接 TCP/RAW + TLS、空 flow 的独立配置示例。替换无效域名与无效 UUID 占位符，按真实端口、SNI 和 flow 生成。若使用 WebSocket、gRPC 或其他传输，按 Mihomo 文档补齐对应设置，例如 WebSocket 的 `network: ws`、`ws-opts.path` 及部署所需的 Host。导入前用实际客户端或其同版本核心做语法检查。此文件含真实凭证时按密钥材料保存，选择本地未占用的监听端口。

下方规则用于已确认的「日常上网，微信相关域名直连」场景。其他请求经过所选节点。只在用户明确要求所有目标业务固定出口时，按其范围调整这些直连例外。需要多个节点时，用各自实际参数新增代理项并加入选择组，分别验证出口。

```yaml
mixed-port: 7890
allow-lan: false
bind-address: 127.0.0.1
mode: rule

proxies:
  - name: "自建节点"
    type: vless
    server: node.example.invalid
    port: 8443
    uuid: "INVALID_EXAMPLE_UUID"
    tls: true
    servername: node.example.invalid
    skip-cert-verify: false
    network: tcp
    udp: false

proxy-groups:
  - name: "自建出口"
    type: select
    proxies:
      - "自建节点"

rules:
  - "DOMAIN-SUFFIX,weixin.qq.com,DIRECT"
  - "DOMAIN-SUFFIX,wx.qq.com,DIRECT"
  - "DOMAIN-SUFFIX,wechat.com,DIRECT"
  - "DOMAIN-SUFFIX,weixinbridge.com,DIRECT"
  - "DOMAIN-SUFFIX,weixin110.qq.com,DIRECT"
  - "DOMAIN-SUFFIX,qpic.cn,DIRECT"
  - "DOMAIN-SUFFIX,qlogo.cn,DIRECT"
  - "MATCH,自建出口"
```

[Mihomo VLESS](https://wiki.metacubex.one/en/config/proxies/vless/) · [Mihomo TLS](https://wiki.metacubex.one/en/config/proxies/tls/) · [Mihomo 传输](https://wiki.metacubex.one/en/config/proxies/transport/)

## 客户端分流与应用排障

手机导入单节点或原始节点订阅时，节点参数通常不包含分流规则。iPhone 等设备还需在所用 App 中单独配置微信等服务的直连规则，并确认 App 当前使用规则模式；Mihomo 示例中的规则不会随普通节点链接一起导入。按目标 App 支持的规则格式交付，并在该设备上验证。

从实际运行的客户端核对当前配置、模式、选中节点和真实规则。客户端的「规则模式」仍可能只有内网直连与末尾 `MATCH` 代理，需要检查完整规则。规则按从上到下首次匹配，直连例外应在末尾兜底前面。 [Mihomo 规则](https://wiki.metacubex.one/en/config/rules/)

微信或公众号异常时，在受影响设备对同一公开 URL 比较本机直连与当前代理。必要时再在 VPS 对比自身直连和上游代理，记录 TCP、TLS 与 HTTP 的实际差异。HTTP 200 还需检查是否正文、错误页或平台环境验证页。验证页面交给用户在原应用完成。若代理路径异常而本机直连正常，在用户允许的分流范围内只为相关域名添加直连规则，再复测需要固定出口的业务。

修改前备份正在使用的配置。远程订阅优先用客户端支持的覆写或合并机制保存用户规则，避免刷新订阅时丢失；本地文件则更新源配置并按客户端方式应用。用对应核心验证候选配置，然后读取运行规则并复测。客户端只有临时全局代理测试需求时，测试后恢复已约定的分流模式。

## 将多台服务器放入同一个客户端

先盘点用户已安装的客户端、活动配置、节点组与选中节点。多个客户端凭据指向同一地址时，不把它们算成多台服务器。备份源配置和运行配置，保留既有 DNS、TUN 与已确认的国内直连规则；每个节点用实际服务器参数，名称说明「VPS 直出」或「住宅出口」。只有经过住宅上游的代理流量才使用住宅 IP，切换 VPS 直出会改变出口，直连例外仍走设备本地网络。

两三台服务器可用一份本地 Mihomo 配置统一选择。多个独立订阅不会因一起导入而自动合并；需要时使用已验证的覆写、代理集合或私有订阅聚合。选择组可用 `include-all-proxies: true` 收录本配置的新增节点，并设置符合用户意图的默认节点。以后新增服务器仍需先部署、验收并添加真实代理项；不创建无效的第三台占位节点。见 [Mihomo 代理组](https://wiki.metacubex.one/config/proxy-groups/)。

用真实运行的客户端逐一切换节点，以新建 HTTPS 连接核对每个出口，测试后恢复用户约定的默认选择。确认修改已写回持久源配置，不能只热更新内核内存。控制接口地址可能被启动参数覆盖，尤其服务模式的 Unix socket；核对实际进程和接口，不能把旧配置文件中的地址当作当前连接证据。窗口控制不可用时可用受支持的本机接口完成操作，分别报告连接验证与界面观察的范围。

电脑本地配置不会自动同步到手机。旧节点没有变更时保留它；新服务器按手机客户端支持的格式新增。可为手机创建独立可识别的客户端，私下交付节点链接或本地生成的二维码。普通节点链接不携带电脑的完整分流规则，手机实际导入与连接需单独验收。

## 端到端验收

1. **VPS 监听**。检查面板中入站、客户端及 Xray 状态。Linux 可用 `ss -lntp`，需要时以已获授权的管理员权限查看进程；Windows 使用 `Get-NetTCPConnection` 等对应工具。确认可达地址、端口与实际监听进程，容器还要核对端口映射。有反代时检查公网端口、上游端口和转发链。再看防火墙与安全组。
2. **外部入口 TLS**。在 VPS 以外的终端执行下方命令。将域名和端口换成真实节点值。检查握手成功、证书名称匹配和有效期。连接 IP 但证书签给域名时，继续使用该域名作为 SNI 和校验名称。证书签给 IP 时，用 `-verify_ip` 校验该 IP，按证书和客户端要求设置 SNI。如果使用远程订阅，对其 HTTPS 入口另做同样的验证。
3. **客户端导入与选路**。从目标设备或可复现的兼容客户端导入指定格式，启用指定节点并确认测试请求命中该节点。手机优先用蜂窝或独立外网测试。检查 3x-ui/Xray 的指定入站与出站计数或脱敏日志，排除客户端直连、规则绕行和误用了同名节点。
4. **端到端出口**。在客户端分别记下关闭代理时的出口和启用指定节点后的出口。使用与 VPS 上游预检相同的 HTTPS 回显服务并开新连接重复验证。链式场景对照预检与供应商分配的确切 IP。VPS 直出场景对照 VPS 实测出口，允许云厂商 NAT 地址与入口不同。用户指定的应用需用实际应用再试一次。客户端配置合规、可导入和出口正确分别记录。
5. **失败路径**。若要求严格固定出口，审查客户端与 VPS 规则均无直连兜底。可在隔离测试入站内验证上游失效时请求报错。生产链路需用户授权测试窗口。按要求单独验收 IPv6、UDP 与 DNS，避免把一次 HTTPS 结果推广到全设备。

已有 TUN 时，独立测试进程也可能被原客户端接管。`curl --noproxy '*'` 仅绕过应用层代理设置，不能绕过系统 TUN；此时看到的连通结果或出口可能仍来自旧节点。检查实际进程（名称可能是完整路径）、目标路由和物理联网接口，再使用客户端支持的出站接口绑定或独立外网测试，不硬编码网卡名。最终仍在用户正式客户端内验证切换。REALITY 使用兼容客户端完成认证与出口测试；普通 `openssl s_client` 看到的目标网站证书不足以证明节点认证成功。按所用 Xray 与客户端版本核对指纹和 ML-KEM 兼容性，见 [3x-ui REALITY](https://github.com/MHSanaei/3x-ui/blob/main/docs/content/docs/en/config/reality.mdx)。

```sh
node_host='node.example.invalid'
node_port=8443
openssl s_client -connect "$node_host:$node_port" -servername "$node_host" \
  -verify_hostname "$node_host" -verify_return_error </dev/null
```

如果验收用的电脑客户端提供 Mihomo 示例中的本机混合端口，可显式走回环 HTTP 代理复测，避免受终端默认代理和 `NO_PROXY` 影响。

```sh
check_url='https://ip-check.example.invalid'
curl -q --proxy 'http://127.0.0.1:7890' --noproxy '' \
  --fail --silent --show-error --connect-timeout 8 --max-time 20 "$check_url"
```

[OpenSSL 客户端手册](https://docs.openssl.org/master/man1/openssl-s_client/) · [curl 手册](https://curl.se/docs/manpage.html)

## 快速定位故障

| 看到的结果 | 首先核对 |
| --- | --- |
| SSH 失败 | 主机和端口、用户名、主机指纹、公钥是否受信、云安全组及控制台恢复路径 |
| 面板能打开但节点端口超时 | 监听进程、绑定地址、外网 A/AAAA、TCP 防火墙、反代与后端端口 |
| TLS 握手失败 | 证书有效期与完整链、SNI 和域名一致性、证书文件权限、证书究竟在哪一层生效 |
| TLS 通过但代理请求失败 | UUID、入站与客户端启用状态、用量和期限、传输/flow、WebSocket 路径/Host |
| 上游 407 或 SOCKS5 认证失败 | 套餐端点、协议和认证方式、账号及源地址白名单 |
| 能代理但出口是 VPS 或本机 | 客户端选路、NO_PROXY、真实入站 tag、抢先匹配的规则、默认出站、IPv4/IPv6 差异 |
| 订阅导入失败或节点为空 | 应用核心和格式、正确的路径与 Sub ID、返回的是 HTML/错误页还是订阅体、客户端关联和入站是否参与订阅 |
| 只在特定应用失效 | 是否实际接管该应用、应用是否优先 UDP/QUIC 或自行解析 DNS、供应商是否支持相应目标及协议 |

交付摘要写清部署范围、安装版本、交付格式、导入位置、测得的出口、验证设备与时间、仍未测的范围和回退方式。用脱敏信息举证，完整凭证只交付给用户控制的位置。
