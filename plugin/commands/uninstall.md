---
description: Remove WhileAgent from every agent and this computer (keeps your progress unless you add --purge)
argument-hint: "[--purge]"
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" uninstall $ARGUMENTS`

Relay the lines above to the user, briefly. Do nothing else.
