"""Apps you add to WhileAgent, beside the built-in ones (web/applets/).

  ~/.whileagent/applets/<id>/     apps you installed (a copy: `whileagent add`, later the store)
  ~/.whileagent/dev-apps.json     folders you're making an app in, served straight from where they are
                                  (`whileagent dev <folder>`), so a change shows on the next open

Every app is checked before it's added (`check`): a manifest WhileAgent understands, and only the files a
web page needs. Apps run in the same sandboxed frame as built-in ones; the server also blocks them from
reaching anything but their own files (see whileagent.py, APP_CSP).

The store: whileagent.app/store/catalog.json lists the apps you can get (built by the website from this repo's
apps/ folder); `get` downloads one, checks it against the catalog's sha256, then installs it like `add`.

Standard library only: the `whileagent` command (scripts/ctl.py) imports this with the system Python.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
import shutil
import tempfile
import zipfile
from pathlib import Path

HOME = Path.home() / ".whileagent"
STORE = os.environ.get("WHILEAGENT_STORE") or "https://whileagent.app/store/"     # a test store can be set here
STORE = STORE if STORE.endswith("/") else STORE + "/"
CACHE = HOME / "store"            # the last catalog and the store's icons, for when you're offline
APPS = HOME / "applets"
DEV = HOME / "dev-apps.json"
BUILTIN = Path(__file__).resolve().parent / "web" / "applets"

ID = re.compile(r"^[a-z][a-z0-9-]{1,31}$")
KINDS = ("game", "learn", "health", "tool")
PERMISSIONS = ("storage", "agent-status", "clipboard")
FILE_TYPES = {".html", ".js", ".mjs", ".css", ".json", ".txt", ".md", ".svg", ".png", ".jpg", ".jpeg", ".gif",
              ".webp", ".mp3", ".ogg", ".wav", ".m4a", ".woff", ".woff2", ".ttf", ".otf"}
IMAGE_TYPES = (".svg", ".png", ".webp")
MAX_FILES = 300
MAX_BYTES = 10 * 1024 * 1024      # unpacked
SKIP = {".DS_Store", "Thumbs.db", ".git", "node_modules", "__MACOSX"}   # ignored, never copied


class AppError(Exception):
    pass


def builtin_ids() -> list[str]:
    try:
        return [i for i in json.loads((BUILTIN / "index.json").read_text(encoding="utf-8")) if isinstance(i, str)]
    except (OSError, ValueError):
        return []


def _files(folder: Path):
    """The app's files (relative paths), skipping editor/OS clutter."""
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder)
        if any(part in SKIP or part.startswith(".") for part in rel.parts):
            continue
        yield p, rel


