"""WhileAgent's menu-bar icon (macOS): agent status at a glance and a small menu.

    kite            nothing running
    kite 0:42       an agent is working: the kite's eyes blink (kite 2 · 0:42 when several are)
    kite 🔔         an agent needs you
    kite ✓          just finished (for a minute)

The kite is a template image (icons/menubar*.png, made by tools/brand/menubar-frames.mjs), so macOS
draws it black or white to match the menu bar. If the images are missing it falls back to ⏳.

Uses PyObjC, which comes with pywebview on macOS. Must be started after the Cocoa app is running
(from webview.start's callback); does nothing on other systems.
"""

from __future__ import annotations

import os
import threading
import time
import webbrowser
from pathlib import Path

ICONS = Path(__file__).parent / "icons"
FRAMES = 8
FRAME_TIME = 0.2      # seconds per frame: the same 1.6 s blink as the SVG

NAMES = {"claude": "Claude", "cursor": "Cursor", "codex": "Codex", "copilot": "Copilot",
         "droid": "Droid", "antigravity": "Antigravity"}
DONE_SHOWN_FOR = 60   # seconds the ✓ stays in the menu bar


def _clock(s: float) -> str:
    s = max(0, int(s))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _name(agent: str) -> str:
    return NAMES.get(agent, agent.capitalize() if agent else "Agent")


def status_rows(s: dict, limit: int = 6) -> list[str]:
    """One line per session for the menu, most urgent first (also used by the Windows tray, traywin.py)."""
    rows = []
    order = {"input": 0, "working": 1, "idle": 2}
    for r in sorted(s["list"], key=lambda r: (order.get(r["state"], 3), -r["last"]))[:limit]:
        if r["state"] == "idle" and not r.get("since"):
            continue
        who = f"{_name(r['agent'])} · {r['project'] or 'unknown project'}"
        if r["state"] == "working":
            rows.append(f"●  {who} · working {int((time.time() - (r.get('since') or r['last'])) // 60)} min")
        elif r["state"] == "input":
            rows.append(f"🔔  {who} · needs you")
        else:
            rows.append(f"✓  {who} · done {int((time.time() - r['last']) // 60)} min ago")
    return rows


