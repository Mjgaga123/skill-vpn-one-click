# 助手执行的首次连接与登录

面向截图起步的新手，连接细节由助手处理。用户不需要会 SSH、理解主机指纹或提前手动登录另一个客户端。本页是给执行助手的说明。

## 先检查当前工具的能力

确认当前软件能执行远程连接，并且能实际使用用户授权的登录凭据。按可用能力选择：

- 有现成授权连接、SSH 别名或可用密钥时，核对目标实例后复用，不再要求用户创建一套密钥。
- 需要密码时，使用当前软件确实提供的安全输入或远程连接入口。提示用户填写「这台服务器的登录密码」，不让新手选择算法、配置 agent 或判断 SSH 错误。
- 用户在本次任务已主动提供的凭据可用于该次授权登录；不要求改用另一种格式再提供。凭据不进入命令行参数、源文件、Git、公开日志或订阅配置。
- 当前工具只有后台命令执行、无法接收用户的安全输入时，明确说明缺少连接能力，给出可用的连接器或受支持入口。不能虚构一个输入框，也不能说「正在等密码」却没有用户可操作的界面。没有可用入口时，把自动接入列为待补齐项；仅在用户接受人工模式后才提供逐步终端教程。

不同 WorkBuddy 产品、版本或执行模式的能力应单独确认。其他版本的终端或 CLI 文档不能证明当前桌面窗口已具备相同的凭据输入通道。Skill 的 Markdown 本身不提供该通道。

## macOS 配套密码连接器

本技能包含 `scripts/ssh_session.py` 与 `scripts/askpass_macos.py`，由 WorkBuddy 或其他助手在本机启动系统掩码密码弹窗。它们使用 Python 3.8+、支持 `SSH_ASKPASS_REQUIRE` 与 `accept-new` 的 OpenSSH，以及 macOS 图形桌面；不安装额外 Python 包。

此版本的密码入口支持普通 SSH password 认证。每次发起连接最多弹一次框；取消后不会接着重复索取。验证码、过期密码修改与其他挑战会停止自动登录并说明原因。VPS 安装需要 root 或可免密 sudo 的账号，连接复用不会缓存密码供二次 sudo 使用；先查 `id -u` 与必要时的 `sudo -n true`，不自动改 sudoers。

以下命令由助手运行，用户只在弹窗填写密码。将文档地址替换成截图识别且已获授权的目标，工作目录为技能根目录：

```sh
python3 scripts/ssh_session.py connect --host 192.0.2.10 --port 22 --user root
```

成功后返回 `status=connected` 与 `session` 标识。助手在私密的任务状态中保留此标识，并通过它执行后续步骤，不重新索取密码：

```sh
python3 scripts/ssh_session.py exec --session REPLACE_WITH_SESSION --script scripts/preflight.sh
python3 scripts/ssh_session.py exec --session REPLACE_WITH_SESSION --command 'id -u'
```

`exec --script` 将本机脚本内容送入 VPS 的 Bash；`exec --command` 执行助手编写且在授权范围内的命令。安装器输出与生成凭据应保存在 VPS 私有文件中，仅向用户的私密交付位置导出，避免将密码或完整节点写入公共日志。任务完成或不再需要会话时关闭：

```sh
python3 scripts/ssh_session.py close --session REPLACE_WITH_SESSION
```

### 让用户从本机浏览器看到面板

先核对实际面板监听、端口、TLS 和基础路径；管理面板可绑定 VPS 的回环，通过会话转发到本机回环。下面的端口只是示例，由助手按实际情况替换：

```sh
python3 scripts/ssh_session.py forward --session REPLACE_WITH_SESSION --local-port 18180 --remote-port 2053
```

根据实际 HTTP/HTTPS 与基础路径组成本机 URL，先检查监听和 HTTP GET，再在用户浏览器打开并完成正常登录，看到系统状态或入站列表后才报告页面可用。服务重启完成与实际监听之间可能有短暂间隔；检查实际就绪结果，不把即时端口为空当安装失败。宿主工具无法访问回环时，区分执行环境权限与真正的转发失败。

用户还在使用网页时保留该连接，并说明临时通道会随会话关闭或过期而失效。不再需要该转发时可单独移除，保留其他会话：

```sh
python3 scripts/ssh_session.py unforward --session REPLACE_WITH_SESSION --local-port 18180 --remote-port 2053
```

