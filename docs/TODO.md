# To do

## Bugs

### ~~Cursor on Windows: the popup doesn't always appear~~ (fixed 2026-12-21, commit 6a65766)
Closing the window set "dismissed" until every agent sent `stop`. When Cursor's `stop` didn't come (for
example a sleep running in the background), the popup stayed away for good. Now each new prompt clears the
dismissal, and closing the window with its ✕ counts as dismissing it.

If it happens again: `%USERPROFILE%\.whileagent\hooks.log` right after the prompt shows which events arrived.

## Windows
- [ ] Test Antigravity on Windows (`ctl.py setup antigravity`).
- [ ] PowerShell installer: `irm https://whileagent.app/install.ps1 | iex` (uv, the app, a `whileagent`
      command on PATH), so Cursor-only users never need Claude.
- [ ] Tray icon (the Windows counterpart of the macOS menu-bar kite): status, Pause, Show, Quit.
- [ ] Confirm the window lands bottom-right at 125 % / 150 % display scaling.

## Release
- [ ] GitHub Release v0.2.0 ("now on Windows").
- [ ] Homebrew tap (`dougofredo/tap`), see `docs/homebrew.md`.
- [ ] Demo GIF for the README and the website.
