---
description: Remove WhileAgent from every agent and this computer (keeps your progress unless you add --purge)
argument-hint: "[--purge]"
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" uninstall $ARGUMENTS 2>/dev/null || python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" uninstall $ARGUMENTS || py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" uninstall $ARGUMENTS`

Relay the lines above to the user, briefly. Do nothing else.
