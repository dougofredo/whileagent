# App store: scope (draft, 2026-12-22)

Goal: apps can be added to WhileAgent from a catalog on whileagent.app instead of all shipping in the package.
First step: take **Pixel puzzle** out of the package and make it the first app you download. Keep in mind that
later, anyone should be able to make an app with a short description, an icon and the code.

Nothing here is built yet. Decisions still open are marked **(?)**.

**Decided (2026-12-22):**
- Apps are got **inside the app** (a Store page); the website shows them and explains how. One click from the
  website can come later.
- Publishing is **curated**: makers send a pull request, we review it.
- People who played Pixel puzzle get it **reinstalled automatically**.
- Store apps are **offline only** (no internet); a `network` permission may come later.

## What an app is (almost unchanged)

An app is already a folder: `manifest.json` + web files. It runs in a sandboxed frame and talks to WhileAgent only
through `/shell/sdk.js`, so a downloaded app is no more trusted than a built-in one. The store only adds a few
manifest fields:

```json
{
  "id": "pixels",                       // new: the folder name, lowercase, unique in the store
  "name": "Pixel puzzle",
  "version": "1.0.0",                   // new: an update is offered when the store has a higher one
  "author": "WhileAgent",               // new
  "icon": "🧩", "image": "icon.svg", "color": 275,
  "kind": "game",
  "description": "…",
  "entry": "index.html",
  "permissions": ["storage"],
  "min_app": "0.3.0"                    // new, optional: the oldest WhileAgent it works with
}
```

Rules for store apps: only static files (html, js, css, json, svg, png, webp, mp3/ogg, fonts), at most ~2 MB
zipped, no executables, the app works offline.

## Where store apps live

- **Source:** an `apps/` folder in this repo (`apps/pixels/…`), next to `plugin/`. Built-in apps stay in
  `plugin/app/web/applets/`. **(?)** Alternatively a separate repo `whileagent-apps`; a folder is simpler for now,
  and moving it later is easy.
- **Published:** when the website builds, `scripts/sync-applets.mjs` also reads `apps/` and writes:
  - `whileagent.app/store/catalog.json`: one entry per app (manifest fields + size + `sha256` of its zip);
  - `whileagent.app/store/<id>-<version>.zip`: the app itself;
  - a playable copy, as today, so you can try any app in the browser before getting it.
- **Installed on a computer:** `~/.whileagent/applets/<id>/`. That's outside the program folder, so `whileagent update`
  and reinstalls never touch installed apps, and `uninstall` keeps them like progress (`--purge` removes them).

## Getting an app

1. **In the app (main path).** The Games and Learn tabs end with a **"+ Get more"** tile that opens a Store page in the
   window: the catalog's apps as tiles (the same tiles), each with **Get**, or **Open** / **Update** / **Remove**
   if installed. Get asks WhileAgent's own server to download the zip, check its `sha256` against the catalog, check
   its contents (rules above), and unpack it into `~/.whileagent/applets/`. The tile appears straight away.
2. **From the terminal:** `whileagent apps` (list), `whileagent get pixels`, `whileagent remove pixels`.
3. **On the website:** the library page gets two sections, *Included* and *Store*. Each store app has **Try** (play
   in the browser, as today) and **Get**, which shows how: "Open WhileAgent → Games → + Get more", or the
   `whileagent get pixels` line to copy.
   - Why not one click on the website straight into the app? That needs the website to reach WhileAgent on your
     computer. Browsers increasingly block websites from reaching local programs, and allowing it would mean any
     website could try. A link that opens the app (`whileagent://get/pixels`) is possible later but needs an
     installed URL handler on each OS. **(?)** Worth it later?

The server changes are small: serve `/applets/<id>/…` from the built-in folder first, else from
`~/.whileagent/applets/`; the shell's app list = built-in list + installed folders; new routes `/store/get`,
`/store/remove` (with the same `X-WhileAgent` header protection as the other actions).

## Updates

The Store page (and `whileagent apps`) compares installed versions with the catalog and shows **Update**. Check the
catalog at most once a day, only when the Store page is opened. **(?)** Install updates automatically instead?
Progress is kept across updates and removal: it's stored by app id, not in the app folder.

## First store app: Reversi (2026-12-22)

