---
description: Remove WhileAgent's hooks from other agents (Cursor, Codex, Copilot, Droid, Antigravity)
argument-hint: "[cursor] [codex] [copilot] [droid] [antigravity]"
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" unsetup $ARGUMENTS 2>/dev/null || python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" unsetup $ARGUMENTS || py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" unsetup $ARGUMENTS`

Relay the lines above to the user, briefly. Do nothing else.
