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

    def test_questions_count_as_needs_you(self):
        # Codex: approvals and its question tool; Claude (plugin hooks.json): its question and plan-approval tools
        run([SCRIPTS / "setup_hooks.py", "install", "codex"], self.home)
        codex = json.loads((self.home / ".codex" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertIn("input codex", json.dumps(codex["PermissionRequest"]))
        self.assertEqual(codex["PreToolUse"][0]["matcher"], "request_user_input")
        self.assertIn("input codex", json.dumps(codex["PreToolUse"]))
        plugin = json.loads((ROOT / "plugin" / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(plugin["PreToolUse"][0]["matcher"], "AskUserQuestion|ExitPlanMode")
        self.assertIn("hook.py\" input", plugin["PreToolUse"][0]["hooks"][0]["command"])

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

    def test_report_hides_home_and_projects(self):
        (self.home / ".whileagent").mkdir()
        (self.home / ".whileagent" / "hooks.log").write_text(f"10:00:00 claude start  abc  {self.home}/secret-project\n")
        r = run([SCRIPTS / "ctl.py", "report"], self.home, WHILEAGENT_PORT="9")    # nothing listens there: app not running
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("WhileAgent", r.stdout)
        self.assertIn("App: not running", r.stdout)
        self.assertIn("~/secret-project", r.stdout)
        self.assertNotIn(str(self.home), r.stdout)

    def test_command_created_and_removed(self):
        r = run([SCRIPTS / "ctl.py", "install-command"], self.home)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        cmd = self.home / ".local" / "bin" / ("whileagent.cmd" if WINDOWS else "whileagent")
        self.assertTrue(cmd.is_file())
        text = cmd.read_text(encoding="utf-8")
        self.assertIn("made by WhileAgent's installer", text)
        if WINDOWS:
            self.assertNotIn("exit /b", text.splitlines()[-1])  # it makes cmd re-read the (deleted) file
        r = run([SCRIPTS / "ctl.py", "uninstall"], self.home, WHILEAGENT_PORT=str(free_port()))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(cmd.exists())

    def test_output_never_crashes_on_old_code_pages(self):
        r = run([SCRIPTS / "ctl.py", "help"], self.home, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        self.assertEqual(r.returncode, 0, r.stderr)


@unittest.skipUnless(shutil.which("uv"), "needs uv to run the app")
def make_app(folder: Path, **manifest) -> Path:
    """A small valid app in `folder`; manifest fields can be overridden (None removes one)."""
    folder.mkdir(parents=True, exist_ok=True)
    m = {"name": "Test app", "icon": "🧪", "kind": "game", "version": "1.0.0", "description": "A test.",
         "entry": "index.html", "permissions": ["storage"], **manifest}
    (folder / "manifest.json").write_text(json.dumps({k: v for k, v in m.items() if v is not None}), encoding="utf-8")
    (folder / "index.html").write_text('<!DOCTYPE html><script src="/shell/sdk.js"></script><p>hi</p>', encoding="utf-8")
    return folder


class Apps(Home):
    """Apps you add: whileagent check / add / dev / remove / apps (plugin/app/userapps.py)."""

    def ctl(self, *args):
        return run([SCRIPTS / "ctl.py", *args], self.home, WHILEAGENT_COMMAND="whileagent", WHILEAGENT_PORT=str(free_port()))

    def test_check_accepts_a_good_app_and_explains_a_bad_one(self):
        good = make_app(self.home / "src" / "my-game")
        r = self.ctl("check", good)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("my-game", r.stdout)
        bad = make_app(self.home / "src" / "bad", id="sudoku", kind="toy", permissions=["camera"], version=None)
        (bad / "tool.exe").write_bytes(b"MZ")
        r = self.ctl("check", bad)
        self.assertEqual(r.returncode, 1)
        for words in ("built-in", '"kind"', '"permissions"', "tool.exe", '"version"'):
            self.assertIn(words, r.stdout)

    def test_add_list_remove_keeps_nothing_behind(self):
        src = make_app(self.home / "src" / "hello")
        (src / ".DS_Store").write_bytes(b"x")
        r = self.ctl("add", src)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        copy = self.home / ".whileagent" / "applets" / "hello"
        self.assertEqual(sorted(p.name for p in copy.iterdir()), ["index.html", "manifest.json"])
        self.assertIn("hello", self.ctl("apps").stdout)
        r = self.ctl("remove", "hello")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(copy.exists())
        self.assertTrue(src.exists(), "the original folder must stay")
        self.assertEqual(self.ctl("remove", "sudoku").returncode, 1, "built-in apps can't be removed")

    def test_zip_is_unpacked_safely(self):
        import zipfile
        good = self.home / "good.zip"
        with zipfile.ZipFile(good, "w") as z:
            src = make_app(self.home / "src" / "zipped")
            for f in src.iterdir():
                z.write(f, f"zipped/{f.name}")
        self.assertEqual(self.ctl("add", good).returncode, 0)
        self.assertTrue((self.home / ".whileagent" / "applets" / "zipped" / "index.html").is_file())
        evil = self.home / "evil.zip"
        with zipfile.ZipFile(evil, "w") as z:
            z.writestr("../../escaped.txt", "x")
            z.writestr("manifest.json", "{}")
        r = self.ctl("add", evil)
        self.assertEqual(r.returncode, 1)
        self.assertIn("unsafe path", r.stdout)
        self.assertFalse(any(self.home.parent.glob("escaped.txt")) or (self.home / "escaped.txt").exists())

    def test_store_apps_are_valid(self):
        # apps/ holds the apps you download rather than get built in (docs/STORE.md)
        folders = [d for d in (ROOT / "apps").iterdir() if d.is_dir()]
        self.assertTrue(folders)
        for d in folders:
            r = self.ctl("check", d)
            self.assertEqual(r.returncode, 0, f"{d.name}: {r.stdout}")
            self.assertNotIn("!", r.stdout, f"{d.name} has warnings: {r.stdout}")

    def test_dev_folder_is_used_in_place(self):
        src = make_app(self.home / "src" / "wip", kind="learn")
        self.assertEqual(self.ctl("dev", src).returncode, 0)
        links = json.loads((self.home / ".whileagent" / "dev-apps.json").read_text(encoding="utf-8"))
        self.assertEqual(Path(links["wip"]), src.resolve())
        self.assertIn("your folder", self.ctl("apps").stdout)
        self.assertEqual(self.ctl("remove", "wip").returncode, 0)
        self.assertFalse((self.home / ".whileagent" / "dev-apps.json").exists())
        self.assertTrue((src / "index.html").exists(), "removing a dev app must not touch its folder")


class Store(Home):
    """whileagent get: downloads from a store (a local one here), checks the sha256, installs; works from the saved list offline."""

    def setUp(self):
        super().setUp()
        import functools, hashlib, threading, zipfile
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        site = self.home / "site" / "store"
        site.mkdir(parents=True)
        src = make_app(self.home / "src" / "puzzle", id="puzzle")
        with zipfile.ZipFile(site / "puzzle-1.0.0.zip", "w") as z:
            for f in src.iterdir():
                z.write(f, f"puzzle/{f.name}")
        data = (site / "puzzle-1.0.0.zip").read_bytes()
        (site / "catalog.json").write_text(json.dumps({"format": 1, "apps": [
            {"id": "puzzle", "name": "Test app", "version": "1.0.0", "kind": "game", "icon": "🧪", "description": "A test.",
             "permissions": ["storage"], "zip": "puzzle-1.0.0.zip", "size": len(data), "sha256": hashlib.sha256(data).hexdigest()},
            {"id": "broken", "name": "No checksum", "version": "1.0.0", "zip": "x-1.0.0.zip"}]}), encoding="utf-8")
        handler = functools.partial(SimpleHTTPRequestHandler, directory=str(self.home / "site"))
        handler.log_message = lambda *a: None
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.store = f"http://127.0.0.1:{self.server.server_address[1]}/store/"

    def stop_store(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def tearDown(self):
        self.stop_store()
        super().tearDown()

    def ctl(self, *args, store=None):
        return run([SCRIPTS / "ctl.py", *args], self.home, WHILEAGENT_COMMAND="whileagent",
                   WHILEAGENT_STORE=store or self.store, WHILEAGENT_PORT=str(free_port()))

    def test_get_lists_installs_and_offers_updates(self):
        r = self.ctl("apps")
        self.assertIn("whileagent get puzzle", r.stdout)
        self.assertNotIn("broken", r.stdout, "entries without a checksum are ignored")
        r = self.ctl("get", "puzzle")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        manifest = self.home / ".whileagent" / "applets" / "puzzle" / "manifest.json"
        self.assertTrue(manifest.is_file())
        self.assertIn("(installed)", self.ctl("apps").stdout)
        m = json.loads(manifest.read_text(encoding="utf-8")); m["version"] = "0.5.0"
        manifest.write_text(json.dumps(m), encoding="utf-8")
        self.assertIn("update: whileagent get puzzle", self.ctl("apps").stdout)
        self.assertEqual(self.ctl("get", "puzzle").returncode, 0)
        self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["version"], "1.0.0")

    def test_a_changed_download_is_refused(self):
        with open(self.home / "site" / "store" / "puzzle-1.0.0.zip", "ab") as f:
            f.write(b"tampered")
        r = self.ctl("get", "puzzle")
        self.assertEqual(r.returncode, 1)
        self.assertIn("doesn't match", r.stdout)
        self.assertFalse((self.home / ".whileagent" / "applets" / "puzzle").exists())

    def test_offline_uses_the_saved_list(self):
        self.ctl("apps")                                       # saves the list
        saved = self.home / ".whileagent" / "store" / "catalog.json"
        d = json.loads(saved.read_text(encoding="utf-8")); d["fetched"] = 0
        saved.write_text(json.dumps(d), encoding="utf-8")
        self.stop_store()
        r = self.ctl("apps")
        self.assertIn("Offline", r.stdout)
        self.assertIn("puzzle", r.stdout)
        self.assertEqual(self.ctl("get", "nope").returncode, 1)

    def test_only_https_stores(self):
        r = self.ctl("get", "puzzle", store="http://example.com/store/")
        self.assertEqual(r.returncode, 1)
        self.assertIn("not a safe address", r.stdout)


class App(Home):
    def test_app_starts_and_follows_an_agent(self):
        port = free_port()
        base = f"http://127.0.0.1:{port}"
        (self.home / ".whileagent").mkdir()
        (self.home / ".whileagent" / "config.json").write_text('{"delay": 1, "idle": 0, "menubar": false}')
        make_app(self.home / ".whileagent" / "applets" / "added-one")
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
            # an app you added is listed and served, with the policy that keeps it offline
            self.assertIn("added-one", get("/applets/index.json"))
            with urllib.request.urlopen(base + "/applets/added-one/", timeout=2) as r:
                csp = r.headers["Content-Security-Policy"]
            self.assertIn("connect-src http://127.0.0.1", csp)
            self.assertIn("default-src 'none'", csp)
            # look and sound settings: kept when valid, ignored when not
            post("/config", json.dumps({"theme": "light", "text": "large", "sounds": True}).encode())
            post("/config", json.dumps({"theme": "pink", "text": "huge", "sounds": "yes"}).encode())
            cfg = get("/health")["config"]
            self.assertEqual((cfg["theme"], cfg["text"], cfg["sounds"]), ("light", "large", True))
            # an Antigravity swarm: a subagent's event arriving just after the final Stop doesn't reopen the turn
            root = {"cwd": "/x/p", "rootConversationId": "R"}
            post("/hook/start?agent=antigravity", json.dumps({**root, "conversationId": "R"}).encode())
            self.assertTrue(becomes(True))
            post("/hook/stop?agent=antigravity", json.dumps({**root, "conversationId": "R"}).encode())
            post("/hook/working?agent=antigravity", json.dumps({**root, "conversationId": "SUB"}).encode())
            self.assertTrue(becomes(False), "a late subagent event reopened the finished turn")
            self.assertTrue(time.sleep(0.5) or not get("/health")["working"])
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


class WindowSize(Home):
    def test_size_is_remembered_and_kept_sensible(self):
        code = ("import sys, json, time, pathlib; sys.path.insert(0, sys.argv[1]); import whileagent as w; "
                "home = pathlib.Path(sys.argv[2]) / '.whileagent'; home.mkdir(); w.HOME = home; "
                "print(json.dumps([w.window_size({}), w.window_size({'window': {'w': 99, 'h': 9999}}), "
                "w.window_size({'window': 'junk'})])); "
                "cfg = {}; on = w.remember_size(cfg); on(700, 500); on(810, 560); time.sleep(1.3); "
                "print((home / 'config.json').read_text())")
        out = subprocess.run([shutil.which("uv"), "run", "--quiet", "--project", str(APP), "python", "-c", code, str(APP), str(self.home)],
                             cwd=APP, capture_output=True, text=True, timeout=180, env=env_for(self.home))
        self.assertEqual(out.returncode, 0, out.stderr)
        sizes, saved = out.stdout.split("\n", 1)
        self.assertEqual(json.loads(sizes), [[620, 430], [480, 1400], [620, 430]])
        self.assertEqual(json.loads(saved)["window"], {"w": 810, "h": 560})   # only the last size, once you stop


class Decks(unittest.TestCase):
    def test_built_in_anki_decks_are_up_to_date(self):
        # tools/decks/*.apkg become Flashcards' built-in decks: python3 tools/decks/build.py
        sys.path.insert(0, str(ROOT / "tools" / "decks"))
        import build
        out = ROOT / "plugin" / "app" / "web" / "applets" / "flashcards" / "decks"
        index = json.loads((out / "index.json").read_text(encoding="utf-8"))
        for deck_id, deck in build.built().items():
            self.assertIn(deck_id, index)
            f = out / f"{deck_id}.json"
            self.assertTrue(f.is_file(), f"{deck_id}: run python3 tools/decks/build.py")
            self.assertEqual(json.loads(f.read_text(encoding="utf-8")), deck, f"{deck_id} changed: run python3 tools/decks/build.py")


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
