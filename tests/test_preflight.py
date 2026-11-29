"""Exercise inventory behavior with synthetic hosts; never connect to a VPS."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "preflight.sh"
HARNESS = r'''
source "$PREFLIGHT_SCRIPT"
locate_os_release() { printf '%s\n' "$OS_RELEASE_FIXTURE"; }
uname() {
    if [ "$1" = -s ]; then printf '%s\n' "$MOCK_KERNEL"; else printf '%s\n' x86_64; fi
}
id() { printf '%s\n' 1000; }
have_command() {
    case "$1" in
        curl) [ "$MOCK_CURL_PRESENT" = 1 ] ;;
        bash|systemctl|ss|ip|free) return 0 ;;
        *) return 1 ;;
    esac
}
systemctl() {
    printf 'systemctl:%s\n' "$*" >> "$CALLS"
    [ "$*" = 'is-active x-ui' ] || return 99
    printf '%s\n' inactive
    return 3
}
ss() { printf '%s\n' 'State Recv-Q Send-Q Local Address:Port Peer Address:Port'; }
ip() { printf '%s\n' '2: eth0 inet 192.0.2.10/24 scope global eth0'; }
free() { printf '%s\n' 'Mem: 1024 200 400 0 424 700'; }
curl() {
    printf 'curl:%s\n' "$*" >> "$CALLS"
    printf '%s' "$MOCK_CURL_BODY"
    return "$MOCK_CURL_EXIT"
}
deny_mutation() { printf 'MUTATION:%s\n' "$*" >> "$CALLS"; return 99; }
sudo() { deny_mutation sudo "$@"; }
apt-get() { deny_mutation apt-get "$@"; }
yum() { deny_mutation yum "$@"; }
dnf() { deny_mutation dnf "$@"; }
apk() { deny_mutation apk "$@"; }
pacman() { deny_mutation pacman "$@"; }
zypper() { deny_mutation zypper "$@"; }
main "$@"
'''


class PreflightTests(unittest.TestCase):
    def test_streaming_script_to_bash_stdin_really_runs_inventory(self):
        prefix = 'uname() { if [ "$1" = -s ]; then printf "Linux\\n"; else printf "x86_64\\n"; fi; }\n'
        result = subprocess.run(["bash", "-s"], input=prefix + SCRIPT.read_text(),
                                text=True, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("assessment=inventory-only", result.stdout)
        self.assertIn("public.inbound=unverified-requires-external-test", result.stdout)

    def run_host(self, *args, os_id="ubuntu", version="24.04", **overrides):
        with tempfile.TemporaryDirectory(prefix="vps-preflight-test-") as folder:
            root = Path(folder)
            release = root / "os-release"
            release.write_text(f'NAME="Synthetic host"\nID={os_id}\nVERSION_ID="{version}"\n')
            calls = root / "calls"
            env = dict(os.environ, PREFLIGHT_SCRIPT=str(SCRIPT),
                       OS_RELEASE_FIXTURE=str(release), CALLS=str(calls),
                       MOCK_KERNEL="Linux", MOCK_CURL_PRESENT="1",
                       MOCK_CURL_BODY="203.0.113.9", MOCK_CURL_EXIT="0")
            env.update(overrides)
            result = subprocess.run(["bash", "-c", HARNESS, "preflight-test", *args],
                                    env=env, text=True, capture_output=True, timeout=5)
            operations = calls.read_text() if calls.exists() else ""
            self.assertNotIn("MUTATION:", operations)
            self.assertTrue(all(line == "systemctl:is-active x-ui" or line.startswith("curl:")
                                for line in operations.splitlines()), operations)
            return result, operations

    def test_default_inventory_is_local_and_does_not_certify_public_inbound(self):
        result, calls = self.run_host()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("os.id=ubuntu", result.stdout)
        self.assertIn("os.version=24.04", result.stdout)
        self.assertIn("x-ui.service=inactive", result.stdout)
        self.assertIn("public.inbound=unverified-requires-external-test", result.stdout)
        self.assertIn("public.ipv4=unverified-no-external-request", result.stdout)
        self.assertNotIn("curl:", calls)

    def test_centos_7_is_reviewed_without_claiming_installation_failed(self):
        for version in ("7", "7.6"):
            with self.subTest(version=version):
                result, calls = self.run_host(os_id="centos", version=version)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("os.id=centos", result.stdout)
                self.assertIn("centos-7-eol-check-dependencies-not-an-install-failure", result.stdout)
                self.assertNotIn("curl:", calls)

    def test_other_distributions_are_not_forced_to_ubuntu(self):
        for os_id in ("debian", "rocky", "alpine", "arch", "opensuse-leap", "unknown"):
            with self.subTest(os_id=os_id):
                result, _ = self.run_host(os_id=os_id, version="test")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"os.id={os_id}", result.stdout)
                self.assertIn("os.review=verify-selected-release-support", result.stdout)

    def test_egress_request_is_explicit_ipv4_and_bypasses_environment_proxy(self):
        result, calls = self.run_host("--check-egress", HTTP_PROXY="http://192.0.2.30:8118")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("curl:-q -4 --noproxy *", calls)
        self.assertIn("--connect-timeout 5 --max-time 15 https://api.ipify.org/", calls)
        self.assertIn("public.ipv4.observed=203.0.113.9", result.stdout)
        self.assertIn("public.ipv4.scope=this-request-only", result.stdout)
        self.assertIn("public.inbound=unverified-requires-external-test", result.stdout)

    def test_failed_egress_remains_unverified(self):
        result, _ = self.run_host("--check-egress", MOCK_CURL_BODY="", MOCK_CURL_EXIT="7")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("public.ipv4=unverified-request-failed", result.stdout)
        self.assertNotIn("public.ipv4.observed=", result.stdout)

    def test_missing_curl_does_not_install_or_request(self):
        result, calls = self.run_host("--check-egress", MOCK_CURL_PRESENT="0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("public.ipv4=unverified-curl-missing", result.stdout)
        self.assertNotIn("curl:", calls)

    def test_non_ip_responses_are_not_reported_as_an_exit_ip(self):
        for body in ("<html>unexpected response</html>", "999.0.0.1", "203.0.113.9\nextra"):
            with self.subTest(body=body):
                result, _ = self.run_host("--check-egress", MOCK_CURL_BODY=body)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("public.ipv4=unverified-unexpected-response", result.stdout)
                self.assertNotIn("public.ipv4.observed=", result.stdout)

    def test_non_linux_host_stops_before_inventory(self):
        result, calls = self.run_host(MOCK_KERNEL="Darwin")
        self.assertEqual(result.returncode, 2)
        self.assertIn("target Linux VPS", result.stderr)
        self.assertNotIn("os.id=", result.stdout)
        self.assertEqual(calls, "")

    def test_unknown_option_stops_before_inventory(self):
        result, calls = self.run_host("--install")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown option", result.stderr)
        self.assertEqual(calls, "")


if __name__ == "__main__":
    unittest.main()
