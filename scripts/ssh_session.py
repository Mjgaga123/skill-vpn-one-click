#!/usr/bin/env python3
"""macOS password dialog + a private, reusable OpenSSH control connection."""

import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time


class ConnectionError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Do not echo arbitrary unknown arguments, which could contain a password.
        self.exit(2, "参数不正确；请查看 --help。密码只在弹窗输入。\n")


def validate_target(host, port, user):
    if not isinstance(port, int) or not 1 <= port <= 65535:
        raise ConnectionError("invalid_target", "服务器端口不正确。")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        if len(host) > 253 or not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", host):
            raise ConnectionError("invalid_target", "服务器地址不正确。")
        if any(not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
               for label in host.split(".")):
            raise ConnectionError("invalid_target", "服务器地址不正确。")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]*\$?", user):
        raise ConnectionError("invalid_target", "服务器用户名不正确。")


class Store:
    def __init__(self, root=None):
        self.root = Path(root or f"/private/tmp/vps-login-{os.getuid()}").absolute()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = self.root.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ConnectionError("unsafe_state", "登录会话目录必须由当前用户独占。")
        if len(str(self.root / ("0" * 16 + ".sock")).encode()) > 100:
            raise ConnectionError("state_path_too_long", "会话目录路径过长，请使用短的私有临时目录。")

    def path(self, session, suffix):
        if not re.fullmatch(r"[a-f0-9]{16}", session):
            raise ConnectionError("invalid_session", "登录会话标识不正确。")
        return self.root / (session + suffix)

    def load(self, session):
        path = self.path(session, ".json")
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise ConnectionError("unsafe_state", "登录会话记录权限不正确。")
            data = json.loads(path.read_text())
            validate_target(data["host"], data["port"], data["user"])
            return data
        except (FileNotFoundError, KeyError, ValueError, TypeError):
            raise ConnectionError("session_missing", "登录会话不存在，请重新连接服务器。")

    def save(self, session, data):
        fd, name = tempfile.mkstemp(prefix=".session-", dir=self.root)
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump(data, stream)
            os.replace(name, self.path(session, ".json"))
        finally:
            if os.path.exists(name):
                os.unlink(name)


def ssh_base(store, session, data):
    executable = shutil.which("ssh")
    if not executable:
        raise ConnectionError("ssh_missing", "当前执行环境未找到 OpenSSH。")
    return [executable, "-S", str(store.path(session, ".sock")),
            "-o", "StrictHostKeyChecking=accept-new", "-o", "ForwardAgent=no",
            "-o", "ForwardX11=no", "-o", "ClearAllForwardings=yes",
            "-o", "RemoteCommand=none", "-o", "ConnectTimeout=10",
            "-o", "ConnectionAttempts=1", "-o", "LogLevel=ERROR",
            "-p", str(data["port"])]


def destination(data):
    return data["user"] + "@" + data["host"]


def live(store, session, data):
    result = subprocess.run(ssh_base(store, session, data) + ["-O", "check", destination(data)],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, timeout=5, check=False)
    return result.returncode == 0


def prepare_askpass(store):
    helper = Path(__file__).resolve().with_name("askpass_macos.py")
    launcher = store.root / "askpass.sh"
    content = "#!/bin/sh\nexec " + shlex.quote(sys.executable) + " " + shlex.quote(str(helper)) + ' "$@"\n'
    fd, name = tempfile.mkstemp(prefix=".askpass-", dir=store.root)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(content)
        os.chmod(name, 0o700)
        os.replace(name, launcher)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    return launcher


