---
description: Make WhileAgent also pop up for Cursor and/or Codex (adds hooks to their settings)
argument-hint: "[cursor] [codex] [copilot] [droid] [antigravity]"
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" setup $ARGUMENTS 2>/dev/null || python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" setup $ARGUMENTS || py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" setup $ARGUMENTS`

Relay the lines above to the user, briefly. Do nothing else.
