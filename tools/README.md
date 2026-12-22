# Tools

Scripts that build or check the data files the applets ship with. Run them with Node from the repo root.

| Script | What it does |
|---|---|
| `chess/perft.js` | checks the chess engine's move generator against the standard move counts: `node tools/chess/perft.js plugin/app/web/applets/chess/chess.js` |
| `chess/build-puzzles.js` | checks the hand-written checkmate patterns and generates the rest, then writes `puzzles.js` (takes ~4 min): `node tools/chess/build-puzzles.js plugin/app/web/applets/chess/chess.js plugin/app/web/applets/chess/puzzles.js` |
| `sudoku-test.js` | generates puzzles of every size and level and checks each has one solution, solvable by logic, at the right difficulty: `node tools/sudoku-test.js plugin/app/web/applets/sudoku/sudoku.js` |
| `words/build-lists.js` | builds `words.js` for the word ladder from the ENABLE list (public domain; download `enable1.txt` from github.com/dolph/dictionary) and `words/common.txt` (our own everyday words): `node tools/words/build-lists.js enable1.txt tools/words/common.txt plugin/app/web/applets/words/words.js` |
| `codequiz/check.js` | runs every Code quiz question (needs node, python3, bash, git, sqlite3) and fails if any answer is wrong: `node tools/codequiz/check.js` (or `… check.js sql` for one pack) |

## Adding built-in flashcard decks (Anki)

Drop a text-only Anki deck in `tools/decks/` as `<id>.apkg` (e.g. `git-rescue.apkg`), optionally set its name, icon
and side labels in `tools/decks/decks.json`, then run `python3 tools/decks/build.py`. It becomes a Flashcards deck
everyone has (`plugin/app/web/applets/flashcards/decks/<id>.json`, listed in `index.json`). Run it again after
changing a deck; a test fails if you forget.

## Adding Code quiz questions

Packs live in `plugin/app/web/applets/codequiz/packs/`: one file per topic (`js.js`, `sql.js`…) or course (`course-*.js`).
A new file must also be added to `FILES` in the applet's `index.html`. Every question has a `level` (1 beginner, 2 intermediate,
3 advanced), a `prompt` and an `explain`, plus one of these shapes:

| type | fields | how it is checked |
|---|---|---|
| `output` | `code`, `choices`, `answer` (index) | the code is run; `choices[answer]` must be exactly what it prints (an error prints its type, e.g. `TypeError`) and no other choice may be |
| `bug` | `code`, `answer` (line number), `fixed` (the corrected line), `test` | `code` + `test` must fail; with line `answer` replaced by `fixed` it must pass |
| `fix` | `code`, `line`, `choices` (replacement lines), `answer`, `test` | `code` + `test` must fail; only `choices[answer]` in place of line `line` may pass |
| `pick` | `choices`, `answer` | conceptual, can't be run: reviewed by a person |

`test` is code that throws (JS), fails an `assert` (Python) or exits non-zero (bash). For SQL, `test` is the expected result,
rows joined by newlines and columns by `|`. A pack's `setup` runs first without being shown (the SQL tables, for example).
Run `node tools/codequiz/check.js` before you commit: it must say ALL OK.
