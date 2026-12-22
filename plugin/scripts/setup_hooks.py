"""Install or remove WhileAgent hooks for agents other than Claude Code.

  python3 setup_hooks.py install cursor codex copilot droid antigravity
  python3 setup_hooks.py remove cursor codex copilot droid antigravity
  python3 setup_hooks.py status

Claude Code gets its hooks from the plugin itself. For Cursor and Codex this adds
entries to their user-level hooks files, keeping everything already there, and
saving a one-time backup (<file>.whileagent-backup). The entries call a small
launcher, ~/.whileagent/hook.py, which finds the current plugin location, so they
survive plugin updates.
"""

from __future__ import annotations

import json
import os
import tempfile
import re
import shutil
import sys
from pathlib import Path

HOME = Path.home()
STATE = HOME / ".whileagent"
LAUNCHER = STATE / "hook.py"
OLD_LAUNCHER = STATE / "hook.sh"      # the shell launcher used before; still recognised and cleaned up
MARK = ".whileagent/hook."            # how we recognise our own entries (hook.py, or the older hook.sh)
def _python() -> str:
    """How hooks start Python. Windows: the py launcher if there is one (it survives Python upgrades), else the
    Python running this script (e.g. one uv installed). macOS/Linux: python3."""
    if os.name != "nt":
        return "python3"
    if shutil.which("py"):
        return "py -3"
    return f'"{sys.executable}"'


PYTHON = _python()
ROOT = Path(__file__).resolve().parent.parent

# Each agent's hook events -> WhileAgent events.
# shape: how entries look in that file
#   cursor  {"version":1,"hooks":{ev:[{"command":...}]}}
#   claude  {"hooks":{ev:[{"matcher":..,"hooks":[{"type":"command","command":...}]}]}}  (Codex, Droid)
#   antigravity  a named block of our own, "whileagent", in ~/.gemini/config/hooks.json
#   copilot a file of our own: {"version":1,"hooks":{ev:[{"type":"command","bash":...}]}}
CURSOR = {                            # ~/.cursor/hooks.json (Cursor IDE and cursor-agent)
    "shape": "cursor",
    "file": HOME / ".cursor" / "hooks.json",
    "events": {
        "beforeSubmitPrompt": "start",
        "afterShellExecution": "working",
        "afterFileEdit": "working",
        "afterMCPExecution": "working",
        "postToolUse": "working",         # Grok Build / Cursor: every tool, not only shell, edits, MCP
        "stop": "stop",
        "sessionEnd": "end",
    },
}
CODEX = {                             # ~/.codex/hooks.json (same shape as Claude Code's)
    "shape": "claude",
    "file": Path(os.environ.get("CODEX_HOME") or HOME / ".codex") / "hooks.json",
    "events": {
        "SessionStart": "session",
        "UserPromptSubmit": "start",
        "PostToolUse": "working",
        "PermissionRequest": "input",                 # about to ask you to approve something
        "PreToolUse:request_user_input": "input",    # asks you a question (multiple choice)
        "Stop": "stop",
        "SessionEnd": "end",
    },
}
COPILOT = {                           # GitHub Copilot CLI: reads every ~/.copilot/hooks/*.json, so we own one file
    "shape": "copilot",
    "file": Path(os.environ.get("COPILOT_HOME") or HOME / ".copilot") / "hooks" / "whileagent.json",
    "events": {
        "sessionStart": "session",
        "userPromptSubmitted": "start",
        "postToolUse": "working",
        "postToolUseFailure": "working",
        "permissionRequest": "input",
        "agentStop": "stop",           # end of a turn (sessionEnd is when the CLI quits)
        "sessionEnd": "end",
    },
}
# Factory Droid: ~/.factory/hooks.json if it exists (it replaces settings.json's events), else the
# "hooks" key of ~/.factory/settings.json. Same entry shape as Claude Code.
_FACTORY = HOME / ".factory"
DROID = {
    "shape": "claude",
    "file": _FACTORY / "hooks.json" if (_FACTORY / "hooks.json").exists() else _FACTORY / "settings.json",
    "bare": (_FACTORY / "hooks.json").exists(),   # hooks.json is keyed by event directly, no "hooks" wrapper
    "events": {
        "SessionStart": "session",
        "UserPromptSubmit": "start",
        "PostToolUse": "working",
        "Notification": "input",
        "Stop": "stop",
        "SessionEnd": "end",
    },
}
# Antigravity (App, IDE and CLI share ~/.gemini/config/hooks.json). The file maps hook names to
# events; tool events take matcher groups, the others take handlers directly. There is no event for
# permission prompts; ask_question (the agent asking you something) is the closest "needs you".
ANTIGRAVITY = {
    "shape": "antigravity",
    "file": HOME / ".gemini" / "config" / "hooks.json",
    "events": {
        "SessionStart": "session",
        "PreInvocation": "start",      # before every model call: also keeps the session marked working
        "PostToolUse": "working",
        "PreToolUse:ask_question": "input",
        "Stop": "stop",
    },
}
AGENTS = {"cursor": CURSOR, "codex": CODEX, "copilot": COPILOT, "droid": DROID, "antigravity": ANTIGRAVITY}
TOOL_EVENTS = {"PostToolUse"}         # Claude-shape events that take a tool matcher

