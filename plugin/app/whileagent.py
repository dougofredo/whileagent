"""WhileAgent: a popup with a quick game or flashcards while Claude Code works.

Claude Code hooks (see ../hooks/hooks.json) POST to this local server:
  /hook/start    UserPromptSubmit   a session started working
  /hook/working  PostToolUse        still working (also: resumed after a permission prompt)
  /hook/input    Notification       needs your input or permission
  /hook/stop     Stop               finished its turn
  /hook/end      SessionEnd         session closed

The window appears once a session has been working for `delay` seconds (so quick
answers don't flash a popup) and hides when no session is working. Applets inside
(web/applets/*) get "play" / "pause" messages from the shell page (web/shell/).

Settings live in ~/.whileagent/config.json, e.g. {"delay": 5, "focus": false, "idle": 3}:
  delay  seconds of work before the window appears (default 5)
  focus  true = take keyboard focus when appearing; false (default) = appear on top
         without interrupting your typing; click the window to play

  uv run whileagent               # normally started by the plugin's hooks
  uv run whileagent --show        # start with the window visible
  uv run whileagent --no-window   # server only, open http://127.0.0.1:8777 in a browser
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import re
import shutil
import tempfile
import os
import queue
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import userapps
import winwindow
from anki import AnkiError, convert as anki_convert
from storage import DB, Decks, Stats, Store

PORT = int(os.environ.get("WHILEAGENT_PORT", 8777))
WEB = (Path(__file__).parent / "web").resolve()
HOME = Path.home() / ".whileagent"
MEDIA = HOME / "media"            # pictures and sounds of imported Anki decks, one folder per deck
MEDIA_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
               ".svg": "image/svg+xml", ".bmp": "image/bmp", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".aac": "audio/aac",
               ".wav": "audio/wav", ".ogg": "audio/ogg", ".oga": "audio/ogg", ".opus": "audio/ogg", ".flac": "audio/flac",
               ".webm": "audio/webm", ".mp4": "audio/mp4"}
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".json": "application/json", ".png": "image/png",
         ".svg": "image/svg+xml", ".mp3": "audio/mpeg", ".wav": "audio/wav", ".mjs": "text/javascript; charset=utf-8",
         ".txt": "text/plain; charset=utf-8", ".md": "text/plain; charset=utf-8", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".gif": "image/gif", ".webp": "image/webp", ".ogg": "audio/ogg", ".m4a": "audio/mp4", ".woff": "font/woff",
         ".woff2": "font/woff2", ".ttf": "font/ttf", ".otf": "font/otf"}
HIDE_DELAY = 1.6  # seconds the "done" card stays up before the window hides
DEFAULTS = {"delay": 5, "focus": False, "idle": 3, "menubar": True, "hidden": [], "pick": "last", "labels": False,
            "theme": "dark", "text": "normal", "sounds": False}   # idle: seconds without typing before the popup may appear (0 = off)
CONTROL_HEADER = "X-WhileAgent"   # required on every POST: pages from other origins can't send it without our consent


def copy_to_clipboard(text: str) -> bool:
    """Copy text with the OS clipboard tool (pbcopy on macOS, wl-copy/xclip on Linux)."""
    for cmd in (["pbcopy"], ["wl-copy"], ["xclip", "-selection", "clipboard"]):
        try:
            subprocess.run(cmd, input=text, text=True, timeout=2, check=True)
            return True
        except Exception:
            continue
    return False


def input_idle_seconds() -> float:
    """Seconds since the last keyboard/mouse input (macOS and Windows, no permission needed). Large if unknown."""
    if winwindow.IS_WINDOWS:
        v = winwindow.input_idle_seconds()
        return 1e9 if v is None else v
    try:
        out = subprocess.run(["ioreg", "-c", "IOHIDSystem", "-d", "4"], capture_output=True, text=True, timeout=1).stdout
        m = re.search(r'"HIDIdleTime" = (\d+)', out)
        return int(m.group(1)) / 1e9 if m else 1e9
    except Exception:
        return 1e9


def load_config() -> dict:
    try:
        return {**DEFAULTS, **json.loads((HOME / "config.json").read_text())}
    except (OSError, json.JSONDecodeError):
        return dict(DEFAULTS)


def save_config(changes: dict) -> dict:
    """Merge validated settings into ~/.whileagent/config.json (keeps unknown keys)."""
    path = HOME / "config.json"
    try:
        current = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        current = {}
    current.update(changes)
    HOME.mkdir(exist_ok=True)
    path.write_text(json.dumps(current, indent=2) + "\n")
    return {**DEFAULTS, **current}


def clean_settings(new: dict) -> dict:
    out = {}
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if num(new.get("delay")) and 0 <= new["delay"] <= 600:
        out["delay"] = float(new["delay"])
    if num(new.get("idle")) and 0 <= new["idle"] <= 60:
        out["idle"] = float(new["idle"])
    for k in ("focus", "menubar", "labels", "sounds"):
        if isinstance(new.get(k), bool):
            out[k] = new[k]
    if new.get("theme") in ("dark", "light", "system"):   # system: follow the computer's light/dark setting
        out["theme"] = new["theme"]
    if new.get("text") in ("normal", "large"):
        out["text"] = new["text"]
    if new.get("pick") in ("last", "smart"):          # what opens: the last game, or Smart mode (Health / flashcards first)
        out["pick"] = new["pick"]
    hidden = new.get("hidden")
    if isinstance(hidden, list) and len(hidden) <= 100 and all(isinstance(h, str) and re.fullmatch(r"[a-z0-9_-]{1,40}", h) for h in hidden):
        out["hidden"] = sorted(set(hidden))
    return out


STALE_AFTER = 30 * 60      # a working session silent this long is treated as gone (crashed terminal, no end hook)
FORGET_DONE_AFTER = 60 * 60  # finished sessions drop off the list after this
CHECKPOINT_SILENCE = 10 * 60  # while working, time is saved as it goes, but not past this long without any event


def fs_path(value) -> str | None:
    """Cursor on Windows may send workspace roots as /c:/Users/...; turn those into C:/Users/..."""
    if not value:
        return None
    text = str(value)
    if len(text) >= 3 and text[0] == "/" and text[2] == ":":
        return text[1:]
    return text


def needs_you(payload: dict, state: str | None) -> bool:
    """Is this notification really asking for you? Claude Code sends its Notification hook both for
    questions that block it (approve a command, answer a question) and for reminders that don't:
    "Claude is waiting for your input" a minute after it finished, or "signed in". Those are not "needs you"."""
    if payload.get("hook_event_name") in ("PreToolUse", "PermissionRequest"):
        return True                        # it's about to ask you (a question tool, or an approval): always real
    kind = str(payload.get("notification_type") or "")
    if kind in ("permission_prompt", "elicitation_dialog"):
        return True
    if kind in ("idle_prompt", "auth_success"):
        return False
    if "waiting for your input" in str(payload.get("message") or "").lower():
        return False                       # older Claude Code versions: no type, same reminder text
    return state != "idle"                 # anything else: only while it's mid-task, not after it finished


class State:
    """Tracks every agent session (Claude, Cursor, Codex…) and broadcasts changes to the page."""

    def __init__(self, on_change, shown):
        self.lock = threading.Lock()
        # session_id -> {state: working|input|idle, agent, project, since, last}
        self.sessions: dict[str, dict] = {}
        self.since: float | None = None      # when the current "anyone working" stretch began
        self.reason = "idle"                 # why we're paused: idle | done | input
        self.clients: set[queue.Queue] = set()
        db = DB(HOME)
        self.stats = Stats(db)
        self.store = Store(db)
        self.decks = Decks(db)
        self.on_change = on_change
        self.shown = shown                   # () -> is the window visible?
        self.delay = 5.0                     # seconds of work before showing the game
        self.snoozed_until = lambda: 0.0     # set by main(): when popups resume
        threading.Thread(target=self._sweep, daemon=True).start()

    @property
    def working(self) -> bool:
        return any(v["state"] == "working" for v in self.sessions.values())

    def _lead(self) -> dict:
        """The session to name in the status line: the most recently active working one."""
        busy = [v for v in self.sessions.values() if v["state"] == "working"]
        pool = busy or list(self.sessions.values())
        return max(pool, key=lambda v: v["last"]) if pool else {}

    def snapshot(self) -> dict:
        lead = self._lead()
        rows = [{"id": sid, **v} for sid, v in self.sessions.items()]
        return {"type": "state", "working": self.working, "reason": self.reason, "since": self.since,
                "agent": lead.get("agent", ""), "project": lead.get("project", ""),
                "count": sum(v["state"] == "working" for v in self.sessions.values()),
                "list": rows, "shown": self.shown(), "delay": self.delay, "now": time.time(),
                "snoozed_until": self.snoozed_until(), "today": self.stats.today()}

    def broadcast(self, snap: dict):
        for q in list(self.clients):
            q.put(snap)

    def _credit(self, ses: dict, upto: float):
        """Save a working session's time since it was last counted (Today: time per agent and project)."""
        start = ses.get("counted")
        if ses.get("state") == "working" and start and upto > start:
            self.stats.add_work(ses.get("agent", ""), ses.get("project", ""), start, upto)
            ses["counted"] = upto

    def _settle(self, was: bool) -> bool:
        """Recompute the overall state after a change; returns the new 'working'."""
        now = self.working
        if now and not was:
            self.since = time.time()
        if was and not now and self.since:
            self.stats.add_waited(time.time() - self.since)
        if not now:  # paused: a waiting question beats "done"
            states = [v["state"] for v in self.sessions.values()]
            self.reason = "input" if "input" in states else ("done" if was or self.reason == "done" else self.reason)
        self.broadcast(self.snapshot())
        return now

    def hook(self, event: str, payload: dict, agent: str = ""):
        # Claude/Codex send session_id; Cursor uses conversation_id.
        sid = str(payload.get("session_id") or payload.get("conversation_id") or payload.get("sessionId")
                  or payload.get("conversationId") or f"{agent}-default")
        cwd = fs_path(payload.get("cwd") or (payload.get("workspace_roots") or payload.get("workspacePaths") or [None])[0])
        # Antigravity subagents: count their activity toward the top-level conversation, ignore their stops.
        root = payload.get("rootConversationId")
        sub = bool(root and str(root) != sid)
        if sub:
            if event not in ("start", "working", "input"):
                return
            sid = str(root)
        if event == "input" and not needs_you(payload, self.sessions.get(sid, {}).get("state")):
            return
        t = time.time()
        with self.lock:
            if sub and event != "input" and self.sessions.get(sid, {}).get("state") == "idle":
                return    # a subagent's late event (swarms: several fire with the final Stop) can't reopen a finished turn
            was = self.working
            if event == "end":
                if sid in self.sessions:
                    self._credit(self.sessions.pop(sid), t)
            else:
                ses = self.sessions.setdefault(sid, {"state": "idle", "agent": agent or "agent", "project": "", "since": None, "last": t})
                new = {"start": "working", "working": "working", "input": "input", "stop": "idle"}.get(event)
                if new and new != "working":
                    self._credit(ses, t)                 # the turn ended (or is waiting on you): save its time
                ses["last"] = t
                if agent:
                    ses["agent"] = agent
                if cwd:
                    ses["project"] = Path(cwd).name
                if new:
                    if new == "working" and ses["state"] != "working":
                        ses["since"] = ses["counted"] = t
                    ses["state"] = new
            now = self._settle(was)
        if now != was:
            self.on_change(now)

    def _sweep(self):
        while True:
            time.sleep(30)
            t = time.time()
            with self.lock:
                for v in self.sessions.values():       # long turns: save their time as they go
                    if v["state"] == "working":
                        self._credit(v, min(t, v["last"] + CHECKPOINT_SILENCE))
                was = self.working
                gone = [sid for sid, v in self.sessions.items()
                        if (v["state"] != "idle" and t - v["last"] > STALE_AFTER)
                        or (v["state"] == "idle" and t - v["last"] > FORGET_DONE_AFTER)]
                if not gone:
                    continue
                for sid in gone:
                    del self.sessions[sid]
                now = self._settle(was)
            if now != was:
                self.on_change(now)

    def refresh(self):
        with self.lock:
            self.broadcast(self.snapshot())

    def command(self, cmd: str, **extra):
        """Ask the page to do something (open an applet, show settings…)."""
        with self.lock:
            self.broadcast({"type": "command", "cmd": cmd, **extra})

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue()
        with self.lock:
            self.clients.add(q)
            q.put(self.snapshot())
        return q

    def unsubscribe(self, q):
        with self.lock:
            self.clients.discard(q)


