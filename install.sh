#!/bin/sh
# WhileAgent installer: finds your coding agents and connects each one.
#
#   curl -fsSL https://whileagent.app/install.sh | sh
#   sh install.sh                     # from a clone
#   sh install.sh cursor codex        # only these agents (claude cursor codex copilot droid antigravity)
#
# To remove it: uninstall.sh (same place), e.g.
#   curl -fsSL https://whileagent.app/uninstall.sh | sh
#
# Claude Code  -> installed as a Claude Code plugin (claude plugin install)
# Cursor       -> entries added to ~/.cursor/hooks.json (yours are kept, backup saved)
# Codex        -> entries added to ~/.codex/hooks.json  (yours are kept, backup saved)
# Copilot CLI  -> its own file, ~/.copilot/hooks/whileagent.json              (beta)
# Factory Droid-> entries added to ~/.factory/hooks.json or settings.json      (beta)
# Antigravity  -> a "whileagent" block in ~/.gemini/config/hooks.json           (beta)
set -e

REPO="${WHILEAGENT_REPO:-https://github.com/dougofredo/whileagent}"
CHANNEL="${WHILEAGENT_CHANNEL:-release}"         # release: the newest GitHub release; main: the latest commit
STATE="$HOME/.whileagent"
say()  { printf '  %s\n' "$*"; }
head() { printf '\n\033[1m%s\033[0m\n' "$*"; }

# ---------------------------------------------------------------- where the code is
HERE=""                                        # the folder this script is in, if it was run as a file
case "$(basename "$0" 2>/dev/null)" in             # (piped from curl, $0 is just "sh": then there is none)
  install.sh) HERE="$(cd "$(dirname "$0")" 2>/dev/null && pwd || true)" ;;
esac
if [ -n "$HERE" ] && [ -f "$HERE/plugin/.claude-plugin/plugin.json" ]; then
  SRC="$HERE"                                  # running from a clone
else
  SRC="$STATE/src"                             # piped from curl: fetch a copy
fi

# ---------------------------------------------------------------- which agents
has_claude() { command -v claude >/dev/null 2>&1; }
has_cursor() { [ -d "$HOME/.cursor" ] || [ -d "/Applications/Cursor.app" ] || command -v cursor-agent >/dev/null 2>&1; }
has_codex()  { [ -d "${CODEX_HOME:-$HOME/.codex}" ] || command -v codex >/dev/null 2>&1; }
has_copilot(){ [ -d "${COPILOT_HOME:-$HOME/.copilot}" ] || command -v copilot >/dev/null 2>&1; }
has_droid()  { [ -d "$HOME/.factory" ] || command -v droid >/dev/null 2>&1; }
has_antigravity() { [ -d "/Applications/Antigravity.app" ] || [ -d "$HOME/.gemini/config" ] || command -v agy >/dev/null 2>&1; }

UNINSTALL=0; PURGE=""; WANT=""
for a in "$@"; do
  case "$a" in
    --uninstall|uninstall) UNINSTALL=1 ;;
    --purge) PURGE="--purge" ;;
    claude|cursor|codex|copilot|droid|antigravity) WANT="$WANT $a" ;;
    -h|--help) sed -n '2,14p' "$0" 2>/dev/null | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $a" >&2; exit 2 ;;
  esac
done
if [ -z "$WANT" ]; then
  has_claude && WANT="$WANT claude"
  has_cursor && WANT="$WANT cursor"
  has_codex  && WANT="$WANT codex"
  has_copilot && WANT="$WANT copilot"
  has_droid  && WANT="$WANT droid"
  has_antigravity && WANT="$WANT antigravity"
fi
wants() { case " $WANT " in *" $1 "*) return 0 ;; esac; return 1; }

# ---------------------------------------------------------------- uninstall
# Kept for anyone used to "install.sh --uninstall": hands over to uninstall.sh.
if [ "$UNINSTALL" = 1 ]; then
  if [ -n "$HERE" ] && [ -f "$HERE/uninstall.sh" ]; then
    exec sh "$HERE/uninstall.sh" $PURGE
  fi
  curl -fsSL "$(printf '%s' "$REPO" | sed 's|https://github.com/|https://raw.githubusercontent.com/|')/main/uninstall.sh" | sh -s -- $PURGE
  exit 0
