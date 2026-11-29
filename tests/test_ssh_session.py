"""Credential flow tests with fake SSH and native-dialog results."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def module(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / (name + ".py"))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


ssh = module("ssh_session")
ask = module("askpass_macos")


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix="vps-test-", dir="/private/tmp")
        os.chmod(self.folder.name, 0o700)
        self.store = ssh.Store(self.folder.name)
        self.session = "0123456789abcdef"
        self.target = {"host": "192.0.2.10", "port": 22, "user": "root"}

    def tearDown(self):
        self.folder.cleanup()

    def test_native_dialog_is_masked_and_preserves_password_spaces_and_symbols(self):
        secret = b"  Synthetic-$-`-password  "
        result = subprocess.CompletedProcess([], 0, secret + b"\n", b"")
        with patch.object(ask.subprocess, "run", return_value=result) as run, patch.object(ask, "mark"):
            actual = ask.request_password("root@192.0.2.10:22")
        self.assertEqual(actual, secret)
        args = run.call_args.args[0]
        self.assertIn("with hidden answer", args[2])
        self.assertNotIn(secret.decode(), " ".join(args))
        self.assertEqual(args[-1], "root@192.0.2.10:22")

    def test_cancelled_dialog_returns_no_password(self):
        result = subprocess.CompletedProcess([], 1, b"", b"User canceled. (-128)")
        with patch.object(ask.subprocess, "run", return_value=result), patch.object(ask, "mark") as mark:
            self.assertIsNone(ask.request_password("synthetic target"))
        mark.assert_called_once_with("cancelled")

    def test_one_connection_can_open_only_one_password_dialog(self):
        raw = io.BytesIO()
        output = io.TextIOWrapper(raw, encoding="utf-8")
        env = {"VPS_ASKPASS_ACTIVE": "1", "VPS_ASKPASS_ONCE": str(self.store.root / "once")}
        with patch.dict(os.environ, env, clear=True), patch.object(ask.sys, "platform", "darwin"), patch.object(ask.sys, "argv", ["askpass", "root@192.0.2.10's password: "]), patch.object(ask.sys, "stdout", output), patch.object(ask, "request_password", return_value=b"SYNTHETIC_SECRET") as request:
            self.assertEqual(ask.main(), 0)
            self.assertEqual(ask.main(), 1)
        self.assertEqual(request.call_count, 1)
        self.assertEqual(raw.getvalue(), b"SYNTHETIC_SECRET\n")

    def test_password_change_or_other_challenges_never_open_the_login_dialog(self):
        for prompt in ("Enter new password: ", "Retype new password:", "Verification code:", "Current password:"):
            with self.subTest(prompt=prompt), patch.dict(os.environ, {"VPS_ASKPASS_ACTIVE": "1"}, clear=True), patch.object(ask.sys, "platform", "darwin"), patch.object(ask.sys, "argv", ["askpass", prompt]), patch.object(ask, "request_password") as request, patch.object(ask, "mark") as mark:
                self.assertEqual(ask.main(), 1)
                request.assert_not_called()
                mark.assert_called_once_with("unsupported_prompt")

    def test_askpass_cannot_be_accidentally_run_as_a_normal_agent_command(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(ask, "request_password") as request:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(ask.main(), 1)
        request.assert_not_called()

    def test_successful_connect_uses_private_pipe_and_records_only_session_metadata(self):
        observed = {}

        class Process:
            def __init__(self, args, **kwargs):
                observed.update(args=args, kwargs=kwargs)

            def wait(self, timeout):
                return 0

        with patch.object(ssh.sys, "platform", "darwin"), patch.object(ssh.subprocess, "Popen", Process), patch.object(ssh, "live", return_value=True):
            result = ssh.connect(self.store, **self.target)
        self.assertEqual(result["status"], "connected")
        self.assertEqual(observed["kwargs"]["env"]["SSH_ASKPASS_REQUIRE"], "force")
        self.assertEqual(observed["kwargs"]["stdin"], subprocess.DEVNULL)
        self.assertEqual(observed["kwargs"]["stdout"], subprocess.DEVNULL)
        self.assertTrue(observed["kwargs"]["start_new_session"])
        self.assertIn("StrictHostKeyChecking=accept-new", observed["args"])
        self.assertIn("NumberOfPasswordPrompts=1", observed["args"])
        self.assertIn("PreferredAuthentications=password", observed["args"])
        self.assertIn("KbdInteractiveAuthentication=no", observed["args"])
        self.assertNotIn("StrictHostKeyChecking=no", observed["args"])
        record = self.store.path(result["session"], ".json")
        data = json.loads(record.read_text())
        self.assertEqual(set(data), {"host", "port", "user", "created_at"})
        self.assertEqual(record.stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.store.root / "askpass.sh").stat().st_mode & 0o777, 0o700)

    def test_existing_live_connection_does_not_open_another_password_dialog(self):
        self.store.save(self.session, self.target)
        with patch.object(ssh.sys, "platform", "darwin"), patch.object(ssh, "live", return_value=True), patch.object(ssh, "prepare_askpass") as prepare:
            result = ssh.connect(self.store, **self.target)
        self.assertTrue(result["reused"])
        self.assertEqual(result["session"], self.session)
        prepare.assert_not_called()

    def test_state_write_failure_occurs_before_opening_any_connection(self):
        with patch.object(ssh.sys, "platform", "darwin"), patch.object(self.store, "save", side_effect=OSError("synthetic write failure")), patch.object(ssh.subprocess, "Popen") as process:
            with self.assertRaises(OSError):
                ssh.connect(self.store, **self.target)
        process.assert_not_called()

    def test_changed_host_identity_is_not_automatically_repaired(self):
        class Process:
            def __init__(self, args, **kwargs):
                kwargs["stderr"].write(b"REMOTE HOST IDENTIFICATION HAS CHANGED")

            def wait(self, timeout):
                return 255

        with patch.object(ssh.sys, "platform", "darwin"), patch.object(ssh.subprocess, "Popen", Process), patch.object(ssh, "live", return_value=False):
            with self.assertRaises(ssh.ConnectionError) as caught:
                ssh.connect(self.store, **self.target)
        self.assertEqual(caught.exception.status, "host_identity_changed")
        self.assertEqual(list(self.store.root.glob("*.json")), [])

    def test_key_only_server_is_not_reported_as_an_incorrect_password(self):
        class Process:
            def __init__(self, args, **kwargs):
                kwargs["stderr"].write(b"Permission denied (publickey,keyboard-interactive).")
            def wait(self, timeout):
                return 255
        with patch.object(ssh.sys, "platform", "darwin"), patch.object(ssh.subprocess, "Popen", Process), patch.object(ssh, "live", return_value=False):
            with self.assertRaises(ssh.ConnectionError) as caught:
                ssh.connect(self.store, **self.target)
        self.assertEqual(caught.exception.status, "authentication_method_unavailable")

    def test_unexpected_connection_error_still_closes_the_registered_session(self):
        with patch.object(ssh.sys, "platform", "darwin"), patch.object(ssh, "_open_connection", side_effect=OSError("synthetic failure")), patch.object(ssh, "close") as close:
            with self.assertRaises(OSError):
                ssh.connect(self.store, **self.target)
        close.assert_called_once()
        self.assertTrue(self.store.path(close.call_args.args[1], ".json").exists())

    def test_expired_session_never_runs_a_remote_command(self):
        self.store.save(self.session, self.target)
        with patch.object(ssh, "live", return_value=False), patch.object(ssh.subprocess, "run") as run:
            with self.assertRaises(ssh.ConnectionError) as caught:
                ssh.execute(self.store, self.session, command="id -u")
        self.assertEqual(caught.exception.status, "session_expired")
        run.assert_not_called()

    def test_execution_cannot_fall_back_to_a_fresh_login_if_master_disappears(self):
        self.store.save(self.session, self.target)
        with patch.object(ssh, "live", return_value=True), patch.object(ssh.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            self.assertEqual(ssh.execute(self.store, self.session, command="id -u"), 0)
        self.assertIn("ProxyCommand=false", run.call_args.args[0])
        self.assertIn("BatchMode=yes", run.call_args.args[0])

    def test_management_forward_is_loopback_only_and_ignores_unrelated_config(self):
        self.store.save(self.session, self.target)
        with patch.object(ssh, "live", return_value=True), patch.object(ssh.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            result = ssh.forward(self.store, self.session, 18180, 2053)
        args = run.call_args.args[0]
        self.assertEqual(args[args.index("-F") + 1], "none")
        self.assertEqual(args[args.index("-L") + 1], "127.0.0.1:18180:127.0.0.1:2053")
        self.assertEqual(result["status"], "forwarded")
        self.assertEqual(result["local_address"], "127.0.0.1")

    def test_management_forward_rejects_invalid_or_privileged_local_ports(self):
        with patch.object(ssh.subprocess, "run") as run:
            for local, remote in ((80, 2053), (70000, 2053), (18180, 0)):
                with self.subTest(local=local, remote=remote), self.assertRaises(ssh.ConnectionError):
                    ssh.forward(self.store, self.session, local, remote)
        run.assert_not_called()

    def test_management_forward_can_be_cancelled_without_closing_master(self):
        self.store.save(self.session, self.target)
        with patch.object(ssh, "live", return_value=True), patch.object(ssh.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            result = ssh.forward(self.store, self.session, 18180, 2053, cancel=True)
        args = run.call_args.args[0]
        self.assertEqual(args[args.index("-O") + 1], "cancel")
        self.assertEqual(result["status"], "forward_closed")
        self.assertTrue(self.store.path(self.session, ".json").exists())

    def test_target_arguments_cannot_be_shell_or_ssh_options(self):
        for host, user in (("-oProxyCommand=invalid", "root"), ("example.invalid;echo", "root"), ("192.0.2.10", "-oOption"), ("example..invalid", "root")):
            with self.subTest(host=host, user=user), self.assertRaises(ssh.ConnectionError):
                ssh.validate_target(host, 22, user)

    def test_unsafe_or_symlinked_state_is_rejected(self):
        os.chmod(self.folder.name, 0o755)
        with self.assertRaises(ssh.ConnectionError):
            ssh.Store(self.folder.name)
        os.chmod(self.folder.name, 0o700)
        link = self.store.root / "linked"
        link.symlink_to(self.store.root, target_is_directory=True)
        with self.assertRaises(ssh.ConnectionError):
            ssh.Store(link)

    def test_unknown_password_argument_is_not_echoed_to_the_agent(self):
        secret = "SYNTHETIC_SECRET_ARGUMENT"
        output = io.StringIO()
        with contextlib.redirect_stderr(output), self.assertRaises(SystemExit):
            ssh.main(["connect", "--host", "192.0.2.10", "--password", secret])
        self.assertNotIn(secret, output.getvalue())


if __name__ == "__main__":
    unittest.main()
