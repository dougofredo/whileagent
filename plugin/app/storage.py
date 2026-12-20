"""WhileAgent's saved data, in one SQLite file: ~/.whileagent/whileagent.db

  kv        what applets save (game progress, flashcards, notes): key "whileagent:<applet>:<name>" -> JSON text
  days      seconds spent waiting on agents, per day
  progress  what got done while waiting, per day / applet / unit ("12 cards", "3 sudokus")
  decks     flashcard decks you imported (from Anki): id -> the deck as JSON
  work      how long each agent worked, per day / agent / project (seconds)

SQLite comes with Python, so this adds nothing to install. Older versions kept the same data in
storage.json and stats.json; they are imported once and renamed *.imported (kept as a backup).
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS days (day TEXT PRIMARY KEY, waited INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS progress (day TEXT NOT NULL, applet TEXT NOT NULL, unit TEXT NOT NULL,
                                     count INTEGER NOT NULL, PRIMARY KEY (day, applet, unit));
CREATE TABLE IF NOT EXISTS work (day TEXT NOT NULL, agent TEXT NOT NULL, project TEXT NOT NULL,
                                 seconds REAL NOT NULL, PRIMARY KEY (day, agent, project));
CREATE TABLE IF NOT EXISTS decks (id TEXT PRIMARY KEY, name TEXT NOT NULL, count INTEGER NOT NULL,
                                  data TEXT NOT NULL, added REAL NOT NULL);
"""
VERSION = 3


class DB:
    """One shared connection, used by one thread at a time."""

    def __init__(self, home: Path, name: str = "whileagent.db"):
        self.home = home
        self.path = home / name
        self.lock = threading.RLock()
        home.mkdir(parents=True, exist_ok=True)
        try:
            self.conn = self._open()
        except sqlite3.DatabaseError:
            # a damaged file: put it aside (never delete someone's data) and start a fresh one
            self.path.rename(self.path.with_name(f"{name}.damaged-{int(time.time())}"))
            self.conn = self._open()
        self._import_old_files()

    def _open(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, check_same_thread=False, timeout=5)
        conn.execute("PRAGMA journal_mode=WAL")       # safe if the app is killed mid-write
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.executescript(SCHEMA)
        if conn.execute("PRAGMA user_version").fetchone()[0] < VERSION:
            conn.execute(f"PRAGMA user_version={VERSION}")
        conn.commit()
        return conn

    def _import_old_files(self):
        storage, stats = self.home / "storage.json", self.home / "stats.json"
        with self.lock, self.conn:
            if storage.exists():
                try:
                    data = json.loads(storage.read_text(encoding="utf-8"))
                    now = time.time()
                    self.conn.executemany(
                        "INSERT OR IGNORE INTO kv VALUES (?, ?, ?)",
                        [(k, v, now) for k, v in data.items() if isinstance(k, str) and isinstance(v, str)])
                except (OSError, ValueError, AttributeError):
                    pass
            if stats.exists():
                try:
                    days = json.loads(stats.read_text())
                    for day, d in days.items():
                        self.conn.execute("INSERT OR IGNORE INTO days VALUES (?, ?)", (day, int(d.get("waited", 0))))
                        for applet, units in (d.get("progress") or {}).items():
                            for unit, n in units.items():
                                self.conn.execute("INSERT OR IGNORE INTO progress VALUES (?, ?, ?, ?)", (day, applet, unit, int(n)))
                except (OSError, ValueError, AttributeError, TypeError):
                    pass
        for f in (storage, stats):          # only after the import committed
            if f.exists():
                try:
                    f.rename(f.with_name(f.name + ".imported"))
                except OSError:
                    pass


class Store:
    """What applets save. The page mirrors every "whileagent:*" key here, because the window's own
    browser storage is wiped whenever the app quits (pywebview runs it in private mode)."""

    MAX_VALUE = 500_000
    MAX_TOTAL = 50_000_000

    def __init__(self, db: DB):
        self.db = db

    def all(self) -> dict:
        with self.db.lock:
            return dict(self.db.conn.execute("SELECT key, value FROM kv"))

    def update(self, changes: dict) -> bool:
        """changes: {key: value-as-JSON-text, or None to delete}. Returns False if refused."""
        for k, v in changes.items():
            if not (isinstance(k, str) and k.startswith("whileagent:") and len(k) <= 200):
                return False
            if v is not None and not (isinstance(v, str) and len(v) <= self.MAX_VALUE):
                return False
        c = self.db.conn
        with self.db.lock:
            total = c.execute("SELECT COALESCE(SUM(LENGTH(key) + LENGTH(value)), 0) FROM kv").fetchone()[0]
            for k, v in changes.items():
                old = c.execute("SELECT LENGTH(value) FROM kv WHERE key = ?", (k,)).fetchone()
                total += (len(k) + len(v) if v is not None else 0) - ((len(k) + old[0]) if old else 0)
            if total > self.MAX_TOTAL:
                return False
            try:
                with c:
                    now = time.time()
                    for k, v in changes.items():
                        if v is None:
                            c.execute("DELETE FROM kv WHERE key = ?", (k,))
                        else:
                            c.execute("INSERT INTO kv VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated = excluded.updated", (k, v, now))
            except sqlite3.Error:
                return False
        return True


