"""WhileAgent's tray icon on Windows: the counterpart of the macOS menu-bar kite (menubar.py).

    hover       WhileAgent · working 2:14   (or "2 working", "needs you", "done", "idle")
    left-click  open the window
    right-click the menu: each session, today's agent time, Open, Next prompt, Open in browser,
                Don't pop up for 1 hour / resume, Settings, Quit

Uses Windows Forms through pythonnet, which pywebview already uses on Windows: nothing extra to install.
The icon runs its own message loop on a separate STA thread, so it never waits on the main window.
Does nothing on other systems, or if Windows Forms can't load (start() then returns None).
"""
from __future__ import annotations

import os
import threading
import time
import webbrowser
from pathlib import Path

import menubar

ICON = Path(__file__).parent / "icons" / "tray.ico"


class Tray:
    def __init__(self, state, ctl, url: str):
        self.state, self.ctl, self.url = state, ctl, url
        self.icon = None
        self.forms = None

    def start(self) -> bool:
        if os.name != "nt" or not ICON.is_file():
            return False
        try:
            import clr  # noqa: F401  (pythonnet)
            from System.Threading import ApartmentState, Thread, ThreadStart
        except Exception:
            return False
        th = Thread(ThreadStart(self._run))
        th.SetApartmentState(ApartmentState.STA)   # Windows Forms menus need a single-threaded apartment
        th.IsBackground = True                       # doesn't keep the app alive on its own
        th.Start()
        return True

    # ------------------------------------------------------------------ the tray thread
    def _run(self):
        try:
            import clr
            clr.AddReference("System.Windows.Forms")
            clr.AddReference("System.Drawing")
            import System.Windows.Forms as F
            from System.Drawing import Icon
        except Exception as e:
            print(f"tray icon unavailable: {e}", flush=True)
            return
        self.forms = F
        icon = F.NotifyIcon()
        icon.Icon = Icon(str(ICON))
        icon.Text = "WhileAgent"
        icon.ContextMenuStrip = F.ContextMenuStrip()
        icon.ContextMenuStrip.Opening += lambda sender, e: self._build_menu()
        icon.MouseClick += self._clicked
        icon.Visible = True
        self.icon = icon
        self._build_menu()                           # never empty, even before the first right-click
        timer = F.Timer()
        timer.Interval = 1000
        timer.Tick += lambda sender, e: self._tooltip()
        timer.Start()
        F.Application.Run()                          # this thread's message loop: menus and clicks

    def _clicked(self, sender, e):
        if e.Button == self.forms.MouseButtons.Left:
            self._do(lambda: self.ctl.show(force_focus=True))

    @staticmethod
    def _do(fn):
        """Menu actions run off the tray thread, so a slow one never freezes the menu."""
        threading.Thread(target=fn, daemon=True).start()

    def _snapshot(self) -> dict:
        with self.state.lock:
            return self.state.snapshot()

    def _tooltip(self):
        try:
            s = self._snapshot()
            if s["working"]:
                t = menubar._clock(time.time() - (s["since"] or time.time()))
                text = f"{s['count']} working · {t}" if s["count"] > 1 else f"working · {t}"
            elif any(r["state"] == "input" for r in s["list"]):
                text = "needs you"
            elif s["reason"] == "done" and s["list"]:
                text = "done"
            else:
                text = "idle"
            if self.ctl.snoozed:
                text += " · popups paused"
            full = f"WhileAgent · {text}"[:63]          # Windows' limit for tray tooltips
            if self.icon.Text != full:
                self.icon.Text = full
        except Exception:
            pass

    def _build_menu(self):
        F = self.forms
        menu = self.icon.ContextMenuStrip
        menu.Items.Clear()

        def add(title, fn=None):
            item = F.ToolStripMenuItem(title)
            if fn:
                item.Click += lambda sender, e: self._do(fn)
            else:
                item.Enabled = False
            menu.Items.Add(item)

        s = self._snapshot()
        for r in menubar.status_rows(s) or ["No agent activity yet"]:
            add(r)
        today = menubar.MenuBar._today_line(s)
        if today:
            menu.Items.Add(F.ToolStripSeparator())
            add(today)
        menu.Items.Add(F.ToolStripSeparator())
        add("Open WhileAgent", lambda: self.ctl.show(force_focus=True))
        add("Next prompt…", self._next_prompt)
        add("Open in browser", lambda: webbrowser.open(self.url))
        menu.Items.Add(F.ToolStripSeparator())
        if self.ctl.snoozed:
            until = time.strftime("%H:%M", time.localtime(self.ctl.snooze_until))
            add(f"Popups paused until {until} · resume", lambda: self.ctl.snooze(0))
        else:
            add("Don't pop up for 1 hour", lambda: self.ctl.snooze(60))
        add("Settings…", self._settings)
        add("Quit WhileAgent", self._quit)

    # ------------------------------------------------------------------ actions
    def _next_prompt(self):
        self.ctl.show(force_focus=True)
        self.state.command("open", applet="scratchpad")

    def _settings(self):
        self.ctl.show(force_focus=True)
        self.state.command("settings")

    def _quit(self):
        try:
            self.icon.Visible = False                # or the icon lingers until the mouse passes over it
        except Exception:
            pass
        os._exit(0)


def start(state, ctl, url: str) -> Tray | None:
    tray = Tray(state, ctl, url)
    return tray if tray.start() else None
