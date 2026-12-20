#!/bin/sh
# WhileAgent uninstaller: removes WhileAgent from every agent and from this computer.
#
#   curl -fsSL https://raw.githubusercontent.com/dougofredo/whileagent/main/uninstall.sh | sh
#   sh uninstall.sh                   # from a clone
#   sh uninstall.sh --purge           # also delete your settings and game progress
#
# Stops the app, removes the Claude Code plugin, and takes WhileAgent's entries out of each agent's
# hooks file. A file you haven't changed since installing is put back byte for byte; a file WhileAgent
# created is deleted; your own changes are always kept. uv and Python are left alone.
set -e

STATE="$HOME/.whileagent"
say()  { printf '  %s\n' "$*"; }
head() { printf '\n\033[1m%s\033[0m\n' "$*"; }

PURGE=""
for a in "$@"; do
  case "$a" in
    --purge) PURGE="--purge" ;;
    -h|--help) sed -n '2,10p' "$0" 2>/dev/null | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $a (only --purge)" >&2; exit 2 ;;
  esac
done

# Find the installed copy: this clone, the one the curl installer fetched, or wherever the plugin lives.
HERE="$(cd "$(dirname "$0" 2>/dev/null)" 2>/dev/null && pwd || true)"
CTL=""
for d in "$HERE/plugin" "$STATE/src/plugin" "$(cat "$STATE/root" 2>/dev/null)"; do
  [ -n "$d" ] && [ -f "$d/scripts/ctl.py" ] && { CTL="$d/scripts/ctl.py"; break; }
done

if [ -z "$CTL" ]; then
  head "WhileAgent is not installed"
  if [ -d "$STATE" ] && [ -n "$PURGE" ]; then
    rm -rf "$STATE"; say "deleted $STATE (your saved settings and progress)"
  elif [ -d "$STATE" ]; then
    say "your saved settings and progress are still in $STATE; run again with --purge to delete them"
  fi
  command -v claude >/dev/null 2>&1 && claude plugin list 2>/dev/null | grep -q whileagent && say "Claude Code still lists it: claude plugin uninstall whileagent@whileagent"
  exit 0
fi

python3 "$CTL" uninstall $PURGE | sed 's/^/  /'
case "$CTL" in
  "$HERE"/*) say "This folder ($HERE) is your own copy and was left alone: delete it if you like." ;;
esac
