// Tiny course: Regex in 10 steps. Format and checks: see tools/codequiz/check.js
(() => { const R = String.raw;
QUIZ.course({ id: 'regex-10', title: 'Regex in 10 steps', badge: '.*', level: 1, lang: 'js', blurb: 'From literal text to groups, in JavaScript.', steps: [
  { lesson: { title: 'Literals and the dot', body: 'Most characters match themselves: `/cat/` finds "cat" anywhere in the text.\n\nA `.` matches **any one character** (except a newline). To match a real dot, escape it: `\\.`' } },
  { q: { id: 'dot', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`console.log(/c.t/.test("cut"), /c\.t/.test("cut"));`,
    choices: ['true false', 'true true', 'false false', 'false true'], answer: 0,
    explain: '. accepts the u, but \\. only accepts a literal dot.' } },
  { lesson: { title: 'Character classes', body: '`[aeiou]` matches one of the listed characters, and `[^0-9]` matches anything except a digit.\n\nShortcuts: `\\d` digit, `\\w` word character (a letter, digit or _), `\\s` whitespace. Uppercase means "not": `\\D`, `\\W`, `\\S`.' } },
  { q: { id: 'class', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`console.log("r2-d2 c3po".replace(/\d/g, "_"));`,
    choices: ['r_-d_ c_po', 'r2-d2 c3po', '__-__ ____', 'r_d_c_po'], answer: 0,
    explain: '\\d matches each digit, and g replaces all of them.' } },
  { lesson: { title: 'Quantifiers', body: '`?` means 0 or 1, `*` means 0 or more, `+` means 1 or more, and `{2,4}` means between 2 and 4.\n\nThey apply to the item just before them: `colou?r` matches "color" and "colour".' } },
  { q: { id: 'quant', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`const re = /^go+gle$/;
console.log(re.test("ggle"), re.test("google"), re.test("gooooogle"));`,
    choices: ['false true true', 'true true true', 'false true false', 'false false true'], answer: 0,
    explain: 'o+ needs at least one o, so ggle fails.' } },
  { lesson: { title: 'Anchors', body: '`^` is the start of the text and `$` is the end. `/^\\d+$/` means "only digits, nothing else".\n\n`\\b` is a word boundary: `/\\bcat\\b/` finds "cat" but not "concat".' } },
  { q: { id: 'anchor', level: 1, type: 'fix', prompt: 'isZip should accept exactly 5 digits ("12345", not "123456" or "a12345"). Which line 2?',
    code: R`function isZip(s) {
  return /\d{5}/.test(s);
}`, line: 2,
    choices: [R`  return /^\d{5}$/.test(s);`, R`  return /^\d{5}/.test(s);`, R`  return /\d{5}$/.test(s);`, R`  return /\d{5,}/.test(s);`], answer: 0,
    test: 'if (!isZip("12345") || isZip("123456") || isZip("a12345")) throw new Error();',
    explain: 'Without both anchors, a regex is happy to match part of the text.' } },
  { lesson: { title: 'Groups and alternation', body: '`( )` groups part of a pattern and captures what it matched. `|` means or: `/(cat|dog)s?/`.\n\nWith `replace`, `$1` inserts group 1\'s text.' } },
  { q: { id: 'swap', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`console.log("2025-12-31".replace(/(\d+)-(\d+)-(\d+)/, "$3/$2/$1"));`,
    choices: ['31/12/2025', '2025/12/31', '$3/$2/$1', '12/31/2025'], answer: 0,
    explain: 'The three groups capture year, month and day, and the replacement reorders them.' } },
  { q: { id: 'alt', level: 1, type: 'output', prompt: 'Final check: what does this print?',
    code: R`const words = "cats dog birds dogs cat".split(" ");
console.log(words.filter((w) => /^(cat|dog)s$/.test(w)).join(","));`,
    choices: ['cats,dogs', 'cats,dog,dogs,cat', 'cats', 'cats,birds,dogs'], answer: 0,
    explain: 'The group allows cat or dog, and the s and $ demand a plural that ends right there.' } },
] });
})();