LAUNCHER_SCRIPT = '''"""WhileAgent launcher for other agents' hooks: runs the current plugin's hook.py.

Exits quietly (with the JSON some agents need) if WhileAgent is missing, so it can never break the agent.
"""
import runpy, sys
from pathlib import Path

try:
    hook = Path(Path.home().joinpath(".whileagent", "root").read_text().strip(), "scripts", "hook.py")
    if not hook.is_file():
        raise FileNotFoundError(hook)
except Exception:
    try:
        sys.stdin.read()
    except Exception:
        pass
    event, agent = (sys.argv[1:] + ["", ""])[:2]
    if agent == "cursor" and event == "start":
        print('{"continue": true}')
    elif agent in ("cursor", "antigravity"):
        print("{}")
    sys.exit(0)
sys.argv[0] = str(hook)
runpy.run_path(str(hook), run_name="__main__")
'''


def is_ours(cmd: str) -> bool:
    # Any run of / or \ counts as one separator: Windows paths, and the doubled \\ they get inside JSON text.
    return MARK in re.sub(r"[\\/]+", "/", cmd)


def timeout(event: str) -> int:
    """Seconds an agent may give the hook. 'end' is quick, and Codex caps SessionEnd hooks at 3 s (warning if more)."""
    return 3 if event == "end" else 5


def command(agent: str, event: str) -> str:
    cmd = f'{PYTHON} "{LAUNCHER}" {event} {agent}'
    # Cursor on Windows runs hooks in PowerShell; cmd /c is the form that reliably starts there.
    # Only for Cursor: other agents may use Git Bash, which would turn "/c" into a path.
    return f"cmd /c {cmd}" if os.name == "nt" and agent == "cursor" else cmd


def load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8") or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        sys.exit(f"{path} is not plain JSON (comments?); nothing was changed. Edit it by hand, or remove that agent from the list.")
    if not isinstance(data, dict):
        sys.exit(f"{path} is not a JSON object; nothing was changed.")
    return data


def backup_of(path: Path) -> Path:
    return path.with_name(path.name + ".whileagent-backup")


def dumps(data: dict, like: str = "") -> str:
    """JSON in the file's own style: same indentation, accents kept as they are."""
    indent: int | str = 2
    for line in like.splitlines()[1:]:
        body = line.lstrip(" \t")
        if body and len(body) < len(line):
            ws = line[: len(line) - len(body)]
            indent = "\t" if ws.startswith("\t") else len(ws)
            break
    return json.dumps(data, indent=indent, ensure_ascii=False) + "\n"


