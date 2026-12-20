---
description: Turn WhileAgent on: a game/flashcards popup while Claude works
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py":*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ctl.py" on`

Relay the line above to the user as-is, in one sentence. Do nothing else.
