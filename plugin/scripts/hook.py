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

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

STATE = Path.home() / ".whileagent"
HERE = Path(__file__).resolve().parent
PORT = int(os.environ.get("WHILEAGENT_PORT") or 8777)


def reply(agent: str, event: str):
    """Cursor's prompt hook needs a "continue" answer; Antigravity expects JSON from every hook.
    Other Cursor events get {} so Windows hook runners always see a JSON object."""
    if agent == "cursor" and event == "start":
        print('{"continue": true}')
    elif agent in ("cursor", "antigravity"):
        print("{}")
    sys.stdout.flush()


def read_payload(timeout: float = 2.0) -> bytes:
    """Read the hook JSON from stdin. Some Windows hosts (Cursor) never close stdin: stop as soon as a complete
    JSON message has arrived, and in any case after `timeout`, so the hook isn't killed while waiting."""
    try:
        if sys.stdin is None or sys.stdin.isatty():
            return b""
        fd = sys.stdin.fileno()
    except Exception:
        return b""
    buf = bytearray()
    done = threading.Event()

    def reader():
        try:
            while True:
                chunk = os.read(fd, 65536)
                if not chunk:                # input closed: the normal case on macOS/Linux
                    break
                buf.extend(chunk)
                try:
                    json.loads(buf)
                    break                    # a whole message: don't wait for the input to close
                except ValueError:
                    continue                 # not complete yet
        except Exception:
            pass
        finally:
            done.set()

    threading.Thread(target=reader, daemon=True).start()
    done.wait(timeout)
    return bytes(buf)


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


def log(agent: str, event: str, note: str = ""):
    """A short local log of hook events (helps check what each agent sends)."""
    f = STATE / "hooks.log"
    with f.open("a", encoding="utf-8") as out:
        out.write(f"{time.strftime('%H:%M:%S')} {agent} {event}{'  ' + note if note else ''}\n")
    if f.stat().st_size > 40_000:            # ~500+ lines: keep the last 200
        lines = f.read_text(encoding="utf-8", errors="replace").splitlines()[-200:]
        f.write_text("\n".join(lines) + "\n", encoding="utf-8")


def session_tag(payload: bytes) -> str:
    """A short session id for the log, so several sessions (or an Antigravity swarm's subagents) can be told apart."""
    try:
        d = json.loads(payload or b"{}")
        sid = str(d.get("session_id") or d.get("conversation_id") or d.get("sessionId") or d.get("conversationId") or "")
        root = str(d.get("rootConversationId") or "")
    except (ValueError, AttributeError):
        return ""
    if root and root != sid:
        return f"{root[:8]} (sub {sid[:8]})"
    return sid[:8]


def claude_uninstalled() -> bool:
    """True when Claude Code no longer lists the plugin. Then this hook comes from a session that was
    open before `claude plugin uninstall` (it keeps the hooks it loaded until restarted), and must not
    bring WhileAgent back. `claude --plugin-dir …` (trying it without installing) isn't listed either,
    so that case is let through."""
    try:
        data = json.loads((Path.home() / ".claude" / "plugins" / "installed_plugins.json").read_text(encoding="utf-8"))
        plugins = data.get("plugins", data)
    except (OSError, ValueError, AttributeError):
        return False                         # can't tell: behave as installed
    if any(str(k).startswith("whileagent@") for k in plugins):
        return False
    return not started_with_plugin_dir()


def started_with_plugin_dir() -> bool:
    """Was this hook started (through a shell or two) by `claude --plugin-dir …`? POSIX only."""
    if os.name == "nt":
        return False
    pid = os.getppid()
    for _ in range(4):
        try:
            out = subprocess.run(["ps", "-o", "ppid=,command=", "-p", str(pid)], capture_output=True, text=True, timeout=0.5).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return False
        if not out:
            return False
        ppid, _, command = out.partition(" ")
        words = command.split()          # "claude --plugin-dir …", or "node …/claude/cli.js --plugin-dir …"
        if "--plugin-dir" in words and any("claude" in w for w in words[:3]):
            return True
        pid = int(ppid) if ppid.isdigit() else 0
        if pid <= 1:
            return False
    return False


def from_cursor(payload: bytes) -> bool:
    """Cursor also loads Claude Code plugins, so the plugin's own hooks (agent 'claude') run in Cursor too.
    Cursor's payload carries cursor_version / conversation_id; Claude Code's doesn't."""
    try:
        data = json.loads(payload or b"{}")
    except ValueError:
        data = {}
    # (Not the environment: 'claude' started in Cursor's terminal inherits Cursor's variables.)
    if not isinstance(data, dict):
        return False
    # Fields only Cursor sends. (Cursor now also sends Claude-style ones such as session_id, so those prove nothing.)
    if any(k in data for k in ("cursor_version", "conversation_id", "generation_id", "workspace_roots")):
        return True
    return "/.cursor/" in str(data.get("transcript_path") or "").replace("\\", "/")


def cursor_hooks_installed() -> bool:
    try:
        return "whileagent" in (Path.home() / ".cursor" / "hooks.json").read_text(encoding="utf-8").lower()
    except OSError:
        return False


def should_record_root() -> bool:
    """~/.whileagent/root says which WhileAgent copy other agents' hooks run. A copy set up on purpose (a git
    folder, ~/.whileagent/src from the installer) stays recorded: Claude's plugin hooks don't take it over. They
    record themselves only when nothing usable is recorded, or to move from one Claude plugin version to another."""
    try:
        cur = (STATE / "root").read_text(encoding="utf-8").strip()
    except OSError:
        return True
    if not cur or not Path(cur, "scripts", "hook.py").is_file():
        return True
    in_plugin_cache = "/plugins/cache/" in cur.replace("\\", "/")
    return in_plugin_cache and Path(cur).resolve() != HERE.parent.resolve()


def main(argv: list[str]) -> None:
    event = argv[1] if len(argv) > 1 else ""
    agent = argv[2] if len(argv) > 2 else "claude"
    payload = read_payload()
    try:
        if (STATE / "off").exists():
            return
        if agent == "claude" and from_cursor(payload):
            if cursor_hooks_installed():    # Cursor runs WhileAgent's own Cursor hooks too: count each event once
                STATE.mkdir(parents=True, exist_ok=True)
                log("claude-plugin", event, "(run by Cursor: skipped, its Cursor hooks report it)")
                return
            agent = "cursor"                 # the Claude plugin's hooks, run by Cursor: it's Cursor working
        if agent == "claude" and claude_uninstalled():
            return                           # a Claude session opened before you uninstalled: stay gone
        if not (STATE / "root").exists() and event not in ("session", "start"):
            return                           # uninstalled: a last hook from a still-open session leaves no trace
        STATE.mkdir(parents=True, exist_ok=True)
        log(agent, event, session_tag(payload))
        if event in ("session", "start"):
            # Remember where the plugin lives (other agents' hooks find it through ~/.whileagent/root),
            # and start the app in the background if it isn't running.
            if should_record_root():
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
