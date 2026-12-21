---
description: Show whether WhileAgent is running and its settings
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*), Bash(py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" status 2>/dev/null || python "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" status || py -3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" status`

Relay the line above to the user as-is, in one sentence. Do nothing else.
