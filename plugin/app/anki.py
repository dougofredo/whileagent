"""Turn an Anki deck file (.apkg) into a WhileAgent flashcards deck:
  {name, icon, front, back, media?, cards: [{q, a, qimg?, aimg?, qsnd?, asnd?}]}

An .apkg is a zip holding the deck as a SQLite database, in one of three versions:
  collection.anki21b  newest (Anki 2.1.50+), compressed with zstd: needs the zstandard package
  collection.anki21   Anki 2.1
  collection.anki2    oldest; newer exports put a "please update Anki" stub here, so it's the last choice
plus its pictures and sounds as numbered files ("0", "1", …) and an index "media" of their real names:
  older decks: the index is JSON ({"0": "flag.png"}) and the files are stored as is
  newer decks: the index is a small binary (protobuf) list, and the index and every file are zstd-compressed

Each note becomes one card: its first field is the question, its second (or next non-empty) field the answer.
Cloze notes ("{{c1::Paris}} is the capital") become "[…] is the capital" -> "Paris is the capital".
Pictures (<img src>) and sounds ([sound:x.mp3]) the cards use are copied into a folder under made-up names
(a hash of the original name plus an allowed extension: nothing in the deck decides where a file goes).
The deck's own HTML is never shown: cards keep plain text plus lists of their pictures and sounds.
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import re
import sqlite3
import tempfile
import urllib.parse
import zipfile
from collections import Counter
from pathlib import Path

MAX_DB = 512 * 1024 * 1024        # biggest unpacked collection we'll read
MAX_FILE = 30 * 1024 * 1024       # biggest single picture or sound
MAX_MEDIA = 1024 * 1024 * 1024    # all pictures and sounds of one deck
MAX_CARDS = 20_000
MAX_TEXT = 600
IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp"}
SOUNDS = {".mp3", ".m4a", ".aac", ".wav", ".ogg", ".oga", ".opus", ".flac", ".webm", ".mp4"}


class AnkiError(Exception):
    """A message that can be shown to the person as is."""


def _zstd():
    try:
        import zstandard
    except ImportError:
        raise AnkiError("This deck uses Anki's newest format, which needs the zstandard package: reinstall WhileAgent to get it.")
    return zstandard


def _unzstd(raw: bytes, limit: int) -> bytes:
    z = _zstd()
    try:
        return z.ZstdDecompressor().stream_reader(io.BytesIO(raw)).read(limit + 1)
    except z.ZstdError:
        raise AnkiError("That deck file looks damaged.")


# ---------------------------------------------------------------- text and media references

IMG = re.compile(r"""<img\b[^>]*?\bsrc\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.I)
SOUND = re.compile(r"\[sound:([^\]]+)\]")


def text_of(field: str) -> str:
    s = re.sub(r"(?is)<(style|script)\b.*?</\1>", "", field)
    s = re.sub(r"(?i)<br\s*/?>|</(div|p|li|h\d|tr)>", "\n", s)
    s = re.sub(r"(?s)<[^>]*>", "", s)
    s = SOUND.sub("", s)
    s = html.unescape(s).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in s.split("\n")]
    s = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return s if len(s) <= MAX_TEXT else s[: MAX_TEXT - 1].rstrip() + "…"


def refs_of(field: str) -> tuple[list[str], list[str]]:
    """The picture and sound file names a field uses, in order."""
    imgs = [html.unescape(next(g for g in m.groups() if g is not None)) for m in IMG.finditer(field)]
    sounds = [html.unescape(m.group(1)).strip() for m in SOUND.finditer(field)]
    return [i for i in imgs if i and not re.match(r"(?i)(https?|data|file):", i)], sounds


CLOZE = re.compile(r"\{\{c\d+::(.*?)(?:::(.*?))?\}\}", re.S)


