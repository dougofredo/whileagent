# How apps work

Every game, learning tool and health break in WhileAgent is an **app** (also called an applet): a folder with a
`manifest.json` and a web page. This page describes how they work today. The design history and open questions are in
[STORE.md](STORE.md); the maker's guide is on the website, [Build an applet](https://whileagent.app/build-an-applet/).

## Two kinds of app

| | Built-in | Store |
|---|---|---|
| Source | `plugin/app/web/applets/<id>/` | `apps/<id>/` (this repo) |
| Listed in | `plugin/app/web/applets/index.json` | `store/catalog.json` on whileagent.app |
| On your computer | inside the program folder; updated with WhileAgent | `~/.whileagent/applets/<id>/`, after you get it |
| Needs `version` | no | yes; a higher one is offered as an update |
| Internet | not blocked (we wrote them) | blocked by the page's security policy |

Built-in today: sudoku, words, dots, chess, codequiz, flashcards, health, runner, scratchpad (Next prompt).
In the store: reversi, pixels (Pixel puzzle), codebreaker, four (Four in a row), merge.

A third case, for makers: `whileagent dev <folder>` runs an app straight from a folder you're working on. It's listed
in `~/.whileagent/dev-apps.json`, reloaded every time you open it, and shown with a "dev" mark.

## What's in an app

```
apps/four/
  manifest.json   name, icon, kind, permissions…
  index.html      the page (the "entry")
  four.js         its code; any other static files it needs
  icon.svg        optional picture icon (else the emoji is used)
```

```json
{
  "id": "four",                 // = the folder name: lowercase letters, digits, dashes
  "name": "Four in a row",
  "version": "1.0.0",           // store apps only
  "author": "WhileAgent",
  "icon": "🟡", "image": "icon.svg", "color": 225,   // emoji, optional picture, tile hue (0–360)
  "kind": "game",               // game | learn | health | tool: which tab it's in
  "description": "…",
  "entry": "index.html",
  "permissions": ["storage"]    // storage | agent-status | clipboard
}
```

Rules, checked by `whileagent check <folder>` (`userapps.check`): only static files (html, js, css, json, pictures,
sounds, fonts…), at most 300 files and 10 MB unpacked (5 MB zipped for the store), no links, no hidden files served.

## How an app runs

1. The window's shell page (`web/shell/index.html`) lists the apps: `/applets/index.json` gives built-in ids first,
   then added ones; each app's manifest gives its tile.
2. Opening an app loads its entry page in a **sandboxed iframe**. It has no origin of its own, so it can't read
   WhileAgent's pages, settings or other apps' data.
3. The page includes `/shell/sdk.js` and talks to the shell only through it (postMessage):
   - `WhileAgent.ready(fn)`: saved data has arrived; start here.
   - `WhileAgent.onPlay` / `onPause`: the shell pauses the app when the agent is done or needs you (the reason is
     given: done, input, idle, hidden, home), and resumes it.
   - `WhileAgent.store.get/set`: saved progress (permission `storage`).
   - `WhileAgent.onAgentStatus`: which agents are working, on which project (permission `agent-status`).
   - `WhileAgent.copy(text)`: the clipboard (permission `clipboard`).
   - `WhileAgent.look` / `onLook`: theme, text size, sounds; the SDK applies the light palette for the app.
   - `WhileAgent.sound(kind)`: short sounds, silent unless Game sounds is on.
   - `WhileAgent.reportProgress(unit, n)`: feeds the Today summary. Saving a `tile` value sets the line under the tile.
   - Esc is passed back so it always returns you to your work.
4. Store and dev apps are served by `send_added_app` (`whileagent.py`) with a Content-Security-Policy: scripts, styles,
   pictures and fetches only from the app's own folder and the SDK. No internet, no frames, no workers, no forms.
   Built-in apps are served as plain files.

### Where progress is saved

