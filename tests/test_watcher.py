#!/usr/bin/env python3
"""Exercise the watcher with local IORegistry samples and a real loopback HTTP receiver."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import plistlib
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
WATCHER = ROOT / "bin" / "mac-unlock-notify"
READER = ROOT / "bin" / "read-lock-state.py"


@contextlib.contextmanager
def receiver(responses):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            payload = self.rfile.read(int(self.headers["Content-Length"]))
            requests.append(json.loads(payload))
            status = int(responses[min(len(requests), len(responses)) - 1])
            if status:
                self.send_response(status)
                self.end_headers()
                self.wfile.write(b"ok" if status == 200 else b"unavailable")
            else:
                self.close_connection = True

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/unlock", requests
        finally:
            server.shutdown()
            thread.join()


def run(*args, **kwargs):
    return subprocess.run(args, text=True, capture_output=True, timeout=35, **kwargs)


def scripted_watch(directory, states, debounce="0"):
    env = dict(os.environ, MAC_UNLOCK_CONFIG_DIR=str(directory),
               MAC_UNLOCK_DEBOUNCE_SECONDS=debounce)
    # The outer shell owns this FD; the real watch loop reads the next sample
    # from a shared stream, including when it calls read_lock_state in a subshell.
    script = """
source "$1"
exec 3<&0
read_lock_state() {
  local sample
  IFS= read -r sample <&3 || return 1
  [[ "$sample" != unknown ]] || return 1
  print -r -- "$sample"
}
integer remaining=$2
sleep() { remaining=$(( remaining - 1 )); (( remaining > 0 )) || exit 0; }
cmd_watch
"""
    result = run("/bin/zsh", "-c", script, "test", str(WATCHER), str(len(states)),
                 env=env, input="\n".join(states) + "\n")
    if result.returncode:
        raise AssertionError(result.stderr + result.stdout)
    return result.stdout


class WatcherTests(unittest.TestCase):
    def test_session_selection(self):
        uid = os.getuid()
        active = {"kCGSSessionOnConsoleKey": True, "kCGSSessionUserIDKey": uid}
        inactive = dict(active, kCGSSessionOnConsoleKey=False, CGSSessionScreenIsLocked=True)
        for label, data, expected in [
            ("unlocked macOS omits lock flag", {"IOConsoleUsers": [inactive, active]}, "unlocked"),
            ("locked", [{"IOConsoleUsers": [dict(active, CGSSessionScreenIsLocked=True)]}], "locked"),
            ("explicit unlocked", {"IOConsoleUsers": [dict(active, CGSSessionScreenIsLocked=False)]}, "unlocked"),
            ("another foreground user", {"IOConsoleUsers": [dict(active, kCGSSessionUserIDKey=uid+1)]}, None),
            ("inactive own session", {"IOConsoleUsers": [inactive]}, None),
            ("missing console", {}, None),
            ("unreadable sample", b"<invalid", None),
            ("ambiguous record", {"IOConsoleUsers": [active, active]}, None),
        ]:
            with self.subTest(label=label):
                raw = data if isinstance(data, bytes) else plistlib.dumps(data)
                result = subprocess.run(["/usr/bin/python3", str(READER)], input=raw, capture_output=True)
                self.assertEqual(result.returncode, 0 if expected else 1)
                self.assertEqual(result.stdout.decode().strip(), expected or "")
                self.assertFalse(result.stderr)

    def test_observed_edges_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp, receiver([200]) as (url, calls):
            root = Path(tmp)
            (root / "env").write_text(f"SLACK_WEBHOOK={url}\n")
            log = scripted_watch(root, ["unlocked", "unlocked", "locked", "unknown", "unlocked",
                                        "locked", "unlocked", "unlocked", "locked", "unlocked"])
            self.assertEqual(len(calls), 2)
            self.assertEqual(log.count("notified Slack (HTTP 200)"), 2)
            self.assertEqual(log.count("lock state unavailable"), 1)
            self.assertTrue(all(list(call) == ["text"] and call["text"].startswith("Mac unlocked") for call in calls))
            scripted_watch(root, ["unlocked", "unlocked"])
            self.assertEqual(len(calls), 2)
            scripted_watch(root, ["locked", "unlocked", "locked", "unlocked"], debounce="60")
            self.assertEqual(len(calls), 3)

    def test_unconfirmed_delivery_is_not_replayed(self):
        with tempfile.TemporaryDirectory() as tmp, receiver([503, 0, 200]) as (url, calls):
            root = Path(tmp)
            (root / "env").write_text(f"SLACK_WEBHOOK={url}\n")
            log = scripted_watch(root, ["locked", "unlocked", "unlocked", "locked", "unlocked",
                                        "unlocked", "locked", "unlocked"])
            self.assertEqual(len(calls), 3)
            self.assertEqual(log.count("delivery unconfirmed"), 2)
            self.assertEqual(log.count("notified Slack (HTTP 200)"), 1)
            self.assertNotIn(url, log)

    def test_unknown_status_fails(self):
        script = 'source "$1"; read_lock_state() { return 1; }; cmd_status'
        result = run("/bin/zsh", "-c", script, "test", str(WATCHER))
        self.assertEqual((result.returncode, result.stdout.strip()), (2, "unknown"))


def disposable_install():
    """Opt-in only: register the real agent in an empty, disposable graphical account."""
    home = Path.home()
    label = "com.mac-unlock-notify"
    service = f"gui/{os.getuid()}/{label}"
    config = home / ".config/mac-unlock-notify"
    executable = home / ".local/bin/mac-unlock-notify"
    library = home / ".local/libexec/mac-unlock-notify"
    plist = home / f"Library/LaunchAgents/{label}.plist"
    if any(p.exists() or p.is_symlink() for p in (config, executable, library, plist)) or run("launchctl", "print", service).returncode == 0:
        raise RuntimeError("Choose a disposable graphical account with no existing installation")

    def checked(*args):
        result = run(*map(str, args))
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
        return result

    with receiver([200]) as (url, calls):
        try:
            checked("zsh", ROOT/"install.sh", "--local-receiver", url, "--skip-test")
            checked("launchctl", "print", service)
            with plist.open("rb") as source:
                entry = plistlib.load(source)
            assert entry["ProgramArguments"] == ["/bin/zsh", str(library / "mac-unlock-notify"), "--watch"]
            assert (config / "env").stat().st_mode & 0o777 == 0o600
            assert (library / "read-lock-state.py").is_file() and executable.is_symlink()
            checked(executable, "--test")
            checked("launchctl", "kickstart", "-k", service)
            time.sleep(2)
            assert len(calls) == 1
            checked("zsh", ROOT/"uninstall.sh")
            assert (config/"env").exists() and not plist.exists() and not executable.exists() and not library.exists()
            assert run("launchctl", "print", service).returncode != 0
            checked("zsh", ROOT/"install.sh", "--skip-test")
            checked("launchctl", "print", service)
            checked(executable, "--test")
            assert len(calls) == 2
        finally:
            checked("zsh", ROOT/"uninstall.sh", "--purge")
        assert not config.exists() and run("launchctl", "print", service).returncode != 0
        print("Real launchd install, restart, retained config, reinstall and purge passed; two explicit loopback test receipts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--disposable-user", action="store_true")
    args = parser.parse_args()
    if args.disposable_user:
        disposable_install()
    else:
        unittest.main(argv=[__file__], verbosity=2)