def connect(store, host, port, user):
    validate_target(host, port, user)
    if sys.platform != "darwin":
        raise ConnectionError("unsupported_client", "当前密码弹窗连接器支持 macOS；其他客户端请使用其已验证的安全入口。")
    data = {"host": host, "port": port, "user": user}
    for path in store.root.glob("*.json"):
        try:
            old = store.load(path.stem)
            if all(old.get(key) == value for key, value in data.items()) and live(store, path.stem, old):
                return {"status": "connected", "session": path.stem, "reused": True}
        except (ConnectionError, OSError, subprocess.TimeoutExpired):
            continue
    session = secrets.token_hex(8)
    askpass = prepare_askpass(store)
    status_path = store.path(session, ".prompt-status")
    once_path = store.path(session, ".prompt-once")
    env = dict(os.environ, SSH_ASKPASS=str(askpass), SSH_ASKPASS_REQUIRE="force",
               VPS_ASKPASS_ACTIVE="1", VPS_ASKPASS_TARGET=f"{user}@{host}:{port}",
               VPS_ASKPASS_STATUS=str(status_path), VPS_ASKPASS_ONCE=str(once_path))
    command = ssh_base(store, session, data) + [
        "-o", "ControlMaster=yes", "-o", "ControlPersist=600",
        "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3",
        "-o", "PreferredAuthentications=password", "-o", "PasswordAuthentication=yes",
        "-o", "KbdInteractiveAuthentication=no", "-o", "PubkeyAuthentication=no",
        "-o", "NumberOfPasswordPrompts=1",
        "-fNT", destination(data)]
    # Register before creating a master so every live connection remains closeable.
    data["created_at"] = int(time.time())
    store.save(session, data)
    try:
        return _open_connection(store, session, data, command, env, status_path)
    except BaseException:
        try:
            close(store, session)
        except (ConnectionError, OSError, subprocess.TimeoutExpired):
            pass  # Keep metadata when cleanup is uncertain, for a later close/reuse.
        raise
    finally:
        status_path.unlink(missing_ok=True)
        once_path.unlink(missing_ok=True)


def _open_connection(store, session, data, command, env, status_path):
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=errors, env=env, start_new_session=True)
        try:
            code = process.wait(timeout=160)
        except subprocess.TimeoutExpired:
            terminate_login(process)
            raise ConnectionError("login_timeout", "登录等待已结束，请重新发起连接后在弹窗输入密码。")
        except BaseException:
            terminate_login(process)
            raise
        errors.seek(0)
        detail = errors.read().decode("utf-8", errors="replace")
    prompt_status = status_path.read_text() if status_path.exists() else ""
    if status_path.exists():
        status_path.unlink()
    if code or not live(store, session, data):
        if "REMOTE HOST IDENTIFICATION HAS CHANGED" in detail or "Host key verification failed" in detail:
            raise ConnectionError("host_identity_changed", "服务器身份记录不一致，请核对是否重装或更换过这台机器。")
        if prompt_status in ("cancelled", "empty_or_timeout"):
            raise ConnectionError("cancelled", "已取消登录，未开始安装。")
        if prompt_status == "ui_error":
            raise ConnectionError("input_unavailable", "本机密码弹窗未能打开；请检查当前桌面会话与执行权限。")
        if prompt_status == "unsupported_prompt":
            raise ConnectionError("additional_authentication_required", "服务器要求额外认证或修改密码，已停止自动登录，请先核对该要求。")
        if "Permission denied" in detail:
            methods = re.search(r"Permission denied\s*\(([^)]*)\)", detail)
            if not prompt_status or (methods and "password" not in methods.group(1).split(",")):
                raise ConnectionError("authentication_method_unavailable", "服务器未提供普通密码登录入口，或要求其他验证方式；请核对认证设置或使用已有授权密钥。")
            raise ConnectionError("authentication_failed", "服务器未接受本次登录，请核对该服务器的密码后重试。")
        if "Bad configuration option" in detail or "unsupported option" in detail.lower():
            raise ConnectionError("ssh_incompatible", "当前 OpenSSH 不支持所需连接选项，请使用兼容的客户端。")
        raise ConnectionError("connection_failed", "未能连接服务器，请检查地址、端口、运行状态与网络访问。")
    return {"status": "connected", "session": session, "reused": False}


def terminate_login(process):
    if process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)


def execute(store, session, command=None, script=None):
    data = store.load(session)
    if not live(store, session, data):
        raise ConnectionError("session_expired", "登录会话已失效，请重新连接；本次未执行远程命令。")
    payload = None
    if script:
        payload = sys.stdin.buffer.read() if script == "-" else Path(script).read_bytes()
        command = "bash -s"
    # If the master disappears after check, fail locally instead of opening a fresh login.
    args = ssh_base(store, session, data) + ["-o", "ControlMaster=no", "-o", "BatchMode=yes",
            "-o", "ProxyCommand=false", destination(data), command]
    return subprocess.run(args, input=payload, check=False).returncode