Values an app saves are kept by the shell as `whileagent:<id>:<key>`, in the window's storage and copied to
WhileAgent's server (`~/.whileagent/whileagent.db`). They're stored by app **id**, not in the app's folder, so
updating, removing and getting an app again keeps its progress. `whileagent uninstall` keeps it too; `--purge`
deletes it.

## The store, end to end

```
apps/<id>/ in this repo ──push──▶ GitHub main
                                     │  website build (scripts/sync-applets.mjs in whileagent-site)
                                     ▼
              whileagent.app/store/catalog.json  +  store/<id>-<version>.zip  +  a playable copy for "Try"
                                     │  Games → + Get more  (or: whileagent get <id>)
                                     ▼
                          ~/.whileagent/applets/<id>/  → tile in Games/Learn
```

**Publishing (website build).** `sync-applets.mjs` takes the app repo from `WHILEAGENT_SRC`, else `../agentsgame` next
to the site, else a download of GitHub `main` (what happens on Cloudflare). For each `apps/<id>` with a matching `id`
and a `version` it writes a zip (fixed file dates, so the same files always give the same checksum) and a catalog
entry with the manifest fields, the zip's size and its `sha256`. `public/store/` is git-ignored: it's rebuilt on every
deploy. A local site build therefore publishes your uncommitted apps; the deployed site only publishes what's pushed.

**Getting an app (`userapps.get`, route `/appstore/get`).**
1. Read the catalog (https only; kept 10 minutes, and saved in `~/.whileagent/store/` for offline use).
2. Download the zip (at most 5 MB) and check it against the catalog's `sha256`.
3. Unpack it into a temporary folder safely: no paths outside it, no links, size limits.
4. Run the same checks as `whileagent check`, and confirm the id and version match the catalog.
5. Copy it into `~/.whileagent/applets/.<id>.new`, then swap it in for any older copy.

The Store page shows each app as **Get**, **Update** (store version higher than yours), **Open**, **Remove**, or
"built in" / "dev" when that id is taken. The catalog is only fetched when you open the Store page or run
`whileagent apps`; WhileAgent never contacts the internet otherwise.

**Removing** (`whileagent remove <id>`, or Remove in the Store) deletes the installed copy; for a dev app it only
forgets the folder, never deletes it. Progress stays.

## Commands

```
whileagent apps              list your apps and the store's
whileagent get <id>          get or update an app from the store
whileagent remove <id>       remove an app (progress kept)
whileagent add <folder|zip>  install a copy of an app you have
whileagent dev <folder>      run an app from the folder you're working in
whileagent check <folder>    check an app the way the store does
```

`WHILEAGENT_STORE=<url>` points WhileAgent at another store (used by the tests).

## Adding or changing a store app

1. Make or edit `apps/<id>/`. Try it with `whileagent dev apps/<id>` (or `whileagent add` for an installed copy).
2. `whileagent check apps/<id>`. A game with logic worth testing gets a `tests/<id>_check.js` (see
   `tests/four_check.js`), run in `.github/workflows/test.yml`.
3. **Changed an existing app? Raise its `version`**, or installed copies never see the update. (The plugin version in
   `plugin/.claude-plugin/plugin.json` only changes if the plugin changed.)
4. Push, then let the website deploy. It shows up under **Games → + Get more** and on the website library with **Try**.

Outside makers do the same through a pull request; an app is read by a person before it's merged.

## Where the code is

| What | File |
|---|---|
| Checks, install, dev links, store download | `plugin/app/userapps.py` |
| Serving apps, security policy, `/appstore/*` routes | `plugin/app/whileagent.py` |
| Tiles, Store page, the app frame, saving values | `plugin/app/web/shell/index.html` |
| The SDK apps use | `plugin/app/web/shell/sdk.js` |
| Commands | `plugin/scripts/ctl.py` |
| Catalog and zips | `whileagent-site/scripts/sync-applets.mjs` |
| Tests | `tests/test_whileagent.py` (classes Apps, Store), `tests/*_check.js` |