def atomic_write(path: Path, data: str | bytes, mode: int | None = None):
    """Replace a file in one step: write a temporary file next to it, then rename it over the old one.
    If anything goes wrong halfway, the old file is still there, whole. Also:
    - keeps the file's permissions (new files get the usual ones, or `mode`);
    - a symlink (dotfiles kept in a git repo) stays a symlink: the real file behind it is updated;
    - a file with Windows line endings (CRLF) keeps them."""
    target = path.resolve() if path.is_symlink() else path
    target.parent.mkdir(parents=True, exist_ok=True)
    raw = data.encode("utf-8") if isinstance(data, str) else data
    if isinstance(data, str) and target.exists():
        try:
            if b"\r\n" in target.read_bytes():
                raw = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        except OSError:
            pass
    if mode is None:
        if target.exists():
            mode = target.stat().st_mode & 0o7777
        else:
            umask = os.umask(0)
            os.umask(umask)
            mode = 0o666 & ~umask
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".whileagent-tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def save(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    if path.exists() and not backup_of(path).exists():
        atomic_write(backup_of(path), path.read_bytes())   # the file as it was before WhileAgent touched it
    atomic_write(path, dumps(data, old))


def tidy(data: dict, original: dict) -> dict:
    """Drop the empty containers WhileAgent added ("hooks": {}, Cursor's "version") if the file didn't have them."""
    if data.get("hooks") == {} and "hooks" not in original:
        data.pop("hooks")
    if "version" in data and "version" not in original and "hooks" not in data:
        data.pop("version")
    return data


