"""Turn the Anki decks in this folder into Flashcards' built-in decks.

  1. Put a deck here as <id>.apkg (lowercase letters, digits and -, e.g. git-rescue.apkg).
  2. Optional: give it a nicer name, icon and side labels in decks.json (Anki's own name is used otherwise).
  3. Run:  python3 tools/decks/build.py

Each deck becomes plugin/app/web/applets/flashcards/decks/<id>.json and is added to that folder's index.json,
so everyone has it, no import needed. Running it again updates the decks (progress is kept: it's stored by deck id).
Text only for now: a deck with pictures or sounds is refused (import those in the app instead).
tests/test_whileagent.py checks the JSON files match the .apkg files.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / "plugin" / "app" / "web" / "applets" / "flashcards" / "decks"
sys.path.insert(0, str(ROOT / "plugin" / "app"))
from anki import AnkiError, convert  # noqa: E402

ID = re.compile(r"^[a-z][a-z0-9-]{1,40}$")


def build_one(apkg: Path, extra: dict) -> dict:
    """The built-in deck for one .apkg (raises AnkiError / ValueError with the reason)."""
    if not ID.match(apkg.stem):
        raise ValueError(f"rename it: lowercase letters, digits and - only (e.g. git-rescue.apkg)")
    deck = convert(apkg.read_bytes(), apkg.name)
    if any(k in c for c in deck["cards"] for k in ("qimg", "aimg", "qsnd", "asnd")):
        raise ValueError("it has pictures or sounds; built-in decks are text only for now")
    out = {"name": extra.get("name") or deck["name"], "icon": extra.get("icon") or "🗂️",
           "front": extra.get("front") or deck.get("front") or "Front", "back": extra.get("back") or deck.get("back") or "Back",
           "cards": [{"q": c["q"], "a": c["a"]} for c in deck["cards"]]}
    if not out["cards"]:
        raise ValueError("no cards with text on both sides")
    return out


def built() -> dict[str, dict]:
    """Every deck in this folder, converted: {id: deck}. Exits with a message if one can't be used."""
    extras = json.loads((HERE / "decks.json").read_text(encoding="utf-8")) if (HERE / "decks.json").exists() else {}
    decks, bad = {}, []
    for apkg in sorted(HERE.glob("*.apkg")):
        try:
            decks[apkg.stem] = build_one(apkg, extras.get(apkg.stem, {}))
        except (AnkiError, ValueError) as e:
            bad.append(f"✗ {apkg.name}: {e}")
    if bad:
        sys.exit("\n".join(bad))
    return decks


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    decks = built()
    index_file = OUT / "index.json"
    index = json.loads(index_file.read_text(encoding="utf-8"))
    for deck_id, deck in decks.items():
        (OUT / f"{deck_id}.json").write_text(json.dumps(deck, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if deck_id not in index:
            index.append(deck_id)
        print(f"✓ {deck_id}: {deck['name']} ({len(deck['cards'])} cards)")
    index_file.write_text(json.dumps(index) + "\n", encoding="utf-8")
    print(f"Built-in decks: {', '.join(index)}")


if __name__ == "__main__":
    main()