def check(folder: Path, want_id: str | None = None) -> tuple[dict | None, list[str], list[str]]:
    """Is this folder an app WhileAgent can run? Returns (manifest with "id" filled in, errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    folder = Path(folder)
    if not folder.is_dir():
        return None, [f"{folder} is not a folder"], []
    try:
        m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        assert isinstance(m, dict)
    except FileNotFoundError:
        return None, ["no manifest.json in the folder"], []
    except (ValueError, AssertionError, UnicodeDecodeError) as e:
        return None, [f"manifest.json is not valid JSON ({e})"], []

    app_id = m.get("id") or want_id or folder.resolve().name.lower()
    if not isinstance(app_id, str) or not ID.match(app_id):
        errors.append(f'id "{app_id}": use 2-32 lowercase letters, digits or -, starting with a letter '
                      '(set "id" in manifest.json)')
    elif app_id in builtin_ids():
        errors.append(f'id "{app_id}" is a built-in app; pick another')
    if want_id and m.get("id") and m["id"] != want_id:
        errors.append(f'manifest id "{m["id"]}" does not match "{want_id}"')

    def text(key: str, most: int, required: bool = True):
        v = m.get(key)
        if v is None:
            if required:
                errors.append(f'"{key}" is missing')
        elif not isinstance(v, str) or not v.strip():
            errors.append(f'"{key}" must be some text')
        elif len(v) > most:
            errors.append(f'"{key}" is too long ({len(v)} characters, at most {most})')

    text("name", 40)
    text("icon", 16)
    text("description", 300)
    text("author", 60, required=False)
    if m.get("kind", "game") not in KINDS:
        errors.append(f'"kind" must be one of {", ".join(KINDS)}')
    perms = m.get("permissions", [])
    if not isinstance(perms, list) or any(p not in PERMISSIONS for p in perms):
        errors.append(f'"permissions" may only list {", ".join(PERMISSIONS)}')
    v = m.get("version")
    if v is None:
        warnings.append('no "version" (e.g. "1.0.0"): the store needs one to offer updates')
    elif not (isinstance(v, str) and re.fullmatch(r"\d+(\.\d+){0,2}", v)):
        errors.append('"version" must look like 1.0.0')
    c = m.get("color")
    if c is not None and not ((isinstance(c, (int, float)) and not isinstance(c, bool) and 0 <= c <= 360)
                              or (isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c))):
        errors.append('"color" must be a hue from 0 to 360, or a colour like "#ff8800"')

    entry = m.get("entry", "index.html")
    if not (isinstance(entry, str) and re.fullmatch(r"[\w./-]+\.html", entry) and ".." not in entry
            and (folder / entry).is_file()):
        errors.append(f'"entry": {entry!r} is not an .html file in the folder')
    elif "/shell/sdk.js" not in (folder / entry).read_text(encoding="utf-8", errors="replace"):
        warnings.append(f'{entry} does not load /shell/sdk.js: it can\'t save progress or pause with WhileAgent')
    img = m.get("image")
    if img is not None and not (isinstance(img, str) and re.fullmatch(r"[\w-]+\.(svg|png|webp)", img)
                                and (folder / img).is_file()):
        errors.append(f'"image": {img!r} must be an .svg, .png or .webp file next to manifest.json')

    count = size = 0
    for p, rel in _files(folder):
        if p.is_symlink():
            errors.append(f"{rel}: links are not allowed")
        elif p.is_file():
            count += 1
            size += p.stat().st_size
            if p.suffix.lower() not in FILE_TYPES:
                errors.append(f"{rel}: {p.suffix or 'files without an extension'} not allowed "
                              "(only web files: html, js, css, json, pictures, sounds, fonts)")
    if count > MAX_FILES:
        errors.append(f"{count} files (at most {MAX_FILES})")
    if size > MAX_BYTES:
        errors.append(f"{size / 1e6:.1f} MB (at most {MAX_BYTES // (1024 * 1024)} MB)")

    m = {**m, "id": app_id}
    return (None if errors else m), errors, warnings


# ---------------------------------------------------------------- what's added

def _dev_links() -> dict[str, str]:
    try:
        d = json.loads(DEV.read_text(encoding="utf-8"))
        return {k: v for k, v in d.items() if isinstance(k, str) and isinstance(v, str) and ID.match(k)}
    except (OSError, ValueError, AttributeError):
        return {}


def _save_dev(links: dict[str, str]) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    if links:
        DEV.write_text(json.dumps(links, indent=2) + "\n", encoding="utf-8")
    else:
        DEV.unlink(missing_ok=True)


def added() -> dict[str, dict]:
    """Apps added by you: id -> {"root": folder, "dev": bool}. Dev folders win over installed copies of the same id."""
    out: dict[str, dict] = {}
    builtin = set(builtin_ids())
    if APPS.is_dir():
        for d in sorted(APPS.iterdir()):
            if d.is_dir() and not d.is_symlink() and ID.match(d.name) and d.name not in builtin and (d / "manifest.json").is_file():
                out[d.name] = {"root": d.resolve(), "dev": False}
    for app_id, path in _dev_links().items():
        p = Path(path)
        if app_id not in builtin and (p / "manifest.json").is_file():
            out[app_id] = {"root": p.resolve(), "dev": True}
    return out


def root_of(app_id: str) -> Path | None:
    a = added().get(app_id)
    return a["root"] if a else None


def _unzip(zpath: Path, dest: Path) -> Path:
    """Unpack a zip safely (no paths outside dest, no links, size limits); returns the folder with manifest.json."""
    try:
        z = zipfile.ZipFile(zpath)
    except (OSError, zipfile.BadZipFile) as e:
        raise AppError(f"not a zip file ({e})")
    with z:
        infos = z.infolist()
        if len(infos) > MAX_FILES * 2 or sum(i.file_size for i in infos) > MAX_BYTES:
            raise AppError("the zip is too big")
        for i in infos:
            name = i.filename.replace("\\", "/")
            if name.startswith("/") or ".." in name.split("/") or ":" in name:
                raise AppError(f"unsafe path in the zip: {i.filename}")
            if (i.external_attr >> 16) & 0o170000 == 0o120000:
                raise AppError(f"links are not allowed: {i.filename}")
        z.extractall(dest)
    manifests = [p for p in dest.rglob("manifest.json") if not any(s in SKIP for s in p.relative_to(dest).parts)]
    manifests.sort(key=lambda p: len(p.parts))
    if not manifests:
        raise AppError("no manifest.json in the zip")
    return manifests[0].parent


def add(src: Path) -> tuple[dict, list[str]]:
    """Install a copy of an app (a folder or a .zip) into ~/.whileagent/applets/<id>. Replaces an older copy.
    Returns (manifest, warnings); raises AppError with the reasons if it isn't a valid app."""
    src = Path(src).expanduser()
    with tempfile.TemporaryDirectory() as tmp:
        folder = _unzip(src, Path(tmp) / "zip") if src.is_file() else src
        m, errors, warnings = check(folder)
        if errors:
            raise AppError("\n".join(errors))
        APPS.mkdir(parents=True, exist_ok=True)
        dest, staging = APPS / m["id"], APPS / f".{m['id']}.new"
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir()
        for p, rel in _files(folder):
            if p.is_file():
                (staging / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, staging / rel)
        if not (staging / "manifest.json").exists() or json.loads((staging / "manifest.json").read_text(encoding="utf-8")).get("id") != m["id"]:
            (staging / "manifest.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if dest.exists():
            shutil.rmtree(dest)
        staging.rename(dest)
    return m, warnings


def dev(folder: Path) -> tuple[dict, list[str]]:
    """Run an app straight from a folder you're working in. Returns (manifest, warnings); raises AppError."""
    folder = Path(folder).expanduser().resolve()
    m, errors, warnings = check(folder)
    if errors:
        raise AppError("\n".join(errors))
    links = _dev_links()
    links[m["id"]] = str(folder)
    _save_dev(links)
    return m, warnings


def remove(app_id: str) -> str | None:
    """Remove an added app: unlinks a dev folder (its files stay) or deletes an installed copy.
    Returns what was done, or None if there is no such app. Progress is kept (it's stored by id)."""
    links = _dev_links()
    if app_id in links:
        folder = links.pop(app_id)
        _save_dev(links)
        return f"stopped using {folder} (the folder itself is untouched)"
    d = APPS / app_id
    if ID.match(app_id) and d.is_dir() and not d.is_symlink():
        shutil.rmtree(d)
        return "removed"
    return None


# ---------------------------------------------------------------- the store

MAX_ZIP = 5 * 1024 * 1024
CATALOG_FRESH = 10 * 60            # seconds before the catalog is fetched again


def _allowed_url(url: str) -> bool:
    u = urllib.parse.urlparse(url)
    return u.scheme == "https" or (u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost"))   # http: a local test store


def _fetch(url: str, most: int, timeout: float = 15) -> bytes:
    if not _allowed_url(url):
        raise AppError(f"not a safe address: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "whileagent"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(most + 1)
    except OSError as e:
        raise AppError(f"can't reach the store ({getattr(e, 'reason', e)})")
    if len(data) > most:
        raise AppError("the download is too big")
    return data


def version_key(v) -> tuple:
    try:
        return tuple(int(x) for x in str(v).split("."))
    except ValueError:
        return (0,)


def _valid_entry(a) -> bool:
    return (isinstance(a, dict) and isinstance(a.get("id"), str) and ID.match(a["id"])
            and isinstance(a.get("name"), str) and isinstance(a.get("version"), str) and re.fullmatch(r"\d+(\.\d+){0,2}", a["version"])
            and isinstance(a.get("zip"), str) and re.fullmatch(r"[a-z0-9-]+-[\d.]+\.zip", a["zip"])
            and isinstance(a.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", a["sha256"])
            and a.get("kind", "game") in KINDS)


def catalog(fresh: bool = False) -> tuple[list[dict], str | None]:
    """The store's apps, and a note if they come from the copy saved last time (offline).
    Raises AppError if the store can't be reached and nothing was saved before."""
    saved = CACHE / "catalog.json"
    cached = None
    try:
        cached = json.loads(saved.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    if cached and not fresh and time.time() - cached.get("fetched", 0) < CATALOG_FRESH and cached.get("store") == STORE:
        return cached["apps"], None
    try:
        data = json.loads(_fetch(STORE + "catalog.json", 1024 * 1024))
        apps = [a for a in data.get("apps", []) if _valid_entry(a)]
    except (AppError, ValueError, AttributeError) as e:
        if cached and cached.get("store") == STORE:
            when = time.strftime("%d %b %H:%M", time.localtime(cached.get("fetched", 0)))
            return cached["apps"], f"Offline: the list from {when}."
        raise AppError(str(e) if isinstance(e, AppError) else "the store's list is broken")
    CACHE.mkdir(parents=True, exist_ok=True)
    saved.write_text(json.dumps({"store": STORE, "fetched": time.time(), "apps": apps}), encoding="utf-8")
    return apps, None


def installed_version(app_id: str) -> str | None:
    root = root_of(app_id)
    if root is None:
        return None
    try:
        return str(json.loads((root / "manifest.json").read_text(encoding="utf-8")).get("version") or "0")
    except (OSError, ValueError):
        return "0"


def state_of(entry: dict) -> str:
    """get | update | installed | dev (you're making an app with this id) | builtin"""
    if entry["id"] in builtin_ids():
        return "builtin"
    a = added().get(entry["id"])
    if not a:
        return "get"
    if a["dev"]:
        return "dev"
    return "update" if version_key(entry["version"]) > version_key(installed_version(entry["id"])) else "installed"


def get(app_id: str) -> tuple[dict, list[str]]:
    """Download an app from the store, check it, install it (or update it). Returns (manifest, warnings)."""
    apps, _ = catalog()
    entry = next((a for a in apps if a["id"] == app_id), None)
    if entry is None:
        apps, _ = catalog(fresh=True)
        entry = next((a for a in apps if a["id"] == app_id), None)
    if entry is None:
        raise AppError(f"no app called {app_id} in the store")
    if app_id in builtin_ids():
        raise AppError(f"{app_id} is already built in")
    data = _fetch(STORE + entry["zip"], MAX_ZIP, timeout=60)
    if hashlib.sha256(data).hexdigest() != entry["sha256"]:
        raise AppError("the download doesn't match the store's list (changed or damaged); try again later")
    with tempfile.TemporaryDirectory() as tmp:
        z = Path(tmp) / entry["zip"]
        z.write_bytes(data)
        with tempfile.TemporaryDirectory() as unpack:
            folder = _unzip(z, Path(unpack))
            m, errors, _ = check(folder)
            if errors or m["id"] != app_id or str(m.get("version")) != entry["version"]:
                raise AppError("the downloaded app isn't the one in the store's list")
        return add(z)


def image(app_id: str) -> tuple[bytes, str] | None:
    """A store app's picture icon (saved after the first time), or None. Returns (bytes, file extension)."""
    try:
        apps, _ = catalog()
    except AppError:
        return None
    entry = next((a for a in apps if a["id"] == app_id), None)
    url = entry and entry.get("image_url")
    if not (isinstance(url, str) and re.fullmatch(r"[\w./-]+\.(svg|png|webp)", url) and ".." not in url):
        return None
    ext = url.rsplit(".", 1)[1]
    saved = CACHE / "icons" / f"{app_id}-{entry['version']}.{ext}"
    if saved.is_file():
        return saved.read_bytes(), ext
    try:
        data = _fetch(urllib.parse.urljoin(STORE, "../" + url), 256 * 1024)
    except AppError:
        return None
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_bytes(data)
    return data, ext