def write_back(path: Path, data: dict) -> str:
    """Save a file after taking WhileAgent's entries out, leaving it as close to untouched as possible:
    - nothing else changed since install: put the original file back, byte for byte, and drop the backup
    - WhileAgent created the file and nothing else is in it: delete the file
    - you changed other things since: keep them, write it in its own style, and keep the backup"""
    backup = backup_of(path)
    original: dict | None = None
    if backup.exists():
        try:
            original = json.loads(backup.read_text(encoding="utf-8") or "{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            original = None
    data = tidy(data, original if isinstance(original, dict) else {})
    if isinstance(original, dict) and data == original:
        atomic_write(path, backup.read_bytes())      # the original bytes, put back in one step
        backup.unlink()
        return "restored exactly as it was before WhileAgent"
    if not backup.exists() and not data:
        path.unlink()
        return "deleted (WhileAgent had created it)"
    atomic_write(path, dumps(data, path.read_text(encoding="utf-8")))
    if backup.exists():
        return f"WhileAgent's entries removed, your other changes kept (the pre-WhileAgent copy is {backup.name}; delete it once you're happy)"
    return "WhileAgent's entries removed, everything else kept"


def strip_ours(entries: list) -> list:
    """Remove our entries from one event's list (works for both file shapes)."""
    out = []
    for e in entries:
        if not isinstance(e, dict):
            out.append(e)
            continue
        if is_ours(e.get("command", "")):                 # Cursor shape: {"command": ...}
            continue
        if "hooks" in e:                                  # Claude/Codex shape: {"hooks": [{"command": ...}]}
            inner = [h for h in e["hooks"] if not is_ours(h.get("command", ""))]
            if not inner:
                continue
            e = {**e, "hooks": inner}
        out.append(e)
    return out


def _hooks(spec: dict, data: dict) -> dict:
    return data if spec.get("bare") else data.setdefault("hooks", {})


def install(agent: str):
    spec = AGENTS[agent]
    if spec["shape"] == "copilot":                        # our own file: write it whole
        hooks = {ev: [{"type": "command", "bash": command(agent, ours), "powershell": command(agent, ours), "timeoutSec": 5}]
                 for ev, ours in spec["events"].items()}
        atomic_write(spec["file"], json.dumps({"version": 1, "hooks": hooks}, indent=2) + "\n")
        print(f"✓ {agent}: hooks written to {spec['file']} (beta)")
        return
    if spec["shape"] == "antigravity":                    # our own named block in a shared file
        data = load(spec["file"])
        block: dict = {"enabled": True}
        for key, ours in spec["events"].items():
            ev, _, matcher = key.partition(":")
            handler = {"type": "command", "command": command(agent, ours), "timeout": timeout(ours)}
            if ev in ("PreToolUse", "PostToolUse"):
                block.setdefault(ev, []).append({"matcher": matcher or "*", "hooks": [handler]})
            else:
                block.setdefault(ev, []).append(handler)
        data["whileagent"] = block
        save(spec["file"], data)
        print(f"✓ {agent}: hooks added to {spec['file']} (beta)")
        return
    data = load(spec["file"])
    if spec["shape"] == "cursor":
        data.setdefault("version", 1)
    hooks = _hooks(spec, data)
    done: set[str] = set()
    for key, ours in spec["events"].items():
        theirs, _, matcher = key.partition(":")       # "PreToolUse:request_user_input": that event, only for that tool
        entries = hooks.get(theirs, []) if theirs in done else strip_ours(hooks.get(theirs, []))
        done.add(theirs)
        if spec["shape"] == "cursor":
            entries.append({"command": command(agent, ours), "timeout": timeout(ours)})
        else:
            entry = {"hooks": [{"type": "command", "command": command(agent, ours), "timeout": timeout(ours)}]}
            if matcher:
                entry = {"matcher": matcher, **entry}
            elif agent == "droid" and theirs in TOOL_EVENTS:
                entry = {"matcher": "*", **entry}
            entries.append(entry)
        hooks[theirs] = entries
    save(spec["file"], data)
    print(f"✓ {agent}: hooks added to {spec['file']}" + (" (beta)" if agent == "droid" else ""))
    if agent == "cursor":
        print("  Restart Cursor once so it loads the hooks.")
    if agent == "codex":
        print("  Codex asks you to approve new hooks once: app: Settings > Hooks; CLI: /hooks.")


def remove(agent: str):
    spec = AGENTS[agent]
    f = spec["file"]
    if not f.exists():
        print(f"- {agent}: nothing to remove")
        return
    if spec["shape"] == "copilot":                       # a file of our own
        f.unlink()
        print(f"✓ {agent}: deleted {f}")
        return
    data = load(f)
    if not is_ours(json.dumps(data)):
        print(f"- {agent}: no WhileAgent hooks in {f}")
        return
    if spec["shape"] == "antigravity":
        data.pop("whileagent", None)
    else:
        hooks = data if spec.get("bare") else data.get("hooks", {})
        for theirs in list(hooks):
            if not isinstance(hooks[theirs], list):
                continue
            kept = strip_ours(hooks[theirs])
            if kept:
                hooks[theirs] = kept
            else:
                del hooks[theirs]
    print(f"✓ {agent}: {f}: {write_back(f, data)}")


def installed(agent: str) -> bool:
    f = AGENTS[agent]["file"]
    return f.exists() and is_ours(f.read_text())


def utf8_output() -> None:
    """Print UTF-8 (the ✓ marks) even where Windows would use an old code page: never crash on a character."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def main():
    utf8_output()
    args = sys.argv[1:]
    if not args or args[0] not in ("install", "remove", "status"):
        sys.exit(__doc__)
    action, names = args[0], [a.lower() for a in args[1:]] or list(AGENTS)
    unknown = [n for n in names if n not in AGENTS]
    if unknown:
        sys.exit(f"Unknown agent(s): {', '.join(unknown)}. Supported: {', '.join(AGENTS)} (Claude Code is set up by the plugin).")
    if action == "status":
        for n in AGENTS:
            print(f"{n}: {'hooks installed' if installed(n) else 'not set up'} ({AGENTS[n]['file']})")
        return
    if action == "install":
        STATE.mkdir(exist_ok=True)
        atomic_write(LAUNCHER, LAUNCHER_SCRIPT, mode=0o755)
        atomic_write(STATE / "root", f"{ROOT}\n")
    for n in names:
        (install if action == "install" else remove)(n)
    if action == "remove" and not any(installed(n) for n in AGENTS):
        for f in (LAUNCHER, OLD_LAUNCHER):       # nothing uses the launchers any more
            f.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
