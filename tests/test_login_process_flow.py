"""Real child-process pipe flow with synthetic SSH/dialog executables, no network."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SECRET = "  SYNTHETIC-PIPE-$-`-PASSWORD  "


@unittest.skipUnless(sys.platform == "darwin", "macOS connector")
class LoginProcessFlowTests(unittest.TestCase):
    def test_dialog_pipe_connect_reuse_execute_and_close_without_password_in_output(self):
        with tempfile.TemporaryDirectory(prefix="vps-pipe-", dir="/private/tmp") as folder:
            root = Path(folder)
            binaries = root / "bin"
            binaries.mkdir()
            state = root / "state"
            state.mkdir(mode=0o700)
            dialog_count = root / "dialog-count"
            fake_dialog = binaries / "test-dialog"
            fake_dialog.write_text("#!/usr/bin/env python3\n"
                "import os\nfrom pathlib import Path\n"
                "p=Path(os.environ['VPS_TEST_COUNT'])\n"
                "p.write_text(str(int(p.read_text())+1) if p.exists() else '1')\n"
                + "print(" + repr(SECRET) + ")\n")
            fake_dialog.chmod(0o700)
            fake_ssh = binaries / "ssh"
            fake_ssh.write_text("""#!/usr/bin/env python3
import os,subprocess,sys
from pathlib import Path
args=sys.argv[1:]
socket=Path(args[args.index('-S')+1])
if '-O' in args:
    operation=args[args.index('-O')+1]
    if operation=='check': sys.exit(0 if socket.exists() else 255)
    if operation=='exit':
        socket.unlink(missing_ok=True)
        sys.exit(0)
if '-fNT' in args:
    response=subprocess.run([os.environ['SSH_ASKPASS'],"root@192.0.2.10's password: "],capture_output=True)
    expected=""" + repr((SECRET + "\n").encode()) + """
    if response.returncode or response.stdout!=expected: sys.exit(255)
    socket.touch(mode=0o600)
    sys.exit(0)
print('SYNTHETIC_REMOTE_COMMAND_COMPLETED')
""")
            fake_ssh.chmod(0o700)
            # Replace only the dialog executable in child interpreters. Production
            # code and the askpass stdout pipe run unchanged; no GUI is opened.
            (root / "sitecustomize.py").write_text("""import os,subprocess
original_run=subprocess.run
def test_run(args,*positional,**kwargs):
    if isinstance(args,list) and args and args[0]=='/usr/bin/osascript':
        args=[os.environ['VPS_TEST_DIALOG'],*args[1:]]
    return original_run(args,*positional,**kwargs)
subprocess.run=test_run
""")
            env = dict(os.environ, PATH=str(binaries) + os.pathsep + os.environ["PATH"],
                       PYTHONPATH=str(root), VPS_TEST_DIALOG=str(fake_dialog),
                       VPS_TEST_COUNT=str(dialog_count))

            def call(*args):
                result = subprocess.run([sys.executable, str(ROOT / "scripts/ssh_session.py"),
                                         "--state-dir", str(state), *args], env=env,
                                        capture_output=True, text=True, timeout=10)
                self.assertNotIn(SECRET, result.stdout + result.stderr)
                return result

            first = call("connect", "--host", "192.0.2.10")
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            session = json.loads(first.stdout)["session"]
            self.assertEqual(dialog_count.read_text(), "1")
            self.assertNotIn(SECRET, (state / (session + ".json")).read_text())
            second = call("connect", "--host", "192.0.2.10")
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertTrue(json.loads(second.stdout)["reused"])
            self.assertEqual(json.loads(second.stdout)["session"], session)
            executed = call("exec", "--session", session, "--command", "id -u")
            self.assertEqual(executed.returncode, 0, executed.stdout + executed.stderr)
            self.assertIn("SYNTHETIC_REMOTE_COMMAND_COMPLETED", executed.stdout)
            self.assertEqual(dialog_count.read_text(), "1")
            closed = call("close", "--session", session)
            self.assertEqual(closed.returncode, 0, closed.stdout + closed.stderr)
            self.assertFalse((state / (session + ".json")).exists())
            self.assertFalse((state / (session + ".sock")).exists())
            self.assertEqual(call("exec", "--session", session, "--command", "id -u").returncode, 1)


if __name__ == "__main__":
    unittest.main()