fi

head "Installing WhileAgent"
[ -n "$WANT" ] || { say "No supported agent found (Claude Code, Cursor, Codex, Copilot CLI, Droid, Antigravity). Install one, or name it: sh install.sh cursor"; exit 1; }
say "agents:$WANT"

# ---------------------------------------------------------------- requirements
command -v python3 >/dev/null 2>&1 || { say "python3 is required (macOS: xcode-select --install)"; exit 1; }
if ! command -v uv >/dev/null 2>&1; then
  say "installing uv (the Python runner WhileAgent uses, from astral.sh)…"
  curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null
  PATH="$HOME/.local/bin:$PATH"; export PATH
  command -v uv >/dev/null 2>&1 || { say "uv install failed: see https://docs.astral.sh/uv/"; exit 1; }
fi

# ---------------------------------------------------------------- get the code
latest_tag() {                                   # newest release tag, or nothing
  curl -fsSL "https://api.github.com/repos/${REPO#https://github.com/}/releases/latest" 2>/dev/null \
    | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -n 1
}
if [ "$SRC" = "$STATE/src" ]; then
  mkdir -p "$STATE"
  if [ -f "$SRC/plugin/scripts/ctl.py" ]; then
    say "updating $SRC"
    WHILEAGENT_COMMAND=whileagent python3 "$SRC/plugin/scripts/ctl.py" update \
      || git -C "$SRC" pull --quiet --ff-only       # (a copy from before 'update' existed)
  else
    rm -rf "$SRC"                                  # a leftover without WhileAgent in it
    TAG=""; [ "$CHANNEL" = "release" ] && TAG="$(latest_tag)"
    if [ -n "$TAG" ]; then
      say "downloading WhileAgent $TAG to $SRC"; git clone --quiet --depth 1 --branch "$TAG" "$REPO" "$SRC"
    else
      say "downloading to $SRC"; git clone --quiet --depth 1 "$REPO" "$SRC"
    fi
  fi
fi

say "preparing the app (first time takes a few seconds)…"
uv sync --quiet --project "$SRC/plugin/app"

# ---------------------------------------------------------------- connect agents
if wants claude; then
  if has_claude; then
    claude plugin marketplace add "$SRC" >/dev/null 2>&1 || claude plugin marketplace update whileagent >/dev/null 2>&1 || true
    if claude plugin install whileagent@whileagent >/dev/null 2>&1; then
      say "Claude Code: plugin installed (new sessions pick it up)"
    else
      say "Claude Code: could not install automatically. In Claude run: /plugin install whileagent@whileagent"
    fi
  else
    say "Claude Code: 'claude' command not found, skipped"
  fi
fi
OTHERS=""
for a in cursor codex copilot droid antigravity; do wants "$a" && OTHERS="$OTHERS $a"; done
if [ -n "$OTHERS" ]; then
  # shellcheck disable=SC2086
  python3 "$SRC/plugin/scripts/setup_hooks.py" install $OTHERS | sed 's/^/  /'
fi

python3 "$SRC/plugin/scripts/ctl.py" install-command | sed 's/^/  /'

head "Done"
wants cursor && say "Cursor: restart Cursor once so it loads the hooks."
wants codex  && say "Codex: approve the WhileAgent hooks once (app: Settings > Hooks; CLI: /hooks)."
wants copilot && say "Copilot CLI: restart it once so it loads the hooks."
wants droid  && say "Droid: picks up the hooks by itself (check with /hooks)."
wants antigravity && say "Antigravity: start a new conversation (CLI: check with /hooks; IDE: … > Customizations > Hooks)."
say "WhileAgent opens by itself when an agent works for more than 5 seconds."
say "Home screen any time: http://127.0.0.1:8777  ·  settings: $STATE/config.json"
say "Manage it with the whileagent command: whileagent help · whileagent update · whileagent uninstall"
