# To do

## Bugs

### ~~Cursor on Windows: the popup doesn't always appear~~ (fixed 2026-12-21, commit 6a65766)
Closing the window set "dismissed" until every agent sent `stop`. When Cursor's `stop` didn't come (for
example a sleep running in the background), the popup stayed away for good. Now each new prompt clears the
dismissal, and closing the window with its ✕ counts as dismissing it.

If it happens again: `%USERPROFILE%\.whileagent\hooks.log` right after the prompt shows which events arrived.

### "Needs you" for Cursor and Antigravity (to improve)
WhileAgent knows when **Claude Code** needs you (permission prompts, its question tool `AskUserQuestion`, plan approval
`ExitPlanMode`) and when **Codex** does (`PermissionRequest`, its question tool `request_user_input`). It does **not**
know for:
- **Cursor:** its hooks have no event for "waiting for your approval"; WhileAgent keeps showing *working*.
- **Antigravity:** only when it asks in words (`ask_question`), not for approvals ("run this command?", "accept these
  edits?"). Its hooks have only six events, none for permission prompts (feature request:
  https://github.com/google-antigravity/antigravity-cli/issues/2464). Seen 2026-12-22: a start, then 1:40 of silence
  while it waited for an approval, then the next event.

Idea: guess from timing. Both send an event before a command or edit (Cursor: `beforeShellExecution`,
`beforeMCPExecution`; Antigravity: `PreToolUse`). If the matching "after" event hasn't come ~15 s later, show
**may need you** (not "needs you": a long build looks the same). Switch to real events if Cursor or Antigravity add them.

### Antigravity: `stop` in the middle of a task?
On Windows the log showed `start, stop, working, start, stop` within 18 s for one task. If Antigravity sends
`Stop` between steps, WhileAgent hides the window and only shows it again after the delay. Check whether the
popup stays up for a long task; if not, wait a few seconds after an Antigravity `stop` before hiding.

### Codex on Windows (ChatGPT app): no hook events
Hooks set up (`ctl.py setup codex`) and approved in Settings → Hooks (6 hooks), but no `codex` lines in
hooks.log. Codex uses PowerShell (not WSL). Asking it to run a command failed with "Fatal error. Your Windows
doesn't fully support CET. Please install all available Windows updates." This is Codex's own command runner,
so its hooks probably can't start either. Next: Windows Update, or a Codex sandbox setting that avoids it,
then retest. Confirmed 2026-12-21: the hook works by hand (`codex start` logged), and Codex fails on
*any* command (`Get-Date`, same CET error). Not a WhileAgent bug: retest after Windows Update.
Works on macOS with the ChatGPT app (tested 2026-12-21), so the hooks themselves are fine.

## Windows
- [x] Antigravity on Windows: hooks fire (tested 2026-12-21).
- [x] PowerShell installer: `install.ps1` works on the PC (2026-12-21).
- [x] `whileagent update`, `whileagent uninstall` and reinstall: full round trip works on the PC (2026-12-21).
- [ ] Tray icon: written 2026-12-24 (`plugin/app/traywin.py`, Windows Forms through pythonnet). Test on the PC:
      icon appears, hover shows the status, left-click opens the window, right-click menu works, Quit removes the icon.
- [ ] Confirm the window lands bottom-right at 125 % / 150 % display scaling.

## Soft launch (prepared 2026-12-27)
- [x] MIT licence, issue forms (bug, idea), `whileagent report`, "report a problem" in Settings
- [x] Download counter on whileagent.app (worker/index.js in the site; `npm run downloads` reads it)
- [x] Windows labelled beta; release notes v0.5.0; README refreshed
- [ ] Fresh install test (macOS) and PC tray test
- [ ] Publish GitHub release v0.5.0; demo GIF in the README
- [ ] Posts: drafts in ~/Documents/code/whileagent-launch/posts.md

## Release
- [x] Installers and `whileagent update` follow GitHub releases.
- [ ] GitHub Release v0.2.0 (notes: `docs/release-notes/v0.2.0.md`).
- [ ] Homebrew tap (`dougofredo/tap`), see `docs/homebrew.md`.
- [ ] Demo GIF for the README and the website.

## Roadmap (agreed 2026-12-22)

Direction: **for anyone waiting on AI**, not only developers (general games and learning first); **everything stays
local**: no accounts, leaderboards or servers.

1. [x] Store step 2: catalog on whileagent.app + "+ Get more" Store page in the window (docs/STORE.md)
2. [x] Store step 3: Pixel puzzle moved to the store (2026-12-22; no automatic reinstall: decided not needed)
3. [ ] New games, as store apps (`apps/`):
   - [x] Codebreaker: guess the hidden colour code from clues
   - [x] Merge: slide tiles to combine numbers
   - [x] Four in a row against the computer
   - [ ] Daily puzzle: one a day, same for everyone (from the date, no server), with a streak
4. [ ] Later: website Store section, Homebrew install, demo GIF

## Ideas: enhancements and features (listed 2026-12-23)
⭐ = favourites. Everything stays local.

**The wait itself**
- [ ] ⭐ "Done" sound or system notification when an agent finishes or needs you while you're in another app
- [ ] ⭐ Estimated wait ("this agent usually takes ~2 min on this project", from your own history), and suggest a
      game that fits the time (quick puzzle for 30 s, Sudoku for 5 min)
- [ ] Focus mode: a daily games limit, or "no popups during these hours"
- [ ] Global hotkey to open or close the window (e.g. ⌥Space)

**Learning**
- [ ] ⭐ Make a deck from a topic ("Spanish food words", "Docker basics"): your own agent writes it
- [ ] Streaks and a weekly summary (cards, games, breaks, agent time)
- [ ] Language packs in the store (French, German, Japanese basics): decks as store apps

**Store and apps**
- [ ] ⭐ A curated "Featured" row (ratings would need a server: no)
- [ ] Update badge on "+ Get more" when a store app has a newer version
- [ ] App settings in one place: apps declare options (sound, difficulty) shown in Settings
- [ ] Templates for makers: `whileagent new my-game --template puzzle`

**Window and comfort** (2026-12-24)
- [x] Themes: Dark / Light / System, and Large text (Settings → Look and sound)
- [x] Window remembers the size you give it; Settings → Reset size
- [ ] Compact "mini mode" (status + a one-line game): needs a design first
- [x] Game sounds, off by default (`WhileAgent.sound(kind)` in the SDK; all built-in games and store apps use it)
- [x] Windows tray icon (`traywin.py`), **not yet tested on the PC**: see Windows above

**Agents**
- [ ] More agents: Windsurf, Cline, OpenCode, Copilot in VS Code
- [ ] "What changed" card when an agent finishes: files touched, lines added (from git)
- [ ] Pause games when you go back to the agent's window, not only when it needs you

**Cost of a task** (scoped 2026-12-25)
Show tokens and "≈ $ at API prices" per task and per day (Today), with a Settings switch to hide it. Local only.
- [ ] Claude Code: add up `message.usage` (input, cache written, cache read, output) and `message.model` in the
      transcript (`transcript_path`, given to every hook) from the prompt to `Stop`
- [ ] Codex: `token_count` events in `~/.codex/sessions/…/*.jsonl` (`total_token_usage`: input, cached, output, reasoning)
- [ ] Price table per model (per million tokens: input, cache write, cache read, output), from the official pricing
      pages; served from whileagent.app next to the store catalog so it updates without a release, with a built-in copy
- [ ] Label it "at API prices": on a subscription (Claude Pro/Max, ChatGPT) the task costs nothing extra
- [ ] Cursor, Antigravity, Copilot, Droid: no token data on the computer → leave blank (revisit if they add it)

**Sharing and growth**
- [ ] Share a result as an image/text, Wordle-style ("Daily puzzle #12: solved in 3 tries")
- [x] Demo mode on the website (2026-12-25): "Try it" on the home page, `src/components/AgentDemo.astro` in whileagent-site

## Code tidy-up: split pages into HTML, CSS and JavaScript (later)
GitHub shows the repo as ~37% HTML because JavaScript and CSS written inside `.html` files count as HTML.
`plugin/app/web/shell/index.html` (69 KB) is 64% JavaScript and 23% CSS; each applet is one `.html` file too.
- [ ] Shell: `shell/index.html` (structure only) + `shell/shell.css` + `shell/shell.js`
- [ ] Each applet (`plugin/app/web/applets/*`) and store app (`apps/*`): `index.html` + `style.css` + `app.js`
- [ ] Check every page in a browser afterwards, store apps too (they load under a stricter security policy)
- [ ] Bump the plugin version
Expected after: roughly JavaScript ~50%, Python ~33%, CSS ~10%, HTML ~5%. Not a `.gitattributes` trick: actually split.

## Automated tests (paused 2026-12-22, revisit later)
`.github/workflows/test.yml` runs only when started by hand (Actions tab → test → Run workflow); it no longer runs
on every push. What it does when it runs:
- unit tests (`tests/test_whileagent.py`), including a real start of the app with Windows' old encoding;
- the Dots and Boxes, Reversi and Four in a row rules and computer players, and the Merge and Codebreaker rules
  (`tests/dots_check.js`, `reversi_check.js`, `four_check.js`, `merge_check.js`, `codebreaker_check.js`, Linux);
- a real install → status → uninstall round trip on macOS, Linux and Windows (PowerShell 5.1);
- on release tags, a check that the tag matches `plugin/.claude-plugin/plugin.json`.

Last runs: Windows and Linux passed; macOS was cancelled twice because GitHub never assigned a Mac (queue), not a test failure.

To turn it back on:
- [ ] restore the `push` / `pull_request` triggers at the top of `test.yml` (they're in a comment there);
- [ ] put the badge back under the README title:
      `[![test](https://github.com/dougofredo/whileagent/actions/workflows/test.yml/badge.svg)](https://github.com/dougofredo/whileagent/actions/workflows/test.yml)`;
- [ ] if macOS keeps getting cancelled, pin `macos-latest` to a specific version (e.g. `macos-15`);
- [ ] optional: `permissions: contents: read` and cancelling outdated runs (`concurrency`).

The tests still run locally: `python3 -m unittest discover -s tests -v`, and `node tests/<name>_check.js` for each
of the games above.