class MenuBar:
    def __init__(self, state, ctl, url: str):
        self.state, self.ctl, self.url = state, ctl, url
        self.item = None
        self.target = None
        self.actions: dict[int, callable] = {}
        self.done_at = 0.0
        self.last_menu_key = None
        self.still = None          # NSImage (kite, eyes open), or None: then the title shows ⏳
        self.frames: list = []
        self.frame = 0
        self.working = False

    # ------------------------------------------------------------------ start
    def start(self) -> bool:
        try:
            from AppKit import NSObject  # noqa: F401
            from PyObjCTools import AppHelper
        except Exception:
            return False
        AppHelper.callAfter(self._create)
        threading.Thread(target=self._loop, daemon=True).start()
        return True

    def _create(self):
        from AppKit import NSMenu, NSObject, NSStatusBar, NSVariableStatusItemLength
        import objc

        bar = self

        class WhileAgentMenuTarget(NSObject):          # receives menu clicks (main thread)
            @objc.python_method
            def run(self, tag):
                fn = bar.actions.get(tag)
                if fn:
                    threading.Thread(target=fn, daemon=True).start()

            def act_(self, sender):
                self.run(sender.tag())

        self.target = WhileAgentMenuTarget.alloc().init()
        self.item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        self._load_icons()
        button = self.item.button()
        if self.still is not None:
            from AppKit import NSImageLeft
            button.setImage_(self.still)
            button.setImagePosition_(NSImageLeft)
            button.setTitle_("")
        else:
            button.setTitle_("⏳")
        button.setToolTip_("WhileAgent")
        menu = NSMenu.alloc().init()
        menu.setAutoenablesItems_(False)
        self.item.setMenu_(menu)
        self._update()

    def _load_icons(self):
        from AppKit import NSImage

        def load(name):
            img = NSImage.alloc().initWithContentsOfFile_(str(ICONS / name))
            if img is None:
                return None
            img.setSize_((18, 18))
            img.setTemplate_(True)
            return img

        self.still = load("menubar.png")
        frames = [load(f"menubar-{i}.png") for i in range(FRAMES)]
        self.frames = frames if self.still is not None and all(frames) else []

    @staticmethod
    def _reduce_motion() -> bool:
        try:
            from AppKit import NSWorkspace
            return bool(NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion())
        except Exception:
            return False

    # ------------------------------------------------------------------ refresh
    def _loop(self):
        from PyObjCTools import AppHelper
        tick = 0
        while True:
            time.sleep(FRAME_TIME)
            if self.item is None:
                continue
            tick += 1
            if tick % round(1 / FRAME_TIME) == 0:
                AppHelper.callAfter(self._update)
            elif self.working and self.frames:
                AppHelper.callAfter(self._blink)

    def _blink(self):
        """Next animation frame while an agent works (still icon if Reduce motion is on)."""
        if not self.working or not self.frames or self._reduce_motion():
            return
        self.frame = (self.frame + 1) % FRAMES
        self.item.button().setImage_(self.frames[self.frame])

    def _snapshot(self) -> dict:
        with self.state.lock:
            return self.state.snapshot()

    def _title(self, s: dict) -> str:
        now = time.time()
        working = s["working"]
        if not working and s["reason"] == "done" and s["list"]:
            self.done_at = max(r["last"] for r in s["list"])   # when the last session finished
        icon = "" if self.still is not None else "⏳"      # the kite image sits left of the text
        pad = " "
        if working:
            t = _clock(now - (s["since"] or now))
            return f"{icon}{pad}{s['count']} · {t}" if s["count"] > 1 else f"{icon}{pad}{t}"
        if any(r["state"] == "input" for r in s["list"]):
            return f"{icon}{pad}🔔"
        if now - self.done_at < DONE_SHOWN_FOR:
            return f"{icon}{pad}✓"
        return icon

    def _update(self):
        s = self._snapshot()
        title = self._title(s)
        button = self.item.button()
        if button.title() != title:
            button.setTitle_(title)
        was, self.working = self.working, bool(s["working"])
        if was and not self.working and self.still is not None:
            self.frame = 0
            button.setImage_(self.still)          # eyes open again when the work stops
        # rebuild the menu only when what it shows changes (minutes, not seconds)
        rows = status_rows(s)
        snoozed = self.ctl.snoozed
        today = self._today_line(s)
        key = (tuple(rows), snoozed, int(self.ctl.snooze_until // 60), today)
        if key != self.last_menu_key:
            self.last_menu_key = key
            self._build_menu(rows, snoozed, today)

    @staticmethod
    def _today_line(s: dict) -> str:
        d = s.get("today") or {}
        waited = d.get("waited", 0) + ((time.time() - s["since"]) if s["working"] and s["since"] else 0)
        if waited < 60 and not d.get("progress"):
            return ""
        m = int(waited // 60)
        line = f"Today: {m // 60} h {m % 60} min of agent time" if m >= 60 else f"Today: {m} min of agent time"
        done = [f"{n} {u[:-1] if n == 1 and u.endswith('s') else u}" for u, n in (d.get("progress") or {}).items() if n]
        return line + (" → " + " · ".join(done) if done else "")

    def _build_menu(self, rows: list[str], snoozed: bool, today: str = ""):
        from AppKit import NSMenuItem

        menu = self.item.menu()
        menu.removeAllItems()
        self.actions = {}

        def add(title, fn=None):
            it = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, "act:" if fn else None, "")
            if fn:
                tag = len(self.actions) + 1
                self.actions[tag] = fn
                it.setTag_(tag)
                it.setTarget_(self.target)
            else:
                it.setEnabled_(False)
            menu.addItem_(it)

        for r in rows or ["No agent activity yet"]:
            add(r)
        if today:
            menu.addItem_(NSMenuItem.separatorItem())
            add(today)
        menu.addItem_(NSMenuItem.separatorItem())
        add("Open WhileAgent", lambda: self.ctl.show(force_focus=True))
        add("Next prompt…", self._next_prompt)
        add("Open in browser", lambda: webbrowser.open(self.url))
        menu.addItem_(NSMenuItem.separatorItem())
        if snoozed:
            until = time.strftime("%H:%M", time.localtime(self.ctl.snooze_until))
            add(f"Popups paused until {until} · resume", lambda: self.ctl.snooze(0))
        else:
            add("Don't pop up for 1 hour", lambda: self.ctl.snooze(60))
        add("Settings…", self._settings)
        add("Quit WhileAgent", lambda: os._exit(0))

    # ------------------------------------------------------------------ actions
    def _next_prompt(self):
        self.ctl.show(force_focus=True)
        self.state.command("open", applet="scratchpad")

    def _settings(self):
        self.ctl.show(force_focus=True)
        self.state.command("settings")


def start(state, ctl, url: str) -> MenuBar | None:
    bar = MenuBar(state, ctl, url)
    return bar if bar.start() else None
