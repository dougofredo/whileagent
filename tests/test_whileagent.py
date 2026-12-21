"""WhileAgent tests: run on macOS, Linux and Windows (GitHub Actions: .github/workflows/test.yml).

    python -m unittest discover -s tests -v

Standard library only. Scripts that read the home folder run as subprocesses with a stand-in home, so nothing
on the machine running the tests is touched. Several tests pin down bugs found on a real Windows PC.
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "plugin" / "scripts"
APP = ROOT / "plugin" / "app"
WINDOWS = os.name == "nt"
sys.path.insert(0, str(SCRIPTS))

import ctl            # noqa: E402
import hook           # noqa: E402
import setup_hooks    # noqa: E402


def env_for(home: Path, **extra) -> dict:
    """An environment whose home folder is `home` (HOME on macOS/Linux, USERPROFILE on Windows)."""
    env = {**os.environ, "HOME": str(home), "USERPROFILE": str(home), "PYTHONUTF8": "1", **extra}
    env.pop("CODEX_HOME", None)
    env.pop("COPILOT_HOME", None)
    return env


def run(args: list, home: Path, **extra) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *map(str, args)], env=env_for(home, **extra),
                          capture_output=True, text=True, encoding="utf-8", timeout=120)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Home(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="wa-home-"))

    def tearDown(self):
        ctl.rmtree(self.home)


class HookFiles(Home):
    AGENTS = ["cursor", "codex", "copilot", "droid", "antigravity"]

    def files(self) -> dict[str, Path]:
        h = self.home
        return {"cursor": h / ".cursor" / "hooks.json", "codex": h / ".codex" / "hooks.json",
                "copilot": h / ".copilot" / "hooks" / "whileagent.json",
                "antigravity": h / ".gemini" / "config" / "hooks.json"}

    def test_install_then_remove_leaves_nothing(self):
        r = run([SCRIPTS / "setup_hooks.py", "install", *self.AGENTS], self.home)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for agent, f in self.files().items():
            self.assertTrue(f.is_file(), agent)
            self.assertIn("whileagent", f.read_text(encoding="utf-8"), agent)
        r = run([SCRIPTS / "setup_hooks.py", "remove", *self.AGENTS], self.home)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for agent, f in self.files().items():
            self.assertFalse(f.exists(), f"{agent}: WhileAgent created it, so remove deletes it")

    def test_own_hooks_kept_and_file_restored_byte_for_byte(self):
        f = self.home / ".cursor" / "hooks.json"
        f.parent.mkdir(parents=True)
        original = b'{\r\n    "version": 1,\r\n    "hooks": {"stop": [{"command": "my-own-hook \xc3\xa9t\xc3\xa9"}]}\r\n}\r\n'
        f.write_bytes(original)
        run([SCRIPTS / "setup_hooks.py", "install", "cursor"], self.home)
        data = json.loads(f.read_text(encoding="utf-8"))
        commands = [e["command"] for e in data["hooks"]["stop"]]
        self.assertIn("my-own-hook été", commands)
        self.assertTrue(any("whileagent" in c for c in commands))
        run([SCRIPTS / "setup_hooks.py", "remove", "cursor"], self.home)
        self.assertEqual(f.read_bytes(), original)

    def test_session_end_timeout_is_3s(self):
        # Codex caps SessionEnd hooks at 3 s and warns about more.
        run([SCRIPTS / "setup_hooks.py", "install", "codex", "cursor"], self.home)
        codex = json.loads((self.home / ".codex" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(codex["SessionEnd"][0]["hooks"][0]["timeout"], 3)
        self.assertEqual(codex["Stop"][0]["hooks"][0]["timeout"], 5)
        cursor = json.loads((self.home / ".cursor" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(cursor["sessionEnd"][0]["timeout"], 3)

    def test_windows_paths_are_recognised(self):
        # The uninstaller missed every hook on Windows: inside JSON text the backslashes are doubled.
        cmd = 'cmd /c py -3 "C:\\Users\\me\\.whileagent\\hook.py" start cursor'
        self.assertTrue(setup_hooks.is_ours(cmd))
        self.assertTrue(setup_hooks.is_ours(json.dumps({"command": cmd})))
        self.assertFalse(setup_hooks.is_ours('py -3 "C:\\Tools\\other\\hook.py"'))

    def test_windows_style_file_is_cleaned(self):
        f = self.home / ".cursor" / "hooks.json"
        f.parent.mkdir(parents=True)
        f.write_text(json.dumps({"version": 1, "hooks": {"stop": [
            {"command": 'cmd /c py -3 "C:\\Users\\me\\.whileagent\\hook.py" stop cursor'},
            {"command": "mine.exe"}]}}), encoding="utf-8")
        r = run([SCRIPTS / "setup_hooks.py", "remove", "cursor"], self.home)
        self.assertIn("removed", r.stdout)
        self.assertEqual(json.loads(f.read_text(encoding="utf-8"))["hooks"]["stop"], [{"command": "mine.exe"}])

    def test_cmd_c_only_for_cursor(self):
        # Git Bash (used by some agents on Windows) would turn "/c" into a path.
        if not WINDOWS:
            self.skipTest("Windows-only command form")
        self.assertTrue(setup_hooks.command("cursor", "start").startswith("cmd /c "))
        self.assertFalse(setup_hooks.command("codex", "start").startswith("cmd /c "))


class HookScript(Home):
    def feed(self, chunks: list[bytes], close: bool, timeout: float = 2.0) -> tuple[bytes, float]:
        code = ("import sys, time; sys.path.insert(0, sys.argv[1]); import hook; t = time.time(); "
                f"p = hook.read_payload({timeout}); sys.stdout.write(repr((p, round(time.time() - t, 2)))); sys.stdout.flush()")
        pr = subprocess.Popen([sys.executable, "-c", code, str(SCRIPTS)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        for c in chunks:
            pr.stdin.write(c)
            pr.stdin.flush()
            time.sleep(0.2)
        if close:
            pr.stdin.close()
        out = pr.stdout.read()
        pr.stdout.close()
        if not pr.stdin.closed:
            pr.stdin.close()
        pr.wait(10)
        return eval(out)                                     # (bytes, seconds) from our own child

    def test_payload_when_input_is_closed(self):
        payload, _ = self.feed([b'{"session_id": "a"}'], close=True)
        self.assertEqual(json.loads(payload), {"session_id": "a"})

    def test_payload_when_input_stays_open(self):
        # Cursor on Windows never closes the hook's input: the hook used to wait until Cursor killed it.
        msg = b'{"conversation_id": "c1", "workspace_roots": ["/c:/Users/me/proj"]}'
        payload, seconds = self.feed([msg[:20], msg[20:]], close=False)
        self.assertEqual(payload, msg)
        self.assertLess(seconds, 3)                          # far below the agents' 5 s hook timeout

    def test_nothing_sent_input_open_gives_up(self):
        payload, seconds = self.feed([], close=False, timeout=0.5)
        self.assertEqual(payload, b"")
        self.assertLess(seconds, 3)                          # far below the agents' 5 s hook timeout

    def test_cursor_running_the_claude_plugin_hooks(self):
        self.assertTrue(hook.from_cursor(b'{"conversation_id": "c", "cursor_version": "2.0"}'))
        self.assertFalse(hook.from_cursor(b'{"session_id": "s", "transcript_path": "x"}'))
        self.assertFalse(hook.from_cursor(b""))

    def test_hook_logs_and_answers_cursor(self):
        (self.home / ".whileagent").mkdir()
        (self.home / ".whileagent" / "root").write_text(str(ROOT / "plugin"), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPTS / "hook.py"), "stop", "cursor"], input=b"{}",
                           env=env_for(self.home, WHILEAGENT_PORT=str(free_port())), capture_output=True, timeout=30)
        self.assertEqual(r.stdout.strip(), b"{}")
        self.assertIn("cursor stop", (self.home / ".whileagent" / "hooks.log").read_text(encoding="utf-8"))


class Control(Home):
    def test_rmtree_deletes_read_only_files(self):
        # git makes its files read-only on Windows; the uninstaller used to leave a half-deleted folder.
        d = self.home / "src" / ".git" / "objects" / "ab"
        d.mkdir(parents=True)
        f = d / "cd"
        f.write_text("x")
        os.chmod(f, stat.S_IREAD)
        ctl.rmtree(self.home / "src")
        self.assertFalse((self.home / "src").exists())

    def test_command_created_and_removed(self):
        r = run([SCRIPTS / "ctl.py", "install-command"], self.home)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        cmd = self.home / ".local" / "bin" / ("whileagent.cmd" if WINDOWS else "whileagent")
        self.assertTrue(cmd.is_file())
        text = cmd.read_text(encoding="utf-8")
        self.assertIn("made by WhileAgent's installer", text)
        if WINDOWS:
            self.assertIn("& exit /b", text)                  # no "batch file cannot be found" after uninstall
        r = run([SCRIPTS / "ctl.py", "uninstall"], self.home, WHILEAGENT_PORT=str(free_port()))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(cmd.exists())

    def test_output_never_crashes_on_old_code_pages(self):
        r = run([SCRIPTS / "ctl.py", "help"], self.home, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        self.assertEqual(r.returncode, 0, r.stderr)


@unittest.skipUnless(shutil.which("uv"), "needs uv to run the app")
class App(Home):
    def test_app_starts_and_follows_an_agent(self):
        port = free_port()
        base = f"http://127.0.0.1:{port}"
        (self.home / ".whileagent").mkdir()
        (self.home / ".whileagent" / "config.json").write_text('{"delay": 1, "idle": 0, "menubar": false}')
        log = open(self.home / "app.log", "w", encoding="utf-8")
        # cp1252 output: the app crashed on its first line (⏳) when the hook started it on Windows.
        proc = subprocess.Popen([shutil.which("uv"), "run", "--quiet", "--project", str(APP), "whileagent",
                                 "--no-window", "--port", str(port)], cwd=APP, stdout=log, stderr=subprocess.STDOUT,
                                env=env_for(self.home, PYTHONIOENCODING="cp1252", PYTHONUTF8="0"))
        try:
            def get(path):
                with urllib.request.urlopen(base + path, timeout=2) as r:
                    return json.load(r)

            def post(path, body=b"{}"):
                req = urllib.request.Request(base + path, data=body, method="POST", headers={"X-WhileAgent": "1"})
                with urllib.request.urlopen(req, timeout=2) as r:
                    return r.status

            end = time.time() + 120                          # first run: uv installs the packages
            while True:
                try:
                    health = get("/health")
                    break
                except OSError:
                    if proc.poll() is not None or time.time() > end:
                        log.close()
                        self.fail("app didn't start:\n" + (self.home / "app.log").read_text(encoding="utf-8", errors="replace"))
                    time.sleep(0.5)
            def becomes(working: bool) -> bool:
                until = time.time() + 5
                while time.time() < until:
                    if get("/health")["working"] == working:
                        return True
                    time.sleep(0.1)
                return False

            self.assertFalse(health["working"])
            self.assertEqual(post("/hook/start?agent=cursor", b'{"conversation_id": "c1"}'), 204)
            self.assertTrue(becomes(True), "not working after start")
            post("/hook/stop?agent=cursor", b'{"conversation_id": "c1"}')
            self.assertTrue(becomes(False), "still working after stop")
            post("/quit")
            proc.wait(15)
        finally:
            if proc.poll() is None:
                proc.kill()
            log.close()


class Version(unittest.TestCase):
    def test_release_tag_matches_plugin_version(self):
        ref = os.environ.get("GITHUB_REF", "")
        if not ref.startswith("refs/tags/v"):
            self.skipTest("only for release tags")
        version = json.loads((ROOT / "plugin" / ".claude-plugin" / "plugin.json").read_text())["version"]
        self.assertEqual(ref.removeprefix("refs/tags/v"), version,
                         "tag and plugin/.claude-plugin/plugin.json version differ")


if __name__ == "__main__":
    unittest.main()
