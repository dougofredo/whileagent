"""WhileAgent hook: tells the local WhileAgent app what a coding agent is doing.

    python3 hook.py <event> [agent]
    event: session | start | working | input | stop | end
    agent: claude (default) | cursor | codex | copilot | droid | antigravity

Runs on every agent event, so it must be quick and must never block or break the agent:
standard library only, short timeouts, every error swallowed, always exit 0. It prints nothing,
except the JSON some agents require (Claude/Codex would add any output to the model's context).
Works the same on macOS, Linux and Windows.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

STATE = Path.home() / ".whileagent"
HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("WHILEAGENT_PORT") or 8777)


def reply(agent: str, event: str):
    """Cursor's prompt hook needs a "continue" answer; Antigravity expects JSON from every hook."""
    if agent == "cursor" and event == "start":
        print('{"continue": true}')
    elif agent == "antigravity":
        print("{}")
    sys.stdout.flush()


def request(method: str, path: str, body: bytes = b"", timeout: float = 1.0) -> int:
    """One HTTP call to the app; returns the status, or 0 if it isn't there."""
    import http.client                       # lighter to import than urllib
    try:
        conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=timeout)
        conn.request(method, path, body=body or None, headers={"X-WhileAgent": "1"} if method == "POST" else {})
        status = conn.getresponse().status
        conn.close()
        return status
    except OSError:
        return 0


def log(agent: str, event: str):
    """A short local log of hook events (helps check what each agent sends)."""
    f = STATE / "hooks.log"
    with f.open("a", encoding="utf-8") as out:
        out.write(f"{time.strftime('%H:%M:%S')} {agent} {event}\n")
    if f.stat().st_size > 40_000:            # ~500+ lines: keep the last 200
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines()[-200:]
        f.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str]) -> None:
    event = argv[1] if len(argv) > 1 else ""
    agent = argv[2] if len(argv) > 2 else "claude"
    try:
        payload = sys.stdin.buffer.read() if not sys.stdin.isatty() else b""
    except (OSError, ValueError):
        payload = b""
    try:
        if (STATE / "off").exists():
            return
        if not (STATE / "root").exists() and event not in ("session", "start"):
            return                           # uninstalled: a last hook from a still-open session leaves no trace
        STATE.mkdir(parents=True, exist_ok=True)
        log(agent, event)
        if event in ("session", "start"):
            # Remember where the plugin lives (other agents' hooks find it through ~/.whileagent/root),
            # and start the app in the background if it isn't running.
            (STATE / "root").write_text(str(HERE.parent) + "\n", encoding="utf-8")
            if request("GET", "/health", timeout=0.3) != 200:
                sys.path.insert(0, str(HERE))
                import ctl
                if ctl.launch(quiet=True):
                    # Give the app a moment so this first event isn't lost (only when we just started it).
                    end = time.time() + 2
                    while time.time() < end and request("GET", "/health", timeout=0.2) != 200:
                        time.sleep(0.1)
        if event and event != "session":
            request("POST", f"/hook/{event}?agent={agent}", payload)
    except Exception:                        # never let WhileAgent break the agent
        pass
    finally:
        reply(agent, event)


if __name__ == "__main__":
    main(sys.argv)
    sys.exit(0)
