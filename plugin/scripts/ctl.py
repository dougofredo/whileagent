"""WhileAgent control. Works the same on macOS, Linux and Windows.

    python3 ctl.py on | off | show | status | launch
    python3 ctl.py setup   [cursor] [codex] [copilot] [droid] [antigravity]
    python3 ctl.py unsetup [cursor] [codex] [copilot] [droid] [antigravity]
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent / "app"
STATE = Path.home() / ".whileagent"
PORT = int(os.environ.get("WHILEAGENT_PORT") or 8777)
BASE = f"http://127.0.0.1:{PORT}"
WINDOWS = os.name == "nt"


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
    opts: dict = {}
    if WINDOWS:
        opts["creationflags"] = 0x00000008 | 0x00000200 | 0x08000000   # detached, own group, no console window
    else:
        opts["start_new_session"] = True
    with open(STATE / "app.log", "ab") as logf:
        subprocess.Popen([uv, "run", "--quiet", "whileagent"], cwd=APP, stdin=subprocess.DEVNULL,
                         stdout=logf, stderr=subprocess.STDOUT, close_fds=True, **opts)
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


def hooks(action: str, agents: list[str]):
    subprocess.call([sys.executable, str(HERE / "setup_hooks.py"), action, *agents])


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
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
    else:
        print("usage: ctl.py on|off|show|status|launch|setup [agents…]|unsetup [agents…]")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
