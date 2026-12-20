# Homebrew: how WhileAgent could get there

*Notes from 20 December 2026.*

Today WhileAgent installs with `curl -fsSL https://whileagent.app/install.sh | sh`.
The installer doesn't put an app in Applications. It installs:

| What | Where |
|---|---|
| WhileAgent's files (a download of the GitHub repo) | `~/.whileagent/src` |
| A private Python environment with its one dependency (pywebview, which draws the window) | inside that folder, made by `uv` |
| `uv`, if missing | `~/.local/bin` |
| The Claude Code plugin, and the other agents' hooks | Claude Code's plugin list, and each agent's hooks file |
| The `whileagent` command | `~/.local/bin/whileagent` |

The "app" is a Python program that the agent's hook starts in the background. It opens a native Mac window and the
menu-bar kite. It isn't a `.app` bundle, so it doesn't appear in Applications, Launchpad or Spotlight, and it has no
Dock icon (on purpose, so it never steals focus).

The friendlier goal is `brew install whileagent` / `brew uninstall whileagent`. There are two ways to get there.

## 1. The official catalogue: `brew install --cask whileagent`

This is the version with no prefix. It has two hurdles.

**Popularity, not reviews.** Homebrew measures this on GitHub:

- Submitted by the project's own author: about **225 stars, 90 forks or 90 watchers**.
- Submitted by someone else: 75 stars, 30 forks or 30 watchers.
- The repo must also be at least **30 days old**.
- These are guidelines: meeting them doesn't guarantee acceptance.

**Signing.** Homebrew 5.0 deprecated unsigned casks and announced that casks failing Apple's Gatekeeper check would be
disabled from **September 2026**. Homebrew 6.0 (June 2026) kept that plan; we couldn't confirm the outcome. In practice
this means a signed and notarized `WhileAgent.app`, which needs an **Apple Developer account ($99 a year)**.
The `--no-quarantine` workaround is being deprecated too.

## 2. Our own tap: available right away

A tap is a GitHub repo named `dougofredo/homebrew-tap`. There's no popularity requirement:

```sh
brew install dougofredo/tap/whileagent
```

Many projects use their own tap while they grow. There are two ways to ship WhileAgent through it.

### As a formula (command-line package)

- No `.app`, so no signing needed.
- It installs WhileAgent's files and the `whileagent` command, and `brew upgrade` works.
- **Catch 1:** Homebrew packages shouldn't edit files in your home folder while installing, so users run one more
  command to connect their agents: `whileagent setup`.
- **Catch 2:** a formula can't run cleanup when it's removed, so users run `whileagent uninstall` before
  `brew uninstall whileagent` (to take the hooks out of each agent's files).

### As a cask (a real `WhileAgent.app`)

- The nicest experience: an app with the kite icon, and the cask can run cleanup on uninstall
  (and delete user data with `brew uninstall --zap`).
- Still needs signing and notarization; otherwise macOS refuses to open the downloaded app.

## An in-between option, before any of this

The installer could create a small `WhileAgent.app` in `~/Applications` with the kite icon, which simply starts the same
program. It would appear in Spotlight and Launchpad. Because it's created on the user's Mac rather than downloaded,
macOS doesn't show the "unidentified developer" warning. The uninstaller would remove it. About an hour of work.

## Plan

1. **Now:** make the tap with a **formula**: `brew install dougofredo/tap/whileagent`, then `whileagent setup`.
   Free, no signing, works today.
2. **Once paying for signing:** add a signed **WhileAgent.app cask** to the same tap.
3. **At around 225 stars:** submit to the official catalogue (homebrew-cask), so the `dougofredo/tap/` prefix goes away.

## Sources

- [Homebrew Documentation: Package Acceptance Policy](https://docs.brew.sh/Package-Acceptance-Policy)
- [Homebrew Documentation: Acceptable Casks](https://docs.brew.sh/Acceptable-Casks)
- [Homebrew 5.0.0 release notes](https://brew.sh/2025/11/12/homebrew-5.0.0)
- [Homebrew 6.0.0 release notes](https://brew.sh/2026/06/11/homebrew-6.0.0/)
- [Homebrew: Deprecating, Disabling and Removing](https://docs.brew.sh/Deprecating-Disabling-and-Removing)
- [Example: a project using its own tap because homebrew/cask needs 225 stars](https://github.com/daqifi/daqifi-app/issues/482)
