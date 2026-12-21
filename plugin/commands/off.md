---
description: Turn WhileAgent off and close its window
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" off 2>/dev/null || python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" off || py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" off`

Relay the line above to the user as-is, in one sentence. Do nothing else.
