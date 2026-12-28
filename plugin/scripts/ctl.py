"""WhileAgent control. Works the same on macOS, Linux and Windows.

The installer puts a `whileagent` command on your PATH that runs this file, so these all work as
`whileagent <command>` (or `--command`):

    on | off | show | status | launch | help
    setup   [cursor] [codex] [copilot] [droid] [antigravity]
    unsetup [cursor] [codex] [copilot] [droid] [antigravity]
    update                       get the latest WhileAgent and restart it
    uninstall [--purge]          remove WhileAgent from every agent and this computer
    install-command              (re)create the `whileagent` command (the installer runs this)
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import tempfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent / "app"
STATE = Path.home() / ".whileagent"
PORT = int(os.environ.get("WHILEAGENT_PORT") or 8777)
BASE = f"http://127.0.0.1:{PORT}"
WINDOWS = os.name == "nt"
# the `whileagent` command, in the folder uv's installer puts on your PATH (Windows: a .cmd file)
COMMAND = Path.home() / ".local" / "bin" / ("whileagent.cmd" if WINDOWS else "whileagent")
COMMAND_MARK = "whileagent command, made by WhileAgent's installer"
REPO = os.environ.get("WHILEAGENT_REPO") or "https://github.com/dougofredo/whileagent"
SRC = STATE / "src"                                          # where the installers put WhileAgent
# Installed copies follow GitHub releases (WHILEAGENT_CHANNEL=main: the latest commit instead).
# A development folder (any git folder other than ~/.whileagent/src) always just does git pull.
CHANNEL = os.environ.get("WHILEAGENT_CHANNEL") or "release"
sys.path.insert(0, str(APP))
import userapps  # noqa: E402  (apps you add: plugin/app/userapps.py, standard library only)


def latest_release() -> str | None:
    """The newest release tag on GitHub (e.g. v0.2.0), or None if there is none or GitHub can't be reached."""
    slug = REPO.rstrip("/").removeprefix("https://github.com/")
    req = urllib.request.Request(f"https://api.github.com/repos/{slug}/releases/latest",
                                 headers={"Accept": "application/vnd.github+json", "User-Agent": "whileagent"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            tag = json.load(r).get("tag_name")
        return tag if isinstance(tag, str) and tag else None
    except (OSError, ValueError):
        return None


def utf8_output() -> None:
    """Print UTF-8 (the ✓ marks) even where Windows would use an old code page: never crash on a character."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def call(path: str, post: bool = False, timeout: float = 1.0):
    """GET or POST the app; returns the response body (bytes), or None if it isn't running."""
    req = urllib.request.Request(BASE + path, data=b"" if post else None, method="POST" if post else "GET",
                                 headers={"X-WhileAgent": "1"} if post else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except OSError:
        return None


def running() -> bool:
    return call("/health", timeout=0.5) is not None


def find_uv() -> str | None:
    """uv on PATH, or where its installers put it (apps like Cursor may start hooks with a short PATH)."""
    found = shutil.which("uv")
    if found:
        return found
    home = Path.home()
    exe = "uv.exe" if WINDOWS else "uv"
    for d in (home / ".local" / "bin", home / ".cargo" / "bin", Path("/opt/homebrew/bin"), Path("/usr/local/bin"),
              Path(os.environ.get("LOCALAPPDATA", home)) / "uv" / "bin"):
        if (d / exe).exists():
            return str(d / exe)
    return None


def launch(quiet: bool = False) -> bool:
    """Start the app in the background, detached so it outlives the hook and the agent session."""
    if running():
        return True
    uv = find_uv()
    if not uv:
        if not quiet:
            print("WhileAgent needs uv (https://docs.astral.sh/uv/). Install it, then run /whileagent:on again.")
        return False
    STATE.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    with open(STATE / "app.log", "ab") as logf:
        args = dict(cwd=APP, stdin=subprocess.DEVNULL, stdout=logf, stderr=subprocess.STDOUT, close_fds=True, env=env)
        cmd = [uv, "run", "--quiet", "whileagent"]
        if not WINDOWS:
            subprocess.Popen(cmd, start_new_session=True, **args)
            return True
        # Windows: a hidden console (CREATE_NO_WINDOW) that uv and Python share, so no console box flashes up
        # ("detached" made Windows open a new, visible console for Python). Own process group, and out of the
        # agent's job if allowed, so the app outlives the hook that started it.
        NO_WINDOW, NEW_GROUP, BREAKAWAY = 0x08000000, 0x00000200, 0x01000000
        try:
            subprocess.Popen(cmd, creationflags=NO_WINDOW | NEW_GROUP | BREAKAWAY, **args)
        except OSError:                      # the job doesn't allow breaking away
            subprocess.Popen(cmd, creationflags=NO_WINDOW | NEW_GROUP, **args)
    return True


def wait_running(seconds: float) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if running():
            return True
        time.sleep(0.5)
    return running()


def on():
    (STATE / "off").unlink(missing_ok=True)
    if not launch():
        return
    if wait_running(10):
        print("WhileAgent is on. The popup appears when your agent works for a while.")
    else:
        print(f"WhileAgent is starting (first run installs its dependencies). Log: {STATE / 'app.log'}")


def off():
    (STATE / "off").touch()
    if running():
        call("/quit", post=True)
    print("WhileAgent is off. Turn it back on with /whileagent:on.")


def show():
    (STATE / "off").unlink(missing_ok=True)
    if not launch():
        return
    wait_running(5)
    if call("/window/show", post=True) is not None:
        print("WhileAgent window opened.")
    else:
        print(f"WhileAgent is still starting. Log: {STATE / 'app.log'}")


def status():
    if (STATE / "off").exists():
        print("WhileAgent is off (/whileagent:on to enable).")
        return
    body = call("/health")
    if body is None:
        print("WhileAgent is on but not running yet; it starts with your next prompt.")
        return
    d = json.loads(body)
    c = d.get("config", {})
    print(f"WhileAgent is running ({'working' if d.get('working') else 'idle'}): popup after {c.get('delay')}s "
          f"of work, focus {'on' if c.get('focus') else 'off'}. Settings: {STATE / 'config.json'}")


ISSUES = "https://github.com/dougofredo/whileagent/issues/new?template=bug.yml"


def bug_report() -> int:
    """What a bug report needs, ready to paste: versions, system, which agents are connected, the app's state and the
    end of the logs. Project names are left out, and your home folder shows as ~."""
    import platform
    home = str(Path.home())
    tidy = lambda t: t.replace(home, "~").replace(home.replace("\\", "/"), "~")

    def tail(name: str, n: int) -> str:
        try:
            return "\n".join((STATE / name).read_text(encoding="utf-8", errors="replace").splitlines()[-n:])
        except OSError:
            return "(none)"
    try:
        version = json.loads((HERE.parent / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        version = "?"
    lines = [f"WhileAgent {version} · {tidy(str(HERE.parent))} · channel {CHANNEL}",
             f"System: {platform.platform()} · Python {platform.python_version()}",
             f"Off switch: {'on (WhileAgent is off)' if (STATE / 'off').exists() else 'no'}"]
    body = call("/health")
    if body is None:
        lines.append("App: not running")
    else:
        d = json.loads(body)
        c = d.get("config", {})
        keep = {k: c.get(k) for k in ("delay", "idle", "focus", "menubar", "pick", "theme", "text", "sounds")}
        sessions = ", ".join(f"{r.get('agent')}:{r.get('state')}" for r in d.get("list", [])) or "none"
        lines += [f"App: running · {'working' if d.get('working') else 'idle'} · window {'shown' if d.get('shown') else 'hidden'}",
                  f"Settings: {json.dumps(keep)}", f"Sessions (project names left out): {sessions}"]
    try:
        import setup_hooks
        hooks_now = [f"{n} {'connected' if setup_hooks.installed(n) else '-'}" for n in setup_hooks.AGENTS]
    except Exception as e:                              # a broken hooks file is itself worth reporting
        hooks_now = [f"(couldn't read: {e})"]
    lines.append("Claude Code: " + ("found" if shutil.which("claude") else "not found") + " · " + " · ".join(hooks_now))
    text = tidy("\n".join(lines) + "\n\nhooks.log (last 30 lines):\n" + tail("hooks.log", 30)
                + "\n\napp.log (last 15 lines):\n" + tail("app.log", 15))
    print("Paste this into your report (read it first; edit anything you'd rather not share):")
    print(ISSUES + "\n")
    print("```\n" + text + "\n```")
    return 0


DATA = ("config.json", "whileagent.db", "whileagent.db-wal", "whileagent.db-shm",    # your settings and progress
        "media",                                                                          # imported decks' pictures and sounds
        "applets", "dev-apps.json",                                                       # apps you added
        "stats.json", "storage.json", "stats.json.imported", "storage.json.imported")    # (older versions)


def uninstall(purge: bool):
    """Remove WhileAgent everywhere. Your settings and progress stay unless purge is set."""
    print("Removing WhileAgent", flush=True)
    if running():
        call("/quit", post=True)
        end = time.time() + 5
        while running() and time.time() < end:
            time.sleep(0.2)
        print("✓ app stopped" if not running() else "! the app is still running; quit it from its menu-bar icon", flush=True)
    # hooks of the other agents (only WhileAgent's entries; see setup_hooks.write_back)
    subprocess.call([sys.executable, str(HERE / "setup_hooks.py"), "remove"])
    # the Claude Code plugin
    claude = shutil.which("claude")
    if claude:
        try:
            r = subprocess.run([claude, "plugin", "uninstall", "whileagent@whileagent"], capture_output=True, text=True, timeout=60)
            subprocess.run([claude, "plugin", "marketplace", "remove", "whileagent"], capture_output=True, text=True, timeout=60)
            sys.stdout.flush()
            print("✓ claude: plugin removed" if r.returncode == 0
                  else "- claude: plugin was not installed")
        except (OSError, subprocess.TimeoutExpired):
            print("! claude: could not remove the plugin; run: claude plugin uninstall whileagent@whileagent")
    # the `whileagent` command
    if remove_command():
        print(f"✓ removed the whileagent command ({COMMAND})")
    # WhileAgent's own folder
    if STATE.exists():
        keep = [] if purge else [f for f in DATA if (STATE / f).exists()]
        for item in STATE.iterdir():
            if item.name in keep:
                continue
            if item.is_dir() and not item.is_symlink():
                rmtree(item)
            else:
                item.unlink(missing_ok=True)
        if not keep:
            rmtree(STATE)
            print(f"✓ deleted {STATE}")
        else:
            print(f"✓ cleaned {STATE}: kept your settings and progress ({', '.join(keep)})")
            print("  To delete those too, add --purge (or delete the folder: "
                  + (f"Remove-Item -Recurse {STATE})" if WINDOWS else "rm -rf ~/.whileagent)"))


def rmtree(path: Path) -> None:
    """Delete a folder, read-only files included (git makes its files read-only on Windows: a plain
    shutil.rmtree would skip them and leave a half-deleted folder behind)."""
    import stat

    def retry(func, p, _exc):
        if func not in (os.unlink, os.remove, os.rmdir):
            return                               # (e.g. a folder it couldn't open: nothing to retry)
        try:
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
            func(p)
        except Exception:
            pass
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=retry)
    else:
        shutil.rmtree(path, onerror=retry)


def stop_app() -> bool:
    """Quit the app if it runs; True if it was running. (Windows locks the files of a running app.)"""
    if not running():
        return False
    call("/quit", post=True)
    end = time.time() + 8
    while running() and time.time() < end:
        time.sleep(0.2)
    return True


def download(dest: Path, tag: str | None = None) -> None:
    """Fetch WhileAgent from GitHub as a zip (no git needed) into dest, replacing what is there: the release
    `tag`, or the latest commit on main. The app's Python environment (.venv) is carried over."""
    url = f"{REPO}/archive/refs/tags/{tag}.zip" if tag else f"{REPO}/archive/refs/heads/main.zip"
    with tempfile.TemporaryDirectory(dir=STATE) as tmp:
        zpath = Path(tmp) / "whileagent.zip"
        with urllib.request.urlopen(url, timeout=60) as r, open(zpath, "wb") as out:
            shutil.copyfileobj(r, out)
        with zipfile.ZipFile(zpath) as z:
            z.extractall(tmp)
        top = next(p for p in Path(tmp).iterdir() if p.is_dir() and (p / "plugin" / "scripts" / "ctl.py").is_file())
        (top / ".whileagent-download").write_text(f"{tag or 'main'}\n{url}\n{time.strftime('%Y-%m-%d %H:%M')}\n", encoding="utf-8")
        venv = dest / "plugin" / "app" / ".venv"
        if venv.is_dir():
            shutil.move(str(venv), str(top / "plugin" / "app" / ".venv"))
        old = dest.with_name(dest.name + ".old")
        if old.exists():
            rmtree(old)
        if dest.exists():
            dest.rename(old)
        shutil.move(str(top), str(dest))
        if old.exists():
            rmtree(old)


def git_out(git: str, repo: Path, *args: str) -> tuple[int, str]:
    r = subprocess.run([git, "-C", str(repo), *args], capture_output=True, text=True)
    return r.returncode, (r.stdout.strip() or r.stderr.strip())


def update() -> int:
    """Get the latest WhileAgent. An installed copy (~/.whileagent/src) moves to the newest GitHub release
    (git or download); a development folder does git pull."""
    repo = HERE.parent.parent                    # .../whileagent  (HERE is .../whileagent/plugin/scripts)
    is_repo = (repo / "plugin" / ".claude-plugin" / "plugin.json").is_file()
    if not is_repo:
        print("This copy is Claude Code's plugin: Claude Code updates it.\n"
              "  claude plugin marketplace update whileagent, then start a new Claude session.")
        return 0
    installed = repo.resolve() == SRC.resolve()
    tag = latest_release() if installed and CHANNEL == "release" else None
    if installed and CHANNEL == "release" and not tag:
        print("  (no release found on GitHub, or GitHub unreachable: using the latest commit)")
    git = shutil.which("git")
    if (repo / ".git").exists():
        if not git:
            print(f"! {repo} is a git folder but git isn't installed: update it with git, or reinstall.")
            return 1
        if tag:
            code, current = git_out(git, repo, "describe", "--tags", "--exact-match")
            if code == 0 and current == tag:
                print(f"✓ already the latest release ({tag})")
                return 0
            was_running = stop_app()
            code, msg = git_out(git, repo, "fetch", "--quiet", "--depth", "1", "origin", f"refs/tags/{tag}:refs/tags/{tag}")
            if code == 0:
                code, msg = git_out(git, repo, "checkout", "--quiet", tag)
            if code != 0:
                print(f"! could not move {repo} to {tag}:\n{msg}")
                return 1
            print(f"✓ updated to {tag}")
        else:
            was_running = stop_app()
            code, branch = git_out(git, repo, "symbolic-ref", "-q", "--short", "HEAD")
            if code != 0 and installed:          # a release checkout, following main again: back onto main
                code, msg = git_out(git, repo, "fetch", "--quiet", "--depth", "1", "origin", "main")
                if code == 0:
                    code, msg = git_out(git, repo, "checkout", "--quiet", "-B", "main", "FETCH_HEAD")
            else:
                code, msg = git_out(git, repo, "pull", "--ff-only")
            if code != 0:
                print(f"! git pull failed in {repo}:\n{msg}")
                return 1
            print(f"✓ updated {repo} (latest commit)")
    else:
        marker = repo / ".whileagent-download"
        have = marker.read_text(encoding="utf-8").split("\n", 1)[0] if marker.is_file() else ""
        if tag and have == tag:
            print(f"✓ already the latest release ({tag})")
            return 0
        was_running = stop_app()
        try:
            download(repo, tag)
        except (OSError, StopIteration, zipfile.BadZipFile) as e:
            print(f"! could not download the update: {e}")
            return 1
        print(f"✓ downloaded WhileAgent {tag or '(latest commit)'} to {repo}")
    if not installed:
        refresh_src(git)
    update_claude_plugin()
    if was_running and not (STATE / "off").exists():
        launch(quiet=True)
        print("✓ restarted the app")
    return 0


def refresh_src(git: str | None) -> None:
    """Run from a development folder: also bring ~/.whileagent/src up to date when it's there, because Claude Code
    installs its plugin from that copy (its 'whileagent' marketplace). It follows releases, like any installed copy."""
    if not (SRC / ".git").exists() or not git:
        return
    tag = latest_release() if CHANNEL == "release" else None
    if tag:
        code, current = git_out(git, SRC, "describe", "--tags", "--exact-match")
        if code == 0 and current == tag:
            return
        code, msg = git_out(git, SRC, "fetch", "--quiet", "--depth", "1", "origin", f"refs/tags/{tag}:refs/tags/{tag}")
        if code == 0 and git_out(git, SRC, "merge-base", "--is-ancestor", tag, "HEAD")[0] == 0:
            return                               # already newer than the release (e.g. following main): never go back
        if code == 0:
            code, msg = git_out(git, SRC, "checkout", "--quiet", tag)
    else:
        code, msg = git_out(git, SRC, "fetch", "--quiet", "--depth", "1", "origin", "main")
        if code == 0:
            code, msg = git_out(git, SRC, "checkout", "--quiet", "-B", "main", "FETCH_HEAD")
    print(f"✓ updated {SRC} too (Claude Code installs from it)" if code == 0 else f"! could not update {SRC}:\n{msg}")


def update_claude_plugin() -> None:
    """Have Claude Code pick up the new version (its marketplace, then the plugin), if it has WhileAgent."""
    claude = shutil.which("claude")
    if not claude:
        return
    try:
        subprocess.run([claude, "plugin", "marketplace", "update", "whileagent"], capture_output=True, timeout=60)
        r = subprocess.run([claude, "plugin", "update", "whileagent@whileagent"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return
    out = (r.stdout + r.stderr).strip()
    m = re.search(r"from (\S+) to (\S+)", out)
    if r.returncode == 0 and m:
        print(f"✓ Claude Code plugin updated ({m.group(1)} → {m.group(2)}): start a new Claude session to use it")
    elif r.returncode == 0:
        print("✓ Claude Code plugin is up to date")


def install_command() -> None:
    """Create ~/.local/bin/whileagent, a tiny script that runs this file. Never replaces someone else's file."""
    if COMMAND.exists() and COMMAND_MARK not in COMMAND.read_text(errors="replace"):
        print(f"! {COMMAND} already exists and isn't WhileAgent's: left alone. Use: python3 {HERE / 'ctl.py'} …")
        return
    COMMAND.parent.mkdir(parents=True, exist_ok=True)
    ctl = HERE / "ctl.py"
    if WINDOWS:
        # The Python running this (the installer found or installed it) runs the command too.
        COMMAND.write_text(f"""@echo off
rem {COMMAND_MARK} ("whileagent uninstall" removes it)
if not exist "{ctl}" (
  echo WhileAgent isn't installed any more. Delete this command: del "%~f0" 1>&2
  exit /b 1
)
set WHILEAGENT_COMMAND=whileagent
"{sys.executable}" "{ctl}" %*
""", encoding="utf-8")
    else:
        COMMAND.write_text(f"""#!/bin/sh
# {COMMAND_MARK} ("whileagent uninstall" removes it)
CTL='{ctl}'
if [ ! -f "$CTL" ]; then
  echo "WhileAgent isn't installed any more ($CTL is gone). Remove this command: rm $0" >&2
  exit 1
fi
WHILEAGENT_COMMAND=whileagent exec python3 "$CTL" "$@"
""")
        COMMAND.chmod(0o755)
    on_path = str(COMMAND.parent) in os.environ.get("PATH", "").split(os.pathsep)
    print(f"✓ command: whileagent (try: whileagent help)" + ("" if on_path else
          f"\n  {COMMAND.parent} isn't on your PATH yet: open a new terminal"
          + ("" if WINDOWS else ", or add it to your shell profile")))


DELETE_LATER = """import os, sys, time
for _ in range(20):                      # up to ~10 s: until the batch file is no longer in use
    time.sleep(0.5)
    try:
        os.remove(sys.argv[1])
        break
    except FileNotFoundError:
        break
    except OSError:
        pass
"""


def remove_command() -> bool:
    try:
        if not (COMMAND.exists() and COMMAND_MARK in COMMAND.read_text(errors="replace")):
            return False
        if WINDOWS and os.environ.get("WHILEAGENT_COMMAND"):
            # We are running *from* whileagent.cmd: Windows re-reads a batch file while it runs, so deleting it
            # now ends in "The batch file cannot be found" (and exit code 1). Delete it once the command is done.
            # A tiny Python step (not cmd: its quoting garbles a quoted path passed this way), hidden.
            later = [sys.executable, "-c", DELETE_LATER, str(COMMAND)]
            io = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
            NO_WINDOW, NEW_GROUP, BREAKAWAY = 0x08000000, 0x00000200, 0x01000000
            try:
                subprocess.Popen(later, creationflags=NO_WINDOW | NEW_GROUP | BREAKAWAY, **io)
            except OSError:                  # the job doesn't allow breaking away
                subprocess.Popen(later, creationflags=NO_WINDOW | NEW_GROUP, **io)
            return True
        COMMAND.unlink()
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- apps you add (see plugin/app/userapps.py)

def apps() -> int:
    builtin = userapps.builtin_ids()
    print("Built in: " + ", ".join(builtin))
    added = userapps.added()
    if not added:
        print("Added: none yet. Add one with: whileagent add <folder or .zip>")
    for app_id, a in added.items():
        m, errors, _ = userapps.check(a["root"], app_id)
        name = (m or {}).get("name") or app_id
        where = f"your folder {a['root']}" if a["dev"] else "installed"
        print(f"  {app_id:<14} {name} ({where})" + (f"  ! broken: {errors[0]}" if errors else ""))
    try:
        store, note = userapps.catalog()
    except userapps.AppError as e:
        print(f"Store: {e}")
        return 0
    store = [a for a in store if userapps.state_of(a) != "builtin"]
    if store:
        print("In the store" + (f" ({note.rstrip('.')})" if note else "") + ":")
        for a in store:
            st = userapps.state_of(a)
            tag = {"get": "whileagent get " + a["id"], "update": f"update: whileagent get {a['id']}",
                   "installed": "installed", "dev": "your folder"}[st]
            print(f"  {a['id']:<14} {a['name']} {a['version']}  ({tag})")
    return 0


def get_app(app_id: str | None) -> int:
    if not app_id:
        print("usage: whileagent get <app>   (see: whileagent apps)", file=sys.stderr)
        return 2
    print(f"Getting {app_id} from the store…", flush=True)
    try:
        m, warnings = userapps.get(app_id)
    except userapps.AppError as e:
        print(f"✗ {e}")
        return 1
    print(f"✓ {m['name']} {m.get('version', '')} is ready: it's in the {'Learn' if m.get('kind') == 'learn' else 'Games'} tab.")
    return 0


def report(errors: list[str], warnings: list[str]) -> None:
    for e in errors:
        print(f"  ✗ {e}")
    for w in warnings:
        print(f"  ! {w}")


def check_app(target: str | None) -> int:
    if not target:
        print("usage: whileagent check <folder>", file=sys.stderr)
        return 2
    m, errors, warnings = userapps.check(Path(target).expanduser())
    if errors:
        print(f"✗ {target} is not ready:")
        report(errors, warnings)
        return 1
    print(f"✓ {m['name']} ({m['id']}) is a valid WhileAgent app")
    report([], warnings)
    return 0


def add_app(target: str | None, as_dev: bool) -> int:
    if not target:
        print(f"usage: whileagent {'dev' if as_dev else 'add'} <folder{'' if as_dev else ' or .zip'}>", file=sys.stderr)
        return 2
    try:
        m, warnings = (userapps.dev if as_dev else userapps.add)(Path(target))
    except userapps.AppError as e:
        print(f"✗ can't add {target}:")
        report(str(e).splitlines(), [])
        return 1
    if as_dev:
        print(f"✓ {m['name']} runs from {Path(target).expanduser().resolve()}: edit its files, reopen it to see changes")
    else:
        print(f"✓ added {m['name']} ({m['id']})")
    report([], warnings)
    print(f"  It's in the {'Learn' if m.get('kind') == 'learn' else 'Games'} tab" + (" (open the tab again if the window is open)." if running() else "."))
    return 0


def remove_app(app_id: str | None) -> int:
    if not app_id:
        print("usage: whileagent remove <app id>   (see: whileagent apps)", file=sys.stderr)
        return 2
    if app_id in userapps.builtin_ids():
        print(f"{app_id} is built in; hide it in Settings instead.")
        return 1
    done = userapps.remove(app_id)
    if not done:
        print(f"no added app called {app_id} (see: whileagent apps)")
        return 1
    print(f"✓ {app_id}: {done}. Your progress in it is kept.")
    return 0


HELP = """WhileAgent: a quick game or a few flashcards while your coding agent works.

  {p} status                 is it running, and the settings
  {p} show                   open the window now
  {p} on | off               turn the popup on or off
  {p} setup cursor codex …   connect more agents (cursor, codex, copilot, droid, antigravity)
  {p} unsetup cursor …       disconnect agents
  {p} update                 get the latest WhileAgent
  {p} apps                   list the apps, built in and added
  {p} get <app>              get an app from the store (again: update it)
  {p} add <folder|zip>       add an app from a folder or a zip
  {p} remove <app>           remove an app you added (keeps your progress)
  {p} dev <folder>           run an app you're making, straight from its folder
  {p} check <folder>         is this folder a valid app?
  {p} report                 details to paste into a bug report
  {p} uninstall              remove WhileAgent (keeps your progress)
  {p} uninstall --purge      remove it and your progress too

Home screen: http://127.0.0.1:8777 · settings: ~/.whileagent/config.json · https://whileagent.app"""


def hooks(action: str, agents: list[str]):
    subprocess.call([sys.executable, str(HERE / "setup_hooks.py"), action, *agents])


COMMANDS = ("launch", "on", "off", "show", "status", "setup", "unsetup", "update", "uninstall", "install-command", "help",
            "apps", "get", "add", "remove", "dev", "check", "report")


def main(argv: list[str]) -> int:
    utf8_output()
    cmd = argv[1] if len(argv) > 1 else "help"
    if cmd.lstrip("-") in COMMANDS or cmd in ("-h",):     # whileagent --uninstall works too
        cmd = "help" if cmd == "-h" else cmd.lstrip("-")
    prog = os.environ.get("WHILEAGENT_COMMAND") or f"python3 {Path(argv[0]).name}"
    if cmd == "help":
        print(HELP.format(p=prog))
        return 0
    if cmd not in COMMANDS:
        print(f"unknown command: {cmd}\n\n" + HELP.format(p=prog), file=sys.stderr)
        return 2
    if cmd != "uninstall":
        STATE.mkdir(parents=True, exist_ok=True)
    if cmd == "launch":
        launch()
    elif cmd == "on":
        on()
    elif cmd == "off":
        off()
    elif cmd == "show":
        show()
    elif cmd == "status":
        status()
    elif cmd == "setup":
        hooks("install", argv[2:])
    elif cmd == "unsetup":
        hooks("remove", argv[2:])
    elif cmd == "update":
        return update()
    elif cmd == "uninstall":
        uninstall(purge="--purge" in argv[2:])
    elif cmd == "install-command":
        install_command()
    elif cmd == "apps":
        return apps()
    elif cmd in ("add", "dev"):
        return add_app(argv[2] if len(argv) > 2 else None, as_dev=cmd == "dev")
    elif cmd == "get":
        return get_app(argv[2] if len(argv) > 2 else None)
    elif cmd == "remove":
        return remove_app(argv[2] if len(argv) > 2 else None)
    elif cmd == "check":
        return check_app(argv[2] if len(argv) > 2 else None)
    elif cmd == "report":
        return bug_report()
    return 0


if __name__ == "__main__":
    code = main(sys.argv)
    # Agents' slash commands try python3, then python, then py -3 (Windows), each only if the previous one
    # failed: a non-zero exit here would run the command twice. Only the terminal 'whileagent' command
    # (its launcher sets WHILEAGENT_COMMAND) reports problems through its exit code.
    sys.exit(code if os.environ.get("WHILEAGENT_COMMAND") else 0)
