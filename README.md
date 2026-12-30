<p align="center"><img src="assets/brand/icon-animated.svg" width="112" alt="WhileAgent kite logo"></p>

# WhileAgent

A small popup with a quick game, a coding quiz or flashcards while your coding agent works: Claude Code,
Cursor, Codex, Copilot CLI, Factory Droid or Antigravity. It appears after 5 seconds of work (quick answers
never pop up), stays on top without stealing your typing, and hides when the agent is done or needs you.

**Try it in your browser (a pretend agent and the real games), plus docs: [whileagent.app](https://whileagent.app)**

## Install

One line. It finds Claude Code, Cursor, Codex, Copilot CLI, Factory Droid and Antigravity on your machine and connects each one:

macOS and Linux:
```
curl -fsSL https://whileagent.app/install.sh | sh
```
Windows (PowerShell), **beta**:
```
irm https://whileagent.app/install.ps1 | iex
```

- **Claude Code**: installed as a plugin.
- **Cursor, Codex, Copilot CLI, Droid, Antigravity**: WhileAgent's entries are added to each one's hooks file
  (see [Other agents](#other-agents)). Your own hooks are kept and a backup is saved.
- Installs [uv](https://docs.astral.sh/uv/) if you don't have it. Needs `python3` (built into macOS; on Windows the
  installer uses your Python, or installs one through uv).
- Run it again, or `whileagent update`, to get the latest **release** (set `WHILEAGENT_CHANNEL=main` to follow
  the latest commit instead; a development clone always just does `git pull`).

Options: `sh install.sh cursor` (only some agents; Windows:
`& ([scriptblock]::Create((irm https://whileagent.app/install.ps1))) cursor`). To remove it, see [Uninstall](#uninstall).
Claude-only alternative: `claude plugin marketplace add dougofredo/whileagent` then `claude plugin install whileagent@whileagent`.

Needs macOS, or Windows 10/11 (beta), for the popup window (the page at http://127.0.0.1:8777 works anywhere). The app starts by itself with your next session;
the first start installs its one dependency (pywebview).

It also adds a **`whileagent` command** for your terminal:

```
whileagent status          whileagent show           whileagent on / off
whileagent setup cursor    whileagent uninstall      whileagent help
whileagent apps            whileagent add <folder|zip>  whileagent dev <folder>
whileagent report          (details to paste into a bug report)
```

More apps: **Games → + Get more** in the window (or `whileagent get reversi`). Make your own app: a folder with a
`manifest.json` and a web page. `whileagent dev ./my-game` runs it straight from
the folder; see [Build an applet](https://whileagent.app/build-an-applet/).

Inside Claude Code the same things are `/whileagent:status`, `/whileagent:show`, `/whileagent:on`, `/whileagent:off`.

### Other agents

```
/whileagent:setup cursor codex copilot droid antigravity      # or: python3 plugin/scripts/ctl.py setup …
```

This adds WhileAgent entries to `~/.cursor/hooks.json`, `~/.codex/hooks.json` and `~/.factory/` (Droid),
and writes its own `~/.copilot/hooks/whileagent.json` for Copilot CLI (existing hooks are kept, a backup is saved, `/whileagent:unsetup` removes them).
Codex asks you to approve new hooks once (ChatGPT app: Settings → Hooks; CLI: `/hooks`).

| Agent  | Start              | Still working                           | Needs you           | Done   | Status |
|--------|--------------------|-----------------------------------------|---------------------|--------|--------|
| Claude | UserPromptSubmit   | PostToolUse                             | Notification (permission prompts), PreToolUse (AskUserQuestion, ExitPlanMode) | Stop   | tested (macOS, Windows) |
| Cursor | beforeSubmitPrompt | afterShellExecution, afterFileEdit, afterMCPExecution, postToolUse | (none)  | stop, sessionEnd | tested (Cursor IDE: macOS, Windows) |
| Codex  | UserPromptSubmit   | PostToolUse                             | PermissionRequest, PreToolUse (request_user_input) | Stop   | tested (macOS, ChatGPT app) |
| Copilot CLI | userPromptSubmitted | postToolUse, postToolUseFailure    | permissionRequest   | agentStop | beta: simulated (from docs) |
| Droid  | UserPromptSubmit   | PostToolUse                             | Notification        | Stop   | beta: simulated (from docs) |
| Antigravity | PreInvocation | PostToolUse                         | PreToolUse(ask_question) | Stop (main conversation) | tested (Windows) |

**Menu-bar icon (macOS):** the kite, idle · kite `0:42` while an agent works, its eyes blinking (`2 · 0:42` with
several agents) · kite `🔔` needs you · kite `✓` just finished. Its menu lists each session and has Open WhileAgent, Next prompt…, Open in browser,
Don't pop up for 1 hour, Settings… and Quit. On Windows (beta) the same kite sits in the tray next to the clock.

Cursor and Antigravity don't tell hooks when they wait for your approval, so WhileAgent keeps showing "working" then.

**Time reclaimed:** the home screen and the menu show today's total, e.g. *⏱ today: 17 min of agent time →
12 cards · 2 puzzles · 3 runs*. The Today tab also lists how long each agent worked on each project today
(live for turns still running; time spent waiting on your approval doesn't count). Kept locally in `~/.whileagent/whileagent.db`.

**Settings:** the Settings page (or Settings… in the menu) edits `~/.whileagent/config.json`:
`{"delay": 5, "idle": 3, "focus": false, "menubar": true, "hidden": [], "pick": "last", "labels": false, "theme": "dark", "text": "normal", "sounds": false}`.
`theme`: `"dark"`, `"light"` or `"system"`; `text`: `"large"` draws everything 15% bigger; `sounds`: short game sounds. `hidden`: applets you switched off.
`labels`: names under the sidebar icons (off by default; hover an icon for its name).
`pick`: what opens while you wait: `"last"` (your last game) or `"smart"` (a Health break if one is due, else Flashcards
if you haven't done 10 cards today, else your last game). `delay`: seconds of agent work before it appears;
`idle`: it waits until you have stopped typing this long (0 = off); `focus`: take the keyboard when appearing.
Changes apply immediately (the menu-bar toggle after a restart). **Esc** hides the window and returns you to
the app you were in.

Try it without installing: `claude --plugin-dir ./plugin`.

## Uninstall

```
whileagent uninstall
```

That removes WhileAgent from every agent and from this computer. Other ways to do the same:
`/whileagent:uninstall` inside Claude Code, `sh uninstall.sh` from a clone, or (if the `whileagent` command is gone)
`curl -fsSL https://whileagent.app/uninstall.sh | sh` (Windows: `irm https://whileagent.app/uninstall.ps1 | iex`).

It stops the app, removes the Claude Code plugin and the `whileagent` command, and takes WhileAgent's entries out of each agent's hooks file
without touching anything else:

- If you haven't changed the file since installing, it is put back **byte for byte** as it was (the backup is then deleted).
- If WhileAgent created the file, the file is deleted.
- If you changed other things since, those are kept, the file keeps its own indentation and characters,
  and the pre-WhileAgent copy (`<file>.whileagent-backup`) is left next to it for you to delete.

Your settings and game progress (`~/.whileagent/config.json` and `whileagent.db`) are kept in case you
come back. Add `--purge` to delete them too: `whileagent uninstall --purge` (or `/whileagent:uninstall --purge`, `sh uninstall.sh --purge`, `| sh -s -- --purge`).
uv and Python are left alone. Restart any open Claude Code session afterwards.

To disconnect just one agent and keep the rest: `/whileagent:unsetup cursor` (or codex, copilot, droid, antigravity).

## Privacy

Everything runs on your machine. The hooks send the agents' hook data (session id, folder) only to `127.0.0.1`.
The app goes online only when you open the store (to fetch the list of apps, and an app you get); nothing about you is
sent. The website counts installer downloads: a number per day, no IP addresses or cookies.
[More on whileagent.app](https://whileagent.app/privacy/).

## Problems and ideas

Run `whileagent report` and paste its output into a [bug report](https://github.com/dougofredo/whileagent/issues/new?template=bug.yml)
(it leaves out project names). Ideas and app requests: [open an idea](https://github.com/dougofredo/whileagent/issues/new?template=idea.yml).

## How it works

`plugin/hooks/hooks.json` calls `plugin/scripts/hook.py` on SessionStart, UserPromptSubmit,
PostToolUse, Notification, Stop and SessionEnd. The script starts the app if needed and
POSTs the event to it (port 8777). The app is `plugin/app/whileagent.py` (pywebview window + local server).
Several sessions at once (projects, Claude/Cursor/Codex) are fine: it plays while any of them works.
The home screen lists each session (working / needs you / done); while you play, a banner tells you when
another session finishes or needs you. A session with no hook activity for 30 minutes is treated as gone.

## Applets

An applet is a folder in `plugin/app/web/applets/<id>/` with:

- `manifest.json`: `{ "name", "icon", "kind": "game" | "learn", "description", "entry": "index.html", "permissions": ["storage", "agent-status", "clipboard"] }`
  (`kind: "tool"` applets stay open when your agent finishes, until you leave them; the automatic slide never opens a tool)
- the entry page, which includes `<script src="/shell/sdk.js"></script>`

Applets run in a **sandboxed frame**: they can't read other applets' data, WhileAgent's page, or its controls.
Everything goes through the SDK (v2), and only what the manifest's `permissions` allow:

| SDK | |
|---|---|
| `WhileAgent.ready(fn)` | saved data has arrived: start here |
| `onPlay(fn(ctx))` / `onWake` | time to play; `ctx = { elapsedSec, agent, project, sessions }` (agent fields need `agent-status`) |
| `onPause(fn(reason))` / `onSleep` | stop now: `done`, `input`, `idle`, `hidden`, `home` |
| `onAgentStatus(fn(s))` | live `{ state: working/input/done/idle, … }` (needs `agent-status`) |
| `store.get(key, fallback)` / `store.set(key, value)` | saved per applet (needs `storage`); kept in `~/.whileagent/whileagent.db` (SQLite), so it survives restarts |
| `copy(text)` → `Promise<bool>` | put text on the clipboard (needs `clipboard`) |
| `reportProgress(unit, count)` | e.g. `("cards", 1)`; feeds the daily "time reclaimed" summary |
| `sound(kind)` | `tap`, `move`, `good`, `bad`, `win`, `lose`; silent unless Game sounds is on |
| `look` / `onLook(fn)` | `{ theme, text, sounds }`; the light theme swaps the colour variables (`--bg`, `--panel`, `--text`…) |

Esc inside an applet hands control back to WhileAgent. Opened on its own, an applet just plays.
List the folder id in `web/applets/index.json`.

**Health** (its own tab): one-click breaks that fit a 20–45 s wait, each with a quiet cooldown, with a dot on the tab
only when one is due: rest your eyes (20-20-20, a chime tells you when to look back; every 20 min), breathing
(physiological sigh or box breathing; 30 min), one stretch at a time (40 min), water (45 min), stand up (60 min).
Switch each on or off and change how often with ⚙; *Later* asks again in 15 minutes.

Included: **Code quiz** (spot the bug, predict the output, pick the fix: JavaScript, Python, Git & shell, regex
and SQL in Beginner, Intermediate and Advanced, plus tiny courses such as "Git under the hood"; XP and ranks from Intern to
Principal; missed questions come back for review; every answer is verified by running the code, see `tools/README.md`),
**Dots and Boxes** (draw lines, close boxes, play again; against the computer on 3×3 to 5×5, Easy or Hard;
mouse or arrows + Enter), **Sudoku** (4×4 and 6×6 for short waits, 9×9 easy/medium/hard; every puzzle has exactly one solution
and is solvable by logic alone, and medium and hard really need the harder techniques; notes, undo, hints, a clock that
stops when you're not playing), **Word ladder** (change one letter at a time to turn one word into another, 3 to 5
letters; any real word counts as a step, puzzles and hints use only everyday words, beat the par), **Checkmate quiz** (find the mating move: 47 mate-in-1 and 29
mate-in-2 puzzles, starting with classic patterns like back-rank, smothered and Anastasia's mate. Every puzzle is
checked by the built-in chess engine, any mating move is accepted, and in mate-in-2 the computer plays the most
stubborn reply; hints, streaks, resumes mid-puzzle), **Next prompt** (a scratchpad for what to ask next: drafts save as you type, one draft per project when several agents run, ⌘↵ saves to a list
tagged with the project, one-click copy, and a copy card on the home screen when your agent is done),
**Runner** (endless runner) and **Flashcards** (spaced repetition; built-in decks: Spanish, Git, Git rescue, Claude Code, Codex CLI, Cursor and
Antigravity CLIs; add a deck as
`web/applets/flashcards/decks/<id>.json` and list it in `decks/index.json`).

In the store (**Games → + Get more**, or `whileagent get <app>`): **Reversi** (trap the computer's discs to turn them
yours; Easy or Hard), **Four in a row** (line up four discs before the computer does; Easy or Hard), **Merge** (slide
equal numbers together to reach 128 on a quick 3×3 board or 2048 on 4×4, with undo), **Codebreaker** (find the hidden
row of colours in ten tries; Easy or Hard) and **Pixel puzzle** (fill squares from number clues to reveal a pixel
picture; 16 original pictures, then endless random puzzles, each proven to have one answer you can reach by logic alone).

**Anki decks:** Learn → *Find decks on AnkiWeb* to download any shared deck (`.apkg`), then *Import deck…*: it
appears in Flashcards' deck menu. Old and new Anki formats work, including cloze cards, pictures and sounds
(a ▶ button, or S; sounds never play by themselves). Cards are shown as plain text plus their pictures, never the
deck's own HTML. Imported decks are kept in `whileagent.db`, their pictures and sounds in `~/.whileagent/media/`;
remove a deck from the same page.

## Licence

MIT, see [LICENSE](LICENSE).
