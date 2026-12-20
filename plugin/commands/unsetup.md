---
description: Remove WhileAgent's hooks from Cursor and/or Codex settings
argument-hint: "[cursor] [codex] [copilot] [droid] [antigravity]"
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" unsetup $ARGUMENTS`

Relay the lines above to the user, briefly. Do nothing else.
