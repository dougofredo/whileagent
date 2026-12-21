# To do

## Bugs

### ~~Cursor on Windows: the popup doesn't always appear~~ (fixed 2026-12-21, commit 6a65766)
Closing the window set "dismissed" until every agent sent `stop`. When Cursor's `stop` didn't come (for
example a sleep running in the background), the popup stayed away for good. Now each new prompt clears the
dismissal, and closing the window with its ✕ counts as dismissing it.

If it happens again: `%USERPROFILE%\.whileagent\hooks.log` right after the prompt shows which events arrived.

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
- [ ] Tray icon (the Windows counterpart of the macOS menu-bar kite): status, Pause, Show, Quit.
- [ ] Confirm the window lands bottom-right at 125 % / 150 % display scaling.

## Release
- [x] Tests on macOS, Linux, Windows (`.github/workflows/test.yml`); installers follow releases.
- [ ] GitHub Release v0.2.0 (notes: `docs/release-notes/v0.2.0.md`).
- [ ] Homebrew tap (`dougofredo/tap`), see `docs/homebrew.md`.
- [ ] Demo GIF for the README and the website.