class Stats:
    """Daily "time reclaimed" numbers: time spent waiting, and what you did meanwhile."""

    def __init__(self, db: DB):
        self.db = db

    @staticmethod
    def _today() -> str:
        return time.strftime("%Y-%m-%d")

    def add_waited(self, seconds: float):
        if 0 < seconds < 24 * 3600:
            with self.db.lock, self.db.conn as c:
                c.execute("INSERT INTO days VALUES (?, ?) ON CONFLICT(day) DO UPDATE SET waited = waited + excluded.waited",
                          (self._today(), round(seconds)))

    def add_work(self, agent: str, project: str, start: float, end: float):
        """Credit an agent's working time to its project, split at midnight if it ran past it."""
        if not (0 < end - start < 24 * 3600):
            return
        agent, project = (agent or "agent")[:40], (project or "")[:120]
        with self.db.lock, self.db.conn as c:
            while start < end:
                day = time.strftime("%Y-%m-%d", time.localtime(start))
                lt = time.localtime(start)
                midnight = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday + 1, 0, 0, 0, 0, 0, -1))
                upto = min(end, midnight)
                c.execute("INSERT INTO work VALUES (?, ?, ?, ?) ON CONFLICT(day, agent, project) DO UPDATE SET seconds = seconds + excluded.seconds",
                          (day, agent, project, upto - start))
                start = upto

    def add_progress(self, applet: str, unit: str, count: int):
        with self.db.lock, self.db.conn as c:
            c.execute("INSERT INTO progress VALUES (?, ?, ?, ?) ON CONFLICT(day, applet, unit) DO UPDATE SET count = count + excluded.count",
                      (self._today(), applet, unit, count))

    def _summary(self, day: str) -> dict:
        with self.db.lock:
            c = self.db.conn
            w = c.execute("SELECT waited FROM days WHERE day = ?", (day,)).fetchone()
            totals = dict(c.execute("SELECT unit, SUM(count) FROM progress WHERE day = ? GROUP BY unit", (day,)))
            work = [{"agent": a, "project": p, "seconds": round(n)} for a, p, n in
                    c.execute("SELECT agent, project, seconds FROM work WHERE day = ? ORDER BY seconds DESC", (day,))]
        return {"waited": w[0] if w else 0, "progress": totals, "work": work}

    def today(self) -> dict:
        return self._summary(self._today())

    def week(self) -> list[dict]:
        """The last 7 days, oldest first: [{"date", "waited", "progress": {unit: n}}]."""
        out = []
        for back in range(6, -1, -1):
            day = time.strftime("%Y-%m-%d", time.localtime(time.time() - back * 86400))
            out.append({"date": day, **self._summary(day)})
        return out


class Decks:
    """Flashcard decks imported from Anki. Importing the same file again replaces it (same id, so progress stays)."""

    MAX_DECKS = 200

    def __init__(self, db: DB):
        self.db = db

    def list(self) -> list[dict]:
        with self.db.lock:
            rows = self.db.conn.execute("SELECT id, name, count FROM decks ORDER BY added").fetchall()
        return [{"id": i, "name": n, "count": c} for i, n, c in rows]

    def get(self, deck_id: str) -> str | None:
        with self.db.lock:
            row = self.db.conn.execute("SELECT data FROM decks WHERE id = ?", (deck_id,)).fetchone()
        return row[0] if row else None

    def add(self, deck_id: str, deck: dict) -> bool:
        with self.db.lock, self.db.conn as c:
            if c.execute("SELECT COUNT(*) FROM decks WHERE id != ?", (deck_id,)).fetchone()[0] >= self.MAX_DECKS:
                return False
            c.execute("INSERT INTO decks VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET name = excluded.name, "
                      "count = excluded.count, data = excluded.data",
                      (deck_id, deck["name"], len(deck["cards"]), json.dumps(deck, ensure_ascii=False), time.time()))
        return True

    def remove(self, deck_id: str) -> bool:
        with self.db.lock, self.db.conn as c:
            return c.execute("DELETE FROM decks WHERE id = ?", (deck_id,)).rowcount > 0