不要为方便看面板而开放未加密的公网管理入口。普通登录获授权时可使用当前安装器保存的面板凭据；SSH 密码、网站账号密码与面板密码分别处理。

密码经 OpenSSH 的 askpass 私有管道传递，不返回给助手、写进会话 JSON、放入命令参数或保存到钥匙串。不要单独运行 `askpass_macos.py`，也不要读取密码框的输入值。连接器返回的是状态和会话标识，不是密码。会话保存在当前用户独占的短路径临时目录中；完成部署后主动关闭，空闲连接也会在 10 分钟后退出。临时目录被清理或电脑重启后需重新登录。

助手根据状态继续：`connected` 才运行远程命令；`cancelled` 停止本次流程；`authentication_failed` 请用户重新核对密码；`input_unavailable` 检查桌面执行权限；`host_identity_changed` 核对服务器变更；`additional_authentication_required` 说明额外认证需求。其他平台与认证方式不宣称已通过此连接器验证，按其实际支持的安全通道处理。

[OpenSSH askpass](https://man.openbsd.org/ssh#ENVIRONMENT) · [ControlMaster 与 ControlPersist](https://man.openbsd.org/ssh_config#ControlMaster)

## 首次主机记录由助手完成

先核对连接地址、端口与用户名来自当前用户的服务器信息。截图与已登录供应商后台可用于确认目标实例；多台实例有歧义时只问要部署哪一台。

已有主机记录时保留它并检查一致性。供应商提供可信指纹或主机证书时优先自动比对。普通首次接入且没有独立的指纹来源时，可使用 OpenSSH 的 `StrictHostKeyChecking=accept-new`：记录初次连接得到的主机密钥，拒绝后续发生变化的密钥，不把技术确认步骤推给新手。这是首次信任记录，并不等于已独立证明服务器身份。用户或环境明确要求更严格的验证时，按该要求执行。

```sh
ssh -o StrictHostKeyChecking=accept-new -o ForwardAgent=no \
  -o ConnectTimeout=10 -p 22 vps-user@192.0.2.10
```

使用现有用户级 `known_hosts` 或工具持续保存的受保护记录。不要在每次重试时创建一份空记录绕过一致性检查；临时隔离记录仅用于明确的测试。不要设置 `StrictHostKeyChecking=no`、清空主机记录或用未核实的扫描结果覆盖已有可信密钥。

主机密钥变化时停止连接，用「服务器身份与上次不同，是否刚重装过这台机器？」解释原因。结合供应商状态、用户已知的重装或密钥轮换核对后，才处理这一台主机的记录，避免要求新手自己执行清理命令。客户端不支持 `accept-new` 时，报告兼容性缺口并选择可用的受控连接方式，不静默降低到关闭检查。

[OpenSSH 主机检查规则](https://man.openbsd.org/ssh_config#StrictHostKeyChecking) · [主机记录文件](https://man.openbsd.org/ssh_config#UserKnownHostsFile)

## 凭据输入与错误反馈

首次主机记录与登录密码是两件事。后台自动记录主机并不能代替密码或私钥；截图只含 IP、用户名与端口时，仍需用户补充凭据。

需要补充信息时只问与下一步相关的一项，例如：「已识别服务器地址和端口，请在可用的安全入口输入这台服务器的登录密码，我来继续连接。」不要要求新手先完成 SSH 验证，也不使用完整部署问卷阻断登录。

| 观测结果 | 助手的动作与用户可理解的反馈 |
| --- | --- |
| 新主机尚无记录 | 按上述首次接入策略自动记录，再继续登录；不是安装失败。 |
| 已有记录与本次密钥不同 | 停止连接，核对是否重装或换过服务器；保留原记录。 |
| 已到登录阶段，缺少凭据 | 定位为需要密码或密钥，不宣称服务器不能部署。 |
| 提供的凭据被拒绝 | 请用户在安全入口核对该服务器的登录凭据，不反复试旧机器的密码。 |
| 连接超时或被拒绝 | 检查服务器运行状态、端口、监听、防火墙与供应商映射；展示检查结果，不让用户猜命令。 |
| 工具无法提供凭据通道 | 明确是自动接入能力缺口，给出可用入口；记录待补齐能力。 |

`BatchMode=yes` 只适合探测已有非交互认证或使用已连接的会话；其失败不能证明密码错误或 VPS 不可用。成功连接后执行只读系统盘点，再进入安装与配置。任务权限、服务器登录、安装成功和客户端验收分别记录。
