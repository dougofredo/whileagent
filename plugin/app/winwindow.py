"""Windows window handling, straight through the Win32 API (ctypes, nothing to install).

Why not pywebview's own show()/hide() on Windows:
  - its show() also calls Activate(): a background app may not take the focus, so Windows refuses and
    flashes the taskbar button instead of showing the window in front;
  - the window's position from the screen size can land off-screen with display scaling (125%, 150%…),
    because the screen size and the window position aren't in the same units.
So here the window is shown on top *without* taking the focus (like on macOS: your typing stays where it is),
placed in the bottom-right corner of the work area (the screen minus the taskbar, in the window's own units),
and hidden again, all with Win32 calls. Every function returns False if it couldn't, so callers can fall back.
"""
from __future__ import annotations

import ctypes
import os

IS_WINDOWS = os.name == "nt"

SW_HIDE, SW_SHOWNOACTIVATE, SW_SHOW = 0, 4, 5
HWND_TOPMOST = ctypes.c_void_p(-1)   # (HWND)-1, pointer-sized
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_SHOWWINDOW, SWP_ASYNCWINDOWPOS = 0x1, 0x2, 0x10, 0x40, 0x4000
SPI_GETWORKAREA = 0x30
MARGIN = 16


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]


_U32 = None


def _user32():
    """user32 with every function's exact argument types declared. Without them, ctypes passes numbers as 32-bit
    ints, and on 64-bit Windows a handle like HWND_TOPMOST (-1) arrives wrong: SetWindowPos then fails silently."""
    global _U32
    if _U32 is None:
        from ctypes import wintypes as W
        u = ctypes.windll.user32  # type: ignore[attr-defined]
        u.SetWindowPos.argtypes = [W.HWND, W.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        u.SetWindowPos.restype = W.BOOL
        u.ShowWindowAsync.argtypes = [W.HWND, ctypes.c_int]
        u.ShowWindowAsync.restype = W.BOOL
        u.GetWindowRect.argtypes = [W.HWND, ctypes.POINTER(RECT)]
        u.GetWindowRect.restype = W.BOOL
        u.SystemParametersInfoW.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        u.SystemParametersInfoW.restype = W.BOOL
        u.SetForegroundWindow.argtypes = [W.HWND]
        u.SetForegroundWindow.restype = W.BOOL
        u.GetForegroundWindow.argtypes = []
        u.GetForegroundWindow.restype = W.HWND
        u.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
        u.GetLastInputInfo.restype = W.BOOL
        _U32 = u
    return _U32


def hwnd_of(window) -> int | None:
    """The native window handle of a pywebview window (WinForms Form.Handle)."""
    try:
        return int(window.native.Handle.ToInt64())
    except Exception:
        return None


def place_bottom_right(hwnd: int) -> bool:
    try:
        u = _user32()
        work, win = RECT(), RECT()
        if not u.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.cast(ctypes.byref(work), ctypes.c_void_p), 0) \
                or not u.GetWindowRect(hwnd, ctypes.byref(win)):
            return False
        w, h = win.right - win.left, win.bottom - win.top
        x, y = max(work.left, work.right - w - MARGIN), max(work.top, work.bottom - h - MARGIN)
        return bool(u.SetWindowPos(hwnd, HWND_TOPMOST, x, y, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS))
    except Exception:
        return False


def show(hwnd: int, focus: bool = False) -> bool:
    """Show on top. Without focus by default; with focus, ask for it (Windows may still say no)."""
    try:
        u = _user32()
        u.ShowWindowAsync(hwnd, SW_SHOW if focus else SW_SHOWNOACTIVATE)
        u.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                       SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW | SWP_ASYNCWINDOWPOS | (0 if focus else SWP_NOACTIVATE))
        if focus:
            u.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def hide(hwnd: int) -> bool:
    try:
        _user32().ShowWindowAsync(hwnd, SW_HIDE)
        return True
    except Exception:
        return False


def is_foreground(hwnd: int) -> bool:
    try:
        return (_user32().GetForegroundWindow() or 0) == hwnd
    except Exception:
        return False


def input_idle_seconds() -> float | None:
    """Seconds since the last keyboard or mouse input, or None if unknown."""
    try:
        lii = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
        if not _user32().GetLastInputInfo(ctypes.byref(lii)):
            return None
        now = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF  # type: ignore[attr-defined]
        return ((now - lii.dwTime) & 0xFFFFFFFF) / 1000.0
    except Exception:
        return None
