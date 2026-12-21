---
description: Open the WhileAgent window now, even if Claude is idle
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" show 2>/dev/null || python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" show || py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" show`

Relay the line above to the user as-is, in one sentence. Do nothing else.
