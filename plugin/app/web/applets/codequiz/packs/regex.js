// Regex questions (JavaScript flavour). Format and checks: see tools/codequiz/check.js
(() => { const R = String.raw;
QUIZ.pack({ id: 'regex', title: 'Regex', badge: '.*', lang: 'js', questions: [
  // ---------------------------------------------------------------- beginner
  { id: 'dot', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`console.log("cat hat bat".match(/.at/g).length);`,
    choices: ['3', '1', '0', '9'], answer: 0,
    explain: '. matches any one character, and g finds every match, not just the first.' },
  { id: 'anchors', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`console.log(/^\d{3}$/.test("1234"));`,
    choices: ['false', 'true', '123', 'null'], answer: 0,
    explain: '^ and $ pin the match to the start and end of the text, so it must be exactly 3 digits.' },
  { id: 'replace-plus', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`console.log("a1b22c333".replace(/\d+/g, "#"));`,
    choices: ['a#b#c#', 'a#b##c###', 'a1b22c333', '#'], answer: 0,
    explain: '+ means "one or more", so each run of digits is replaced once.' },
  { id: 'word-boundary', level: 1, type: 'fix', prompt: 'hasCat should be true for "my cat" and "cat" but false for "concat". Which line 2?',
    code: R`function hasCat(s) {
  return /cat/.test(s);
}`, line: 2,
    choices: [R`  return /\bcat\b/.test(s);`, R`  return /^cat/.test(s);`, R`  return /cat$/.test(s);`, R`  return / cat /.test(s);`], answer: 0,
    test: 'if (!hasCat("my cat") || !hasCat("cat") || hasCat("concat")) throw new Error();',
    explain: '\\b is a word boundary: the edge between a word character and anything else (or the start or end of the text).' },
  { id: 'split', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`console.log("2024-06-01".split(/-/).map(Number).join("+"));`,
    choices: ['2024+6+1', '2024+06+01', '2031', '2024-06-01'], answer: 0,
    explain: 'split cuts at each match. Number("06") is 6, and join puts the + signs in.' },
  // ---------------------------------------------------------------- intermediate
  { id: 'greedy', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`console.log("<b>x</b>".match(/<.+>/)[0]);`,
    choices: ['<b>x</b>', '<b>', '</b>', 'b'], answer: 0,
    explain: '.+ is greedy: it grabs as much as it can, then backs off only far enough for > to match the last character.' },
  { id: 'lazy', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`console.log("<b>x</b>".match(/<.+?>/)[0]);`,
    choices: ['<b>', '<b>x</b>', '</b>', 'b>'], answer: 0,
    explain: '+? is lazy: it takes as little as possible, so the match stops at the first >.' },
  { id: 'groups', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`const m = "John Smith".match(/(\w+) (\w+)/);
console.log(m[2] + ", " + m[1]);`,
    choices: ['Smith, John', 'John, Smith', 'John Smith, John', 'undefined, John'], answer: 0,
    explain: 'm[0] is the whole match, and m[1], m[2] are the parenthesised groups in order.' },
  { id: 'escape-dot', level: 2, type: 'fix', prompt: 'isPng must accept "cat.png" and reject "catxpng". Which line 2?',
    code: R`function isPng(name) {
  return /.png$/.test(name);
}`, line: 2,
    choices: [R`  return /\.png$/.test(name);`, R`  return /png$/.test(name);`, R`  return /^.png$/.test(name);`, R`  return /[.png]$/.test(name);`], answer: 0,
    test: 'if (!isPng("cat.png") || isPng("catxpng")) throw new Error();',
    explain: 'An unescaped . matches any character. \\. matches only a literal dot. In a [class], [.png] means "one of . p n g".' },
  { id: 'named', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`const { y, m } = "2025-03".match(/(?<y>\d{4})-(?<m>\d\d)/).groups;
console.log(m + "/" + y);`,
    choices: ['03/2025', '2025/03', '3/2025', 'undefined/undefined'], answer: 0,
    explain: '(?<name>...) names a group, and the match puts its text in .groups.' },
  // ---------------------------------------------------------------- advanced
  { id: 'empty-match', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`console.log("aaa".replace(/a*/g, "-"));`,
    choices: ['--', '-', '---', '-a-a-a-'], answer: 0,
    explain: 'a* first matches "aaa". Then, at the end of the text, it also matches the empty string, which is a second match.' },
  { id: 'thousands', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`console.log("1234567".replace(/\B(?=(\d{3})+$)/g, ","));`,
    choices: ['1,234,567', '123,456,7', '1234,567', '1,2,3,4,5,6,7'], answer: 0,
    explain: '(?=...) is a lookahead: it checks what follows without consuming it. This matches positions followed by a multiple of 3 digits.' },
  { id: 'lastindex', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`const re = /a/g;
console.log(re.test("a"), re.test("a"));`,
    choices: ['true false', 'true true', 'false false', 'false true'], answer: 0,
    explain: 'A regex with g remembers lastIndex between calls. The second test starts at index 1 and fails. Don\'t reuse g regexes with test().' },
  { id: 'backref', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`console.log(/(\w)\1/.test("hello"), /(\w)\1/.test("help"));`,
    choices: ['true false', 'false false', 'true true', 'false true'], answer: 0,
    explain: '\\1 must match the same text group 1 matched, so (\\w)\\1 finds a doubled letter: the "ll" in hello.' },
  { id: 'flags', level: 3, type: 'fix', prompt: 'countTodos("TODO: a\\nnote\\ntodo: b") should be 2. Which line 2?',
    code: R`function countTodos(text) {
  return (text.match(/^todo:/g) || []).length;
}`, line: 2,
    choices: ['  return (text.match(/^todo:/gim) || []).length;', '  return (text.match(/^todo:/gi) || []).length;', '  return (text.match(/todo:/g) || []).length;', '  return (text.match(/^todo:/m) || []).length;'], answer: 0,
    test: 'if (countTodos("TODO: a\\nnote\\ntodo: b") !== 2) throw new Error();',
    explain: 'i ignores case, and m makes ^ match at the start of every line. Without g, match() returns only the first hit.' },
] });
})();