def card_of(fields: list[str]) -> dict | None:
    """One card: text plus the picture/sound names of each side (not yet checked against the deck's files)."""
    if fields and CLOZE.search(fields[0]):
        qf = CLOZE.sub(lambda m: f"[{m.group(2) or '…'}]", fields[0])
        af = CLOZE.sub(lambda m: m.group(1), fields[0]) + ("<br><br>" + fields[1] if len(fields) > 1 else "")
    else:
        qf = fields[0] if fields else ""
        af = next((f for f in fields[1:] if text_of(f) or any(refs_of(f))), "")
    (qi, qs), (ai, as_) = refs_of(qf), refs_of(af)
    return {"q": text_of(qf), "a": text_of(af), "qimg": qi, "qsnd": qs, "aimg": ai, "asnd": as_}


# ---------------------------------------------------------------- the zip

def _collection(z: zipfile.ZipFile) -> bytes:
    names = set(z.namelist())
    for name in ("collection.anki21b", "collection.anki21", "collection.anki2"):
        if name not in names:
            continue
        if z.getinfo(name).file_size > MAX_DB:
            raise AnkiError("That deck is too big to import.")
        raw = z.read(name)
        return _unzstd(raw, MAX_DB) if name.endswith("b") else raw
    if any(n.endswith(".colpkg") or n == "collection.colpkg" for n in names):
        raise AnkiError("That's a whole Anki collection backup (.colpkg). Export a single deck (.apkg) instead.")
    raise AnkiError("No deck found in that file.")


def _varint(b: bytes, i: int) -> tuple[int, int]:
    n = shift = 0
    while True:
        c = b[i]; i += 1
        n |= (c & 0x7F) << shift
        if c < 0x80:
            return n, i
        shift += 7


def _proto(b: bytes):
    """Fields of one protobuf message: (field number, value) with value an int or bytes."""
    i = 0
    while i < len(b):
        key, i = _varint(b, i)
        kind = key & 7
        if kind == 0:
            v, i = _varint(b, i)
        elif kind == 2:
            n, i = _varint(b, i)
            v, i = b[i:i + n], i + n
        elif kind == 5:
            v, i = b[i:i + 4], i + 4
        elif kind == 1:
            v, i = b[i:i + 8], i + 8
        else:
            raise ValueError("unsupported protobuf field")
        yield key >> 3, v


def _media_index(z: zipfile.ZipFile) -> tuple[dict[str, str], bool]:
    """{real file name: name inside the zip}, and whether the files are zstd-compressed."""
    if "media" not in z.namelist():
        return {}, False
    raw = z.read("media")
    try:
        index = json.loads(raw.decode("utf-8") or "{}")
        return {str(real): str(num) for num, real in index.items()}, False
    except (UnicodeDecodeError, ValueError, AttributeError):
        pass
    try:
        out = {}
        # MediaEntries { repeated MediaEntry entries = 1 }; MediaEntry { name = 1, size = 2, sha1 = 3, legacy_zip_filename = 255 }
        for pos, (num, entry) in enumerate(f for f in _proto(_unzstd(raw, 64 * 1024 * 1024)) if f[0] == 1):
            fields = dict(_proto(entry))
            name = fields.get(1, b"").decode("utf-8", "replace")
            if name:
                out[name] = str(fields.get(255, pos))
        return out, True
    except (ValueError, IndexError):
        return {}, False


def stored_name(name: str) -> str | None:
    ext = Path(name).suffix.lower()
    if ext not in IMAGES | SOUNDS:
        return None
    return hashlib.sha1(name.encode("utf-8")).hexdigest()[:16] + ext


# ---------------------------------------------------------------- the collection database

def _read(db: sqlite3.Connection) -> tuple[list[tuple[int, list[str]]], dict[int, list[str]], list[str]]:
    """notes as (notetype id, fields); field names per notetype; deck names."""
    notes = [(mid, flds.split("\x1f")) for mid, flds in db.execute("SELECT mid, flds FROM notes ORDER BY id")]
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    names: dict[int, list[str]] = {}
    decks: list[str] = []
    if "fields" in tables:                                   # newer layout: one row per field / deck
        for ntid, name in db.execute("SELECT ntid, name FROM fields ORDER BY ntid, ord"):
            names.setdefault(ntid, []).append(name)
    if "decks" in tables:
        decks = [n.replace("\x1f", "::") for (n,) in db.execute("SELECT name FROM decks")]
    if not names or not decks:                               # older layout: JSON in the col table
        try:
            models, deck_json = db.execute("SELECT models, decks FROM col").fetchone()
            if not names:
                for mid, m in (json.loads(models or "{}") or {}).items():
                    names[int(mid)] = [f.get("name", "") for f in sorted(m.get("flds", []), key=lambda f: f.get("ord", 0))]
            if not decks:
                decks = [d.get("name", "") for d in (json.loads(deck_json or "{}") or {}).values()]
        except (sqlite3.Error, TypeError, ValueError, AttributeError):
            pass
    return notes, names, decks


