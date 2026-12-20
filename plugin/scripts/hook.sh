#!/bin/sh
# Kept for hooks set up before WhileAgent moved to Python: forwards to hook.py.
exec python3 "$(dirname "$0")/hook.py" "$@"
