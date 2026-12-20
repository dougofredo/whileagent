#!/bin/sh
# Kept for old instructions: forwards to ctl.py.
exec python3 "$(dirname "$0")/ctl.py" "$@"
