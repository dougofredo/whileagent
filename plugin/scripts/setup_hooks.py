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
import shutil
import sys
from pathlib import Path

HOME = Path.home()
STATE = HOME / ".whileagent"
LAUNCHER = STATE / "hook.py"
OLD_LAUNCHER = STATE / "hook.sh"      # the shell launcher used before; still recognised and cleaned up
MARK = ".whileagent/hook."            # how we recognise our own entries (hook.py, or the older hook.sh)
PYTHON = "py -3" if os.name == "nt" else "python3"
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
        "stop": "stop",
    },
}
CODEX = {                             # ~/.codex/hooks.json (same shape as Claude Code's)
    "shape": "claude",
    "file": Path(os.environ.get("CODEX_HOME") or HOME / ".codex") / "hooks.json",
    "events": {
        "SessionStart": "session",
        "UserPromptSubmit": "start",
        "PostToolUse": "working",
        "PermissionRequest": "input",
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
    elif agent == "antigravity":
        print("{}")
    sys.exit(0)
sys.argv[0] = str(hook)
runpy.run_path(str(hook), run_name="__main__")
'''


def is_ours(cmd: str) -> bool:
    return MARK in cmd.replace("\\", "/")


def command(agent: str, event: str) -> str:
    return f'{PYTHON} "{LAUNCHER}" {event} {agent}'


def load(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text() or "{}")
    except json.JSONDecodeError:
        sys.exit(f"{path} is not valid JSON; fix it first, nothing was changed.")


def save(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = path.with_name(path.name + ".whileagent-backup")
    if path.exists() and not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(json.dumps(data, indent=2) + "\n")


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
        spec["file"].parent.mkdir(parents=True, exist_ok=True)
        spec["file"].write_text(json.dumps({"version": 1, "hooks": hooks}, indent=2) + "\n")
        print(f"✓ {agent}: hooks written to {spec['file']} (beta)")
        return
    if spec["shape"] == "antigravity":                    # our own named block in a shared file
        data = load(spec["file"])
        block: dict = {"enabled": True}
        for key, ours in spec["events"].items():
            ev, _, matcher = key.partition(":")
            handler = {"type": "command", "command": command(agent, ours), "timeout": 5}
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
    for theirs, ours in spec["events"].items():
        entries = strip_ours(hooks.get(theirs, []))
        if spec["shape"] == "cursor":
            entries.append({"command": command(agent, ours), "timeout": 5})
        else:
            entry = {"hooks": [{"type": "command", "command": command(agent, ours), "timeout": 5}]}
            if agent == "droid" and theirs in TOOL_EVENTS:
                entry = {"matcher": "*", **entry}
            entries.append(entry)
        hooks[theirs] = entries
    save(spec["file"], data)
    print(f"✓ {agent}: hooks added to {spec['file']}" + (" (beta)" if agent == "droid" else ""))
    if agent == "codex":
        print("  Codex asks you to review new hooks once: run /hooks in Codex and trust them.")


def remove(agent: str):
    spec = AGENTS[agent]
    if not spec["file"].exists():
        print(f"- {agent}: no hooks file, nothing to remove")
        return
    if spec["shape"] == "antigravity":
        data = load(spec["file"])
        data.pop("whileagent", None)
        save(spec["file"], data)
        print(f"✓ {agent}: WhileAgent hooks removed from {spec['file']}")
        return
    if spec["shape"] == "copilot":
        spec["file"].unlink()
        print(f"✓ {agent}: removed {spec['file']}")
        return
    data = load(spec["file"])
    hooks = data if spec.get("bare") else data.get("hooks", {})
    for theirs in list(hooks):
        if not isinstance(hooks[theirs], list):
            continue
        hooks[theirs] = strip_ours(hooks[theirs])
        if not hooks[theirs]:
            del hooks[theirs]
    save(spec["file"], data)
    print(f"✓ {agent}: WhileAgent hooks removed from {spec['file']}")


def installed(agent: str) -> bool:
    f = AGENTS[agent]["file"]
    return f.exists() and is_ours(f.read_text())


def main():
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
        LAUNCHER.write_text(LAUNCHER_SCRIPT)
        LAUNCHER.chmod(0o755)
        (STATE / "root").write_text(f"{ROOT}\n")
    for n in names:
        (install if action == "install" else remove)(n)
    if action == "remove" and not any(installed(n) for n in AGENTS):
        for f in (LAUNCHER, OLD_LAUNCHER):       # nothing uses the launchers any more
            f.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