class Handler(BaseHTTPRequestHandler):
    state: State
    ctl: "WindowControl"

    def log_message(self, *args):
        pass

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        if not self.headers.get(CONTROL_HEADER):
            return self.reply(403)
        n = int(self.headers.get("Content-Length") or 0)
        # only an Anki deck file may be big; everything else the page sends is small
        if n > (300 * 1024 * 1024 if u.path == "/decks/import" else 60 * 1024 * 1024):
            self.close_connection = True
            return self.send_json({"error": "That file is too big (over 300 MB)."}, 413)
        raw = self.rfile.read(n) if n else b""
        if u.path.startswith("/hook/"):
            try:
                payload = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                payload = {}
            agent = (urllib.parse.parse_qs(u.query).get("agent") or [""])[0][:20]
            event = u.path.split("/")[2]
            self.state.hook(event, payload, agent)
            # A new prompt is a new wait: closing the popup during the previous turn should not
            # keep it hidden. Tool events still respect that close, so the window stays away until then.
            if event == "start":
                self.ctl.dismissed = False
            # A missed stop can leave a session working with the window hidden. The next prompt or
            # tool event must be able to arm the popup again, even though "anyone working" did not flip.
            if event in ("start", "working"):
                self.ctl.ensure_popup()
            return self.reply(204)
        if u.path == "/window/show":
            self.ctl.show(force_focus=True)
            return self.reply(204)
        if u.path == "/window/hide":
            self.ctl.dismissed = True        # you closed it: don't re-arm until this stretch of work ends
            self.ctl.hide()
            return self.reply(204)
        if u.path == "/config":
            try:
                changes = clean_settings(json.loads(raw or b"{}"))
            except (json.JSONDecodeError, AttributeError):
                return self.reply(400)
            self.ctl.config.update(save_config(changes))
            self.state.delay = float(self.ctl.config["delay"])
            self.state.refresh()
            return self.send_json(self.ctl.config)
        if u.path == "/window/reset":          # back to the default size, in the bottom-right corner
            self.ctl.config.pop("window", None)
            path = HOME / "config.json"
            try:
                cur = json.loads(path.read_text())
                cur.pop("window", None)
                path.write_text(json.dumps(cur, indent=2) + "\n")
            except (OSError, json.JSONDecodeError):
                pass
            if self.ctl.window is not None:
                w, h = WINDOW_SIZE
                self.ctl.window.resize(w, h)
                x, y = (None, None) if winwindow.IS_WINDOWS else bottom_right(w, h)
                if x is not None:
                    self.ctl.window.move(x, y)
                elif (hwnd := self.ctl._win()):
                    threading.Timer(0.3, winwindow.place_bottom_right, (hwnd,)).start()   # once the new size applies
            return self.reply(204)
        if u.path == "/progress":
            try:
                p = json.loads(raw or b"{}")
                applet, unit, count = str(p["applet"]), str(p["unit"]), p["count"]
            except (json.JSONDecodeError, KeyError, TypeError):
                return self.reply(400)
            if not (re.fullmatch(r"[a-z0-9_-]{1,40}", applet) and re.fullmatch(r"[a-z][a-z ]{0,23}", unit)
                    and isinstance(count, int) and 0 < count <= 1000):
                return self.reply(400)
            self.state.stats.add_progress(applet, unit, count)
            self.state.refresh()
            return self.reply(204)
        if u.path == "/store":
            try:
                changes = json.loads(raw or b"{}")
                assert isinstance(changes, dict)
            except (json.JSONDecodeError, AssertionError):
                return self.reply(400)
            return self.reply(204 if self.state.store.update(changes) else 413)
        if u.path == "/snooze":
            mins = (urllib.parse.parse_qs(u.query).get("minutes") or ["0"])[0]
            self.ctl.snooze(float(mins) if mins.replace(".", "", 1).isdigit() else 0)
            return self.reply(204)
        if u.path == "/window/pin":
            # a tool (e.g. the scratchpad) is open: don't auto-hide when the agent finishes
            self.ctl.pinned = (urllib.parse.parse_qs(u.query).get("on") or ["0"])[0] == "1"
            return self.reply(204)
        if u.path == "/decks/import":
            # an Anki deck file (.apkg) sent by the page: turn it into a flashcards deck
            name = (urllib.parse.parse_qs(u.query).get("name") or [""])[0][:200]
            deck_id = "anki-" + hashlib.sha1(raw).hexdigest()[:12]
            MEDIA.mkdir(parents=True, exist_ok=True)
            tmp = Path(tempfile.mkdtemp(dir=MEDIA, prefix=".import-"))   # pictures and sounds land here first
            try:
                deck = anki_convert(raw, name, tmp)
                info = {k: deck.pop(k, 0) for k in ("skipped", "media_files", "media_missing", "media_bytes")}
                if info["media_files"]:
                    deck["media"] = deck_id
                if not self.state.decks.add(deck_id, deck):
                    return self.send_json({"error": "Too many imported decks: remove some first."}, 413)
                shutil.rmtree(MEDIA / deck_id, ignore_errors=True)     # importing the same file again replaces it
                if info["media_files"]:
                    tmp.rename(MEDIA / deck_id)
                return self.send_json({"id": deck_id, "name": deck["name"], "count": len(deck["cards"]), **info})
            except AnkiError as e:
                return self.send_json({"error": str(e)}, 422)
            except Exception as e:                       # anything unexpected: say so, don't crash the server thread
                print(f"anki import failed: {e!r}", file=sys.stderr, flush=True)
                return self.send_json({"error": "Couldn't read that deck."}, 422)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        if u.path == "/decks/remove":
            deck_id = (urllib.parse.parse_qs(u.query).get("id") or [""])[0]
            found = self.state.decks.remove(deck_id)
            if re.fullmatch(r"anki-[0-9a-f]{12}", deck_id):
                shutil.rmtree(MEDIA / deck_id, ignore_errors=True)
            return self.reply(204 if found else 404)
        if u.path in ("/appstore/get", "/appstore/remove"):
            app_id = (urllib.parse.parse_qs(u.query).get("id") or [""])[0]
            try:
                if u.path == "/appstore/get":
                    m, _ = userapps.get(app_id)
                    return self.send_json({"ok": True, "id": m["id"], "name": m["name"], "kind": m.get("kind", "game")})
                done = userapps.remove(app_id)
                return self.send_json({"ok": True} if done else {"error": f"no added app called {app_id}"}, 200 if done else 404)
            except userapps.AppError as e:
                return self.send_json({"error": str(e).splitlines()[0]}, 502)
        if u.path == "/clipboard":
            return self.reply(204 if copy_to_clipboard(raw[:200_000].decode("utf-8", "replace")) else 501)
        if u.path == "/quit":
            self.reply(204)
            threading.Timer(0.2, lambda: os._exit(0)).start()
            return
        self.reply(404)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/state":
            return self.stream()
        if u.path == "/store":
            # only the WhileAgent page itself (not a site that points its own name at this computer)
            if self.headers.get("Host", "") not in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"):
                return self.reply(403)
            return self.send_json(self.state.store.all())
        if u.path == "/decks" or u.path.startswith("/decks/"):
            # imported decks, for the flashcards applet (a sandboxed frame, so it needs CORS)
            if u.path == "/decks":
                return self.send_json(self.state.decks.list(), cors=True)
            m = re.fullmatch(r"/decks/(anki-[0-9a-f]{12})/media/([0-9a-f]{16}\.[a-z0-9]{2,5})", u.path)
            if m:
                return self.send_media(MEDIA / m.group(1) / m.group(2))
            data = self.state.decks.get(u.path[len("/decks/"):].removesuffix(".json"))
            if data is None:
                return self.reply(404)
            return self.send_json(json.loads(data), cors=True)
        if u.path == "/stats":
            return self.send_json({"week": self.state.stats.week()})
        if u.path == "/health":
            snap = self.state.snapshot()
            snap.update(config=self.ctl.config, pid=os.getpid())
            return self.send_json(snap)
        if u.path == "/appstore/catalog":
            # the store's apps (userapps.catalog), each with what you can do: get, update, installed…
            fresh = "fresh=1" in (u.query or "")
            try:
                apps, note = userapps.catalog(fresh=fresh)
            except userapps.AppError as e:
                return self.send_json({"apps": [], "error": str(e)})
            out = [{k: a.get(k) for k in ("id", "name", "version", "author", "icon", "color", "kind", "description",
                                          "permissions", "size")}
                   | {"image": bool(a.get("image_url")), "state": userapps.state_of(a), "installed": userapps.installed_version(a["id"])}
                   for a in apps]
            return self.send_json({"apps": out, "note": note})
        m = re.fullmatch(r"/appstore/image/([a-z][a-z0-9-]{1,31})", u.path)
        if m:
            got = userapps.image(m.group(1))
            if not got:
                return self.reply(404)
            data, ext = got
            self.send_response(200)
            self.send_header("Content-Type", TYPES.get("." + ext, "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; sandbox")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "private, max-age=3600")
            self.end_headers()
            self.wfile.write(data)
            return
        if u.path == "/applets/index.json":
            # the built-in apps, then the ones you added (userapps.py)
            ids = userapps.builtin_ids()
            return self.send_json(ids + [i for i in userapps.added() if i not in ids])
        if u.path == "/applets/added.json":
            # which apps you added, and which run from a folder you're working in (the shell marks them)
            return self.send_json({i: {"dev": a["dev"]} for i, a in userapps.added().items()})
        m = re.fullmatch(r"/applets/([a-z][a-z0-9-]{1,31})/(.*)", u.path)
        if m and m.group(1) not in userapps.builtin_ids():
            return self.send_added_app(m.group(1), urllib.parse.unquote(m.group(2)) or "index.html")
        if u.path == "/":
            self.send_response(302)
            self.send_header("Location", "/shell/")
            self.end_headers()
            return
        f = (WEB / u.path.lstrip("/")).resolve()
        if f.is_dir():
            f = f / "index.html"
        if not f.is_relative_to(WEB) or not f.is_file():
            return self.reply(404)
        data = f.read_bytes()
        self.send_response(200)
        if u.path.startswith("/applets/"):
            # applets run in a sandboxed frame (no origin), so their own files need CORS to load
            self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Type", TYPES.get(f.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_added_app(self, app_id: str, rel: str):
        """A file of an app you added. Unlike built-in apps, its pages may load only its own files and the SDK:
        no internet, no other part of WhileAgent (APP_CSP)."""
        root = userapps.root_of(app_id)
        if root is None:
            return self.reply(404)
        f = (root / rel).resolve()
        if f.is_dir():
            f = f / "index.html"
        if not f.is_relative_to(root) or not f.is_file() or any(part.startswith(".") for part in f.relative_to(root).parts):
            return self.reply(404)
        data = f.read_bytes()
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Type", TYPES.get(f.suffix.lower(), "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        port = self.server.server_port
        own = " ".join(f"http://{h}:{port}/applets/{app_id}/" for h in ("127.0.0.1", "localhost"))
        sdk = " ".join(f"http://{h}:{port}/shell/sdk.js" for h in ("127.0.0.1", "localhost"))
        self.send_header("Content-Security-Policy",
                         f"default-src 'none'; script-src {own} {sdk} 'unsafe-inline'; style-src {own} 'unsafe-inline'; "
                         f"img-src {own} data: blob:; media-src {own} data: blob:; font-src {own} data:; connect-src {own}; "
                         "frame-src 'none'; worker-src 'none'; form-action 'none'; base-uri 'none'")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_media(self, f: Path):
        """A picture or sound of an imported deck. Supports byte ranges: Safari's audio player needs them."""
        if not f.is_file():
            return self.reply(404)
        size = f.stat().st_size
        start, end = 0, size - 1
        rng = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", "").strip())
        if rng and (rng.group(1) or rng.group(2)):
            if rng.group(1):
                start = int(rng.group(1))
                end = min(int(rng.group(2)), size - 1) if rng.group(2) else size - 1
            else:
                start = max(0, size - int(rng.group(2)))
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                return self.end_headers()
        with open(f, "rb") as fh:
            fh.seek(start)
            data = fh.read(end - start + 1)
        self.send_response(206 if rng and (rng.group(1) or rng.group(2)) else 200)
        self.send_header("Content-Type", MEDIA_TYPES.get(f.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Accept-Ranges", "bytes")
        if start or end != size - 1:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Access-Control-Allow-Origin", "*")
        # files come from strangers' decks: never let one run as a page (an SVG could carry a script)
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; sandbox")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "private, max-age=86400")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, obj, code: int = 200, cors: bool = False):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        if cors:
            self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def reply(self, code: int):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        q = self.state.subscribe()
        try:
            while True:
                try:
                    self.wfile.write(f"data: {json.dumps(q.get(timeout=15))}\n\n".encode())
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                self.wfile.flush()
        except OSError:
            pass
        finally:
            self.state.unsubscribe(q)


class WindowControl:
    """Shows the window after `delay` seconds of work, hides it when work stops,
    and hands keyboard focus back to the app you were in."""

    def __init__(self, config: dict):
        self.config = config
        self.window = None
        self.state: State | None = None
        self.prev_app = None
        self.visible = False
        self.pinned = False                  # set by the page while a tool applet is open
        self.snooze_until = 0.0              # "don't pop up" until this time
        self.show_timer: threading.Timer | None = None
        self.hide_timer: threading.Timer | None = None
        self.dismissed = False               # closed by you while agents work: no re-arming until they stop
        self.hwnd: int | None = None         # Windows: the native window, shown/hidden through Win32 (winwindow.py)
        self.placed = False

    # -- macOS helpers (no-ops elsewhere)
    def _frontmost(self):
        try:
            from AppKit import NSWorkspace
            app = NSWorkspace.sharedWorkspace().frontmostApplication()
            return None if app is None or app.processIdentifier() == os.getpid() else app
        except Exception:
            return None

    def _win(self) -> int | None:
        if winwindow.IS_WINDOWS and self.hwnd is None and self.window is not None:
            self.hwnd = winwindow.hwnd_of(self.window)
        return self.hwnd if winwindow.IS_WINDOWS else None

    def _we_are_active(self) -> bool:
        if self._win():
            return winwindow.is_foreground(self.hwnd)
        try:
            from AppKit import NSApplication
            return bool(NSApplication.sharedApplication().isActive())
        except Exception:
            return False

    def _restore_focus(self):
        try:
            from AppKit import NSApplicationActivateIgnoringOtherApps
            if self.prev_app is not None and self._we_are_active():
                self.prev_app.activateWithOptions_(NSApplicationActivateIgnoringOtherApps)
        except Exception:
            pass

    def _front_without_focus(self):
        """Bring the window on top without activating the app (keeps your typing where it is)."""
        try:
            from PyObjCTools import AppHelper
            AppHelper.callAfter(self.window.native.orderFrontRegardless)
        except Exception:
            self.window.show()

    def _cancel(self, attr):
        t = getattr(self, attr)
        if t:
            t.cancel()
            setattr(self, attr, None)

    def show(self, force_focus: bool = False):
        self._cancel("show_timer")
        self._cancel("hide_timer")
        if self.visible:
            return
        if self.window is None:              # GUI not ready yet: try again shortly
            self.show_timer = threading.Timer(0.5, self._show_when_idle)
            self.show_timer.daemon = True
            self.show_timer.start()
            return
        self.prev_app = self._frontmost() or self.prev_app
        h = self._win()
        if h:                                # Windows: on top, without taking the focus unless asked
            if not self.placed:
                self.placed = winwindow.place_bottom_right(h)
            shown = winwindow.show(h, focus=bool(force_focus or self.config.get("focus")))
        else:
            shown = False
        if shown:
            pass
        elif force_focus or self.config.get("focus"):
            self.window.show()
        else:
            self._front_without_focus()
        self.visible = True
        if self.state:
            self.state.refresh()

    def hide(self, delay: float = 0):
        self._cancel("show_timer")
        self._cancel("hide_timer")
        if self.window is None:
            return

        def go():
            self.hide_timer = None
            if self.visible:
                self._restore_focus()
                h = self._win()
                if not (h and winwindow.hide(h)):
                    self.window.hide()
                self.visible = False
                if self.state:
                    self.state.refresh()

        if delay:
            self.hide_timer = threading.Timer(delay, go)
            self.hide_timer.daemon = True
            self.hide_timer.start()
        else:
            go()

    @property
    def snoozed(self) -> bool:
        return time.time() < self.snooze_until

    def snooze(self, minutes: float):
        self.snooze_until = time.time() + minutes * 60 if minutes > 0 else 0.0
        if self.snoozed and self.visible:
            self.hide()
        if self.state:
            self.state.refresh()

    def _show_when_idle(self):
        """After the delay: wait until you stop typing for a moment, so the popup never lands mid-sentence."""
        need = float(self.config.get("idle", 3) or 0)
        while need and self.state and self.state.working and self.show_timer and input_idle_seconds() < need:
            time.sleep(0.5)
        if (self.state is None or self.state.working) and not self.snoozed and not self.dismissed:
            self.show()

    def ensure_popup(self):
        """Arm the popup if an agent is working and the window is hidden (unless you closed it during this work)."""
        if self.state and self.state.working and not self.dismissed:
            self.on_change(True)

    def on_change(self, working: bool):
        if working:
            self._cancel("hide_timer")
            if not self.visible and not self.show_timer:
                self.show_timer = threading.Timer(float(self.config.get("delay", 5)), self._show_when_idle)
                self.show_timer.daemon = True
                self.show_timer.start()
        else:
            self.dismissed = False
            self._cancel("show_timer")   # finished before the delay: never pop up
            # Hide again only if you weren't using it: if you clicked into WhileAgent, it stays (Esc to leave).
            if self.visible and not self.pinned and not self._we_are_active():
                self.hide(HIDE_DELAY)


WINDOW_SIZE = (620, 430)
WINDOW_MIN, WINDOW_MAX = (480, 340), (1800, 1400)


def window_size(config: dict) -> tuple[int, int]:
    """The size you last gave the window (saved when you resize it), else the default."""
    try:
        w, h = int(config["window"]["w"]), int(config["window"]["h"])
    except (KeyError, TypeError, ValueError):
        return WINDOW_SIZE
    return (min(max(w, WINDOW_MIN[0]), WINDOW_MAX[0]), min(max(h, WINDOW_MIN[1]), WINDOW_MAX[1]))


def remember_size(config: dict):
    """A handler for the window's resized event: saves the size a moment after you stop dragging."""
    timer = None

    def save(w, h):
        size = {"w": int(w), "h": int(h)}
        if size["w"] >= WINDOW_MIN[0] and size["h"] >= WINDOW_MIN[1] and config.get("window") != size:
            config["window"] = size
            save_config({"window": size})

    def on_resized(w, h):
        nonlocal timer
        if timer:
            timer.cancel()
        timer = threading.Timer(0.8, save, (w, h))
        timer.daemon = True
        timer.start()
    return on_resized


def bottom_right(width: int, height: int) -> tuple[int | None, int | None]:
    try:
        import webview
        s = webview.screens[0]
        return s.width - width - 24, s.height - height - 60
    except Exception:
        return None, None


def hide_dock_icon():
    """Run as a background accessory app: no Dock icon, no menu bar takeover."""
    try:
        from AppKit import NSApplication
        from PyObjCTools import AppHelper
        AppHelper.callAfter(lambda: NSApplication.sharedApplication().setActivationPolicy_(1))
    except Exception:
        pass


def main():
    # Output goes to ~/.whileagent/app.log when the hook starts us. On Windows a file defaults to an old encoding
    # (cp1252) with no "⏳": the first print would crash the app. UTF-8 everywhere, never failing on a character.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--show", action="store_true", help="start with the window visible")
    ap.add_argument("--no-window", action="store_true", help="server only (use a browser)")
    ap.add_argument("--delay", type=float, help="seconds of work before the window appears")
    ap.add_argument("--focus", action="store_true", help="take keyboard focus when appearing")
    a = ap.parse_args()

    config = load_config()
    if a.delay is not None:
        config["delay"] = a.delay
    if a.focus:
        config["focus"] = True

    ctl = WindowControl(config)
    state = State(on_change=ctl.on_change, shown=lambda: ctl.visible if ctl.window else None)
    ctl.state = state
    state.delay = float(config["delay"])
    state.snoozed_until = lambda: ctl.snooze_until if ctl.snoozed else 0.0
    Handler.state, Handler.ctl = state, ctl
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    except OSError as e:
        if e.errno == 48:
            raise SystemExit(f"Port {a.port} is busy: WhileAgent is probably already running.")
        raise
    srv.daemon_threads = True
    url = f"http://127.0.0.1:{a.port}/shell/"
    print(f"⏳ WhileAgent listening on {url}  (delay {config['delay']}s, focus {config['focus']})", flush=True)

    if a.no_window:
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print()
        return

    threading.Thread(target=srv.serve_forever, daemon=True).start()
    import webview
    w, h = window_size(config)
    # Windows: placed on first show through Win32 instead (the screen size here can be in other units with scaling)
    x, y = (None, None) if winwindow.IS_WINDOWS else bottom_right(w, h)
    win = webview.create_window("WhileAgent", url, width=w, height=h, x=x, y=y, on_top=True,
                                hidden=not a.show, min_size=WINDOW_MIN)
    ctl.window, ctl.visible = win, a.show

    def closing():
        ctl.dismissed = True   # same as the hide button: stay closed until the next prompt
        ctl.hide()     # closing just hides; quit with /whileagent:off
        return False

    win.events.closing += closing
    win.events.resized += remember_size(ctl.config)
    def on_start():
        hide_dock_icon()
        if config.get("menubar", True):
            if winwindow.IS_WINDOWS:
                import traywin               # the tray icon, next to the clock
                traywin.start(state, ctl, url)
            else:
                import menubar
                menubar.start(state, ctl, url)

    try:
        webview.start(on_start)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
