#!/usr/bin/env python3
"""OpenSSH askpass adapter. Its stdout is a private pipe to SSH, never a log."""

import os
from pathlib import Path
import subprocess
import sys
import re


APPLE_SCRIPT = '''on run argv
    set targetName to item 1 of argv
    set promptText to "即将连接：" & targetName & return & "请输入这台服务器的登录密码，通常与云服务商网站登录密码不同。" & return & "密码直接交给本机 SSH，用于本次连接，不进入聊天记录。"
    set reply to display dialog promptText with title "VPS 部署 · 服务器登录" default answer "" with hidden answer buttons {"取消", "连接"} default button "连接" cancel button "取消" giving up after 120
    if gave up of reply then return ""
    return text returned of reply
end run
'''


def mark(status):
    destination = os.environ.get("VPS_ASKPASS_STATUS")
    if destination:
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write(status)


def request_password(target):
    result = subprocess.run(
        ["/usr/bin/osascript", "-e", APPLE_SCRIPT, target],
        capture_output=True, timeout=130, check=False,
    )
    if result.returncode:
        mark("cancelled" if b"-128" in result.stderr else "ui_error")
        return None
    value = result.stdout
    if value.endswith(b"\r\n"):
        value = value[:-2]
    elif value.endswith(b"\n"):
        value = value[:-1]
    if not value:
        mark("empty_or_timeout")
        return None
    mark("submitted")
    return value


def main():
    if os.environ.get("VPS_ASKPASS_ACTIVE") != "1" or sys.platform != "darwin":
        print("请通过 ssh_session.py connect 启动服务器登录。", file=sys.stderr)
        return 1
    try:
        prompt = sys.argv[1] if len(sys.argv) > 1 else ""
        if not re.fullmatch(r".+@.+?'s password:\s*", prompt):
            mark("unsupported_prompt")
            return 1
        once = os.environ.get("VPS_ASKPASS_ONCE")
        if not once:
            return 1
        try:
            fd = os.open(once, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
        except FileExistsError:
            return 1
        password = request_password(os.environ.get("VPS_ASKPASS_TARGET", "指定服务器"))
        if password is None:
            return 1
        sys.stdout.buffer.write(password + b"\n")
        sys.stdout.buffer.flush()
        return 0
    except (OSError, subprocess.TimeoutExpired):
        mark("ui_error")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