def _open_notes(raw: bytes):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "collection.db"
        path.write_bytes(raw)
        try:
            db = sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)
            # Anki's own case-insensitive sort order, used by its tables' indexes
            db.create_collation("unicase", lambda x, y: (x.casefold() > y.casefold()) - (x.casefold() < y.casefold()))
            try:
                return _read(db)
            finally:
                db.close()
        except sqlite3.Error:
            raise AnkiError("That deck file looks damaged.")


# ---------------------------------------------------------------- putting it together

def convert(data: bytes, filename: str = "", media_dir: Path | None = None) -> dict:
    """The deck as a dict. With media_dir, the pictures and sounds its cards use are written there."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise AnkiError("That isn't an Anki deck file (.apkg).")
    notes, names, decks = _open_notes(_collection(z))
    index, compressed = _media_index(z) if media_dir else ({}, False)
    zip_names = set(z.namelist())
    written: dict[str, str | None] = {}            # real name -> stored name (None: missing, refused or too big)
    stats = {"total": 0, "missing": 0}

    def media(name: str) -> str | None:
        if name in written:
            return written[name]
        written[name] = None
        member = index.get(name) or index.get(urllib.parse.unquote(name))
        stored = stored_name(name)
        if not (member and stored and member in zip_names):
            stats["missing"] += 1
            return None
        info = z.getinfo(member)
        if (not compressed and info.file_size > MAX_FILE) or stats["total"] + min(info.file_size, MAX_FILE) > MAX_MEDIA:
            stats["missing"] += 1
            return None
        blob = z.read(member)
        if compressed:
            blob = _unzstd(blob, MAX_FILE)
        if len(blob) > MAX_FILE:
            stats["missing"] += 1
            return None
        media_dir.mkdir(parents=True, exist_ok=True)
        (media_dir / stored).write_bytes(blob)
        stats["total"] += len(blob)
        written[name] = stored
        return stored

    cards, skipped = [], 0
    for _, fields in notes:
        c = card_of(fields)
        for key in ("qimg", "qsnd", "aimg", "asnd"):
            want = IMAGES if key.endswith("img") else SOUNDS
            files = [f for f in (media(n) for n in c[key]) if f and Path(f).suffix in want] if media_dir else []
            if files:
                c[key] = files
            else:
                del c[key]
        has_q = c["q"] or c.get("qimg") or c.get("qsnd")
        has_a = c["a"] or c.get("aimg") or c.get("asnd")
        if has_q and has_a and len(cards) < MAX_CARDS:
            cards.append(c)
        else:
            skipped += 1
    if not cards:
        if any("update to the latest" in " ".join(f).lower() for _, f in notes):
            raise AnkiError("This deck was exported for new Anki versions only, and the file has no readable copy.")
        raise AnkiError("No usable cards found in that deck.")
    top = Counter(mid for mid, _ in notes).most_common(1)[0][0]
    labels = names.get(top) or []
    real = [d for d in decks if d and d != "Default"]
    name = min(real, key=lambda d: d.count("::")).split("::")[-1] if real else Path(filename).stem or "Anki deck"
    return {
        "name": name.strip()[:60] or "Anki deck",
        "icon": "📥",
        "front": (labels[0] if labels else "Front")[:30],
        "back": (labels[1] if len(labels) > 1 else "Back")[:30],
        "cards": cards,
        "source": "anki",
        "skipped": skipped,
        "media_files": sum(1 for v in written.values() if v),
        "media_missing": stats["missing"],
        "media_bytes": stats["total"],
    }
