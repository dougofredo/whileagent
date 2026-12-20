#!/bin/sh
# WhileAgent uninstaller: removes WhileAgent from every agent and from this computer.
#
#   curl -fsSL https://raw.githubusercontent.com/dougofredo/whileagent/main/uninstall.sh | sh
#   sh uninstall.sh                   # from a clone
#   sh uninstall.sh --purge           # also delete your settings and game progress
#
# Stops the app, removes the Claude Code plugin, and takes WhileAgent's entries out of each agent's
# hooks file. A file you haven't changed since installing is put back byte for byte; a file WhileAgent
# created is deleted; your own changes are always kept. uv and Python are left alone (other tools use them).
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
HERE=""                                        # the folder this script is in, if it was run as a file
case "$(basename "$0" 2>/dev/null)" in             # (piped from curl, $0 is just "sh": then there is none)
  uninstall.sh) HERE="$(cd "$(dirname "$0")" 2>/dev/null && pwd || true)" ;;
esac
CTL=""
for d in ${HERE:+"$HERE/plugin"} "$STATE/src/plugin" "$(cat "$STATE/root" 2>/dev/null)"; do
  [ -n "$d" ] && [ -f "$d/scripts/ctl.py" ] && { CTL="$d/scripts/ctl.py"; break; }
done

if [ -z "$CTL" ]; then
  head "WhileAgent is not installed"
  CMD="$HOME/.local/bin/whileagent"
  if [ -f "$CMD" ] && grep -q "made by WhileAgent's installer" "$CMD" 2>/dev/null; then
    rm -f "$CMD"; say "removed the leftover whileagent command ($CMD)"
  fi
  if [ -d "$STATE" ] && [ -n "$PURGE" ]; then
    rm -rf "$STATE"; say "deleted $STATE (your saved settings and progress)"
  elif [ -d "$STATE" ]; then
    say "your saved settings and progress are still in $STATE; run again with --purge to delete them"
  fi
  command -v claude >/dev/null 2>&1 && claude plugin list 2>/dev/null | grep -q whileagent && say "Claude Code still lists it: claude plugin uninstall whileagent@whileagent"
  exit 0
fi

python3 "$CTL" uninstall $PURGE | sed 's/^/  /'
# Run from a downloaded copy (sh uninstall.sh): say that copy itself was not deleted.
if [ -n "$HERE" ] && [ "$CTL" = "$HERE/plugin/scripts/ctl.py" ]; then
  say "The WhileAgent folder you ran this from ($HERE) was not deleted."
fi