`apps/reversi/` is the first app made to be downloaded rather than built in. Until the store exists it's added with
`whileagent add ~/.whileagent/src/apps/reversi` (installed copies) or `whileagent add apps/reversi` from a clone.
Named Reversi, never "Othello" (a trademark); own colours and art. Rules and computer player checked by
`tests/reversi_check.js`; `tests/test_whileagent.py` checks every app in `apps/` is valid.

Any app can set the short line under its tile by saving a `tile` value (`WhileAgent.store.set('tile', '3 won of 5')`);
built-in apps keep their own lines in the shell's `statFor`.

## Moving Pixel puzzle out of the package (✅ done 2026-12-22)

Done: `apps/pixels`, version 1.0.0, out of `applets/index.json`; it saves its own `tile` line. **Decided: no
automatic reinstall** for people who played it; their progress is kept and comes back when they get it again.
People whose last game was Pixel puzzle open the first game instead. Original plan:

- Move `plugin/app/web/applets/pixels` to `apps/pixels`, give it `"version": "1.0.0"`, remove it from
  `applets/index.json`.
- People who already played it shouldn't lose it: on first start after the update, if there's saved Pixel puzzle
  progress (`whileagent:pixels:*` in the store), install it from the store in the background (offline: it's
  installed the next time the Store page can reach whileagent.app). **(?)**
- Settings' "hide apps" list and Smart mode already skip ids that aren't there; check that again.
- Docs: README, website home and library, release notes.

## Making an app (later, but designed for now)

What a maker provides: a name, a one-line description, an icon (emoji, or a square svg/png), and the code. Planned path:

1. `whileagent new my-game`: makes a starter folder (manifest + `index.html` already using the SDK).
2. **Settings → Developer → Load a folder**: runs an app from any folder on your computer, reloaded on each open,
   no store needed. (Same code path as installed apps: a folder WhileAgent serves.)
3. `whileagent check ./my-game`: the same checks the store runs (manifest fields, size, allowed files).
4. **Publish:** a pull request adding `apps/my-game/` to this repo. A GitHub check runs `whileagent check`; we review
   and merge; the next website build puts it in the catalog. Curated, so a store app has been read by a person.
   **(?)** Open publishing later (a web form, accounts) is a much bigger project: payments, moderation, abuse.

The "Build an applet" page on the website already documents the manifest and the SDK; it grows a "Publish" section.

## Safety

- Apps already run in a sandboxed frame with no access to the computer, other apps' data, or WhileAgent's settings;
  each permission (`storage`, `agent-status`, `clipboard`) is shown before Get.
- New for downloaded apps: a Content-Security-Policy on their pages that blocks contacting the internet
  (`connect-src 'none'`, pictures/scripts only from their own folder). Stops an app from sending out what it can
  see (its own data, agent and project names if it has `agent-status`). **(?)** A `network` permission later for
  apps that need it.
- Downloads: https only, checked against the catalog's `sha256`, unpacked with path checks (no `../`, no links), size limits.

## Phases

1. **Installed apps work** (no store yet). ✅ Done 2026-12-22: `~/.whileagent/applets/`, `whileagent add | dev |
   remove | apps | check` (`plugin/app/userapps.py`), apps listed and served with a policy that keeps them offline
   (checked in a browser: internet, other apps' files and WhileAgent's data are blocked), tiles refresh when you open
   Games/Learn, uninstall keeps added apps. Loading a folder is the `whileagent dev` command rather than a Settings button
   (a web page can't pick a folder path). Tests in `tests/test_whileagent.py` (class Apps).
2. **Catalog + Get:** `apps/` folder, website builds the catalog and zips, Store page in the app, `whileagent get`.
   ✅ Done 2026-12-22: the site's `scripts/sync-applets.mjs` zips each `apps/<id>` (fixed dates, same files = same
   sha256) into `store/<id>-<version>.zip` + `store/catalog.json`; `userapps.catalog/get/image` (https only, sha256
   checked, catalog saved for offline, 10 min freshness, `WHILEAGENT_STORE` for a test store); server `/appstore/*`;
   "+ Get more" tile → Store page (Get / Update / Open / Remove); `whileagent get`, `whileagent apps` lists the store.
   Tests: class Store in `tests/test_whileagent.py`.
3. **Pixel puzzle moves** to the store, with the background reinstall; release notes.
4. **Website store section** (Included / Store, Try and Get).
5. **Makers:** `whileagent new`, publish guide, GitHub check for pull requests.

Phases 1–3 make one release (v0.3.0); 4 and 5 can follow.
