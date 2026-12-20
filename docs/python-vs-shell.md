# Python vs shell scripts (.sh) in WhileAgent

WhileAgent's hook (`plugin/scripts/hook.py`) and control script (`plugin/scripts/ctl.py`) used to be
shell scripts (`hook.sh`, `ctl.sh`). They are now Python. This note explains why, and what changed.

## What these scripts do

- **hook.py** runs every time a coding agent does something (prompt sent, tool used, finished...).
  It tells the WhileAgent app what happened and starts the app if it isn't running.
- **ctl.py** is behind `/whileagent:on`, `off`, `show`, `status`, `setup` and `unsetup`.

## The differences

### 1. Where they run

- **Shell (.sh)** needs a Unix shell (`/bin/sh`) and Unix tools: `curl`, `mkdir`, `tail`, `wc`, `nohup`.
  Those exist on macOS and Linux, not on a normal Windows PC.
- **Python** runs the same file on macOS, Linux and Windows. Our scripts use only Python's
  standard library, so there is nothing extra to install.

This was the main reason for the switch: Windows support later needs one code path, not two.

### 2. How they start a background program

- **Shell:** `nohup uv run whileagent &` keeps the app running after the hook exits. This idea
  doesn't exist on Windows.
- **Python:** `subprocess.Popen(...)` with `start_new_session=True` on Mac/Linux, and
  "detached process, no console window" flags on Windows. One function handles both.

### 3. Talking to the app

- **Shell:** calls `curl` (a separate program) for every request.
- **Python:** uses its built-in HTTP client, so no extra program. It also gets real error handling:
  if the app isn't running, the hook knows straight away and moves on.

### 4. Safety: never breaking the agent

Hooks run inside the agent's own loop, so a crash or a stray line of output can disturb it.

- **Shell:** errors are easy to miss (a failed command just continues), and any accidental
  output goes to the agent.
- **Python:** the whole hook sits in one `try / finally`. Whatever goes wrong, it prints only the
  reply the agent expects (Cursor: `{"continue": true}`, Antigravity: `{}`, others: nothing) and exits 0.

### 5. Speed

Hooks fire on every tool call, so speed matters.

Measured on a Mac, 20 runs each:
- **Shell + curl:** about 18 ms per event.
- **Python:** about 35 ms per event (it avoids slow imports).

Agents don't notice either: a single tool call takes far longer.

### 6. Finding `uv`

Apps like Cursor can start hooks with a very short `PATH`, so `uv` may not be found.

- **Shell:** only looked on the `PATH`.
- **Python:** also checks where uv's installers put it (`~/.local/bin`, `~/.cargo/bin`,
  Homebrew, and `%LOCALAPPDATA%` on Windows).

### 7. Readability and testing

- **Shell:** short, but quoting, JSON and error cases get tricky quickly.
- **Python:** a bit longer, but clearer, and it can be imported and tested like the rest of the app
  (the app itself, `whileagent.py`, was already Python).

## What stayed the same

- Same events, same replies to each agent, same log (`~/.whileagent/hooks.log`), same off switch
  (`~/.whileagent/off`).
- `hook.sh` and `ctl.sh` still exist as one-line forwarders to the Python versions. Hooks set up
  before the switch (for example Cursor or Antigravity) keep working without being re-installed.
  Running `/whileagent:setup <agent>` again moves an agent onto the Python launcher directly.

## The one requirement

Hooks call `python3` (Mac/Linux) or `py -3` (Windows).
- On a Mac, `python3` comes with Apple's Command Line Tools, which `git` also needs, so nearly
  every developer already has it.
- The future `brew install --cask` app will carry its own Python, so this requirement goes away.

## Still to do for Windows

The scripts are ready. What remains is inside the app and needs a Windows machine to test:
- idle detection
- clipboard
- not stealing focus
- a tray icon instead of the menu-bar icon
- a PowerShell installer next to `install.sh`