def close(store, session):
    data = store.load(session)
    if live(store, session, data):
        result = subprocess.run(ssh_base(store, session, data) + ["-O", "exit", destination(data)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=5, check=False)
        if result.returncode:
            raise ConnectionError("close_failed", "未能关闭本次登录会话，请重试。")
    store.path(session, ".json").unlink(missing_ok=True)
    return {"status": "closed"}


def forward(store, session, local_port, remote_port, cancel=False):
    if not 1024 <= local_port <= 65535 or not 1 <= remote_port <= 65535:
        raise ConnectionError("invalid_port", "本机端口需在 1024–65535，远程端口需在 1–65535。")
    data = store.load(session)
    if not live(store, session, data):
        raise ConnectionError("session_expired", "登录会话已失效，请重新连接后打开管理页面。")
    # Control operation only: ignore unrelated forwarding entries in local SSH config.
    args = [shutil.which("ssh"), "-F", "none", "-S", str(store.path(session, ".sock")),
            "-O", "cancel" if cancel else "forward", "-o", "ExitOnForwardFailure=yes",
            "-L", f"127.0.0.1:{local_port}:127.0.0.1:{remote_port}",
            "-p", str(data["port"]), destination(data)]
    result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, timeout=10, check=False)
    if result.returncode:
        raise ConnectionError("forward_failed", "本机转发未完成，请检查端口是否已占用或连接是否仍有效。")
    return {"status": "forward_closed" if cancel else "forwarded", "local_address": "127.0.0.1",
            "local_port": local_port, "remote_port": remote_port}


def main(argv=None):
    parser = Parser(description="由助手启动 macOS 密码弹窗并复用 SSH 会话；不接收密码参数。")
    parser.add_argument("--state-dir", help="助手使用的短路径私有会话目录")
    actions = parser.add_subparsers(dest="action", required=True)
    login = actions.add_parser("connect")
    login.add_argument("--host", required=True)
    login.add_argument("--port", type=int, default=22)
    login.add_argument("--user", default="root")
    run = actions.add_parser("exec")
    run.add_argument("--session", required=True)
    inputs = run.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--command")
    inputs.add_argument("--script")
    logout = actions.add_parser("close")
    logout.add_argument("--session", required=True)
    for name in ("forward", "unforward"):
        tunnel = actions.add_parser(name)
        tunnel.add_argument("--session", required=True)
        tunnel.add_argument("--local-port", type=int, required=True)
        tunnel.add_argument("--remote-port", type=int, required=True)
    args = parser.parse_args(argv)
    previous_sigterm = signal.getsignal(signal.SIGTERM)
    def cancel_on_signal(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, cancel_on_signal)
    try:
        if sys.platform != "darwin":
            raise ConnectionError("unsupported_client", "当前密码弹窗连接器支持 macOS；其他客户端请使用其已验证的安全入口。")
        store = Store(args.state_dir)
        if args.action == "connect":
            result = connect(store, args.host, args.port, args.user)
        elif args.action == "exec":
            return execute(store, args.session, args.command, args.script)
        elif args.action in ("forward", "unforward"):
            result = forward(store, args.session, args.local_port, args.remote_port, args.action == "unforward")
        else:
            result = close(store, args.session)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except ConnectionError as error:
        print(json.dumps({"status": error.status, "message": error.message}, ensure_ascii=False))
        return 1
    except (OSError, subprocess.TimeoutExpired):
        print(json.dumps({"status": "local_error", "message": "本机连接器执行失败，请检查文件、权限与 OpenSSH。"}, ensure_ascii=False))
        return 1
    except KeyboardInterrupt:
        print(json.dumps({"status": "cancelled", "message": "已中止登录流程。"}, ensure_ascii=False))
        return 130
    finally:
        signal.signal(signal.SIGTERM, previous_sigterm)


if __name__ == "__main__":
    raise SystemExit(main())
