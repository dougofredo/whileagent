// Checks the Codebreaker rules (apps/codebreaker/codebreaker.js). Run: node tests/codebreaker_check.js
'use strict';
const assert = require('assert');
const C = require('../apps/codebreaker/codebreaker.js');

// seeded random numbers, so a failure can be repeated
function rng(seed) { return () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648); }
const clue = (g, c) => { const { exact, near } = C.score(g, c); return [exact, near]; };

// clues, repeated colours included: each hidden colour is counted once
assert.deepStrictEqual(clue([0, 1, 2, 3], [0, 1, 2, 3]), [4, 0]);
assert.deepStrictEqual(clue([3, 2, 1, 0], [0, 1, 2, 3]), [0, 4]);
assert.deepStrictEqual(clue([0, 1, 2, 3], [0, 2, 4, 5]), [1, 1]);
assert.deepStrictEqual(clue([0, 0, 0, 0], [0, 1, 2, 3]), [1, 0]);
assert.deepStrictEqual(clue([0, 0, 1, 1], [1, 0, 0, 2]), [1, 2]);
assert.deepStrictEqual(clue([1, 1, 0, 2, 2], [2, 1, 1, 1, 2]), [2, 2]);
assert.deepStrictEqual(clue([4, 4, 5, 5], [0, 1, 2, 3]), [0, 0]);

// clues never depend on which row is the guess, and never add up to more than the row
const r0 = rng(3);
for (let i = 0; i < 5000; i++) {
  const mk = () => Array.from({ length: 5 }, () => Math.floor(r0() * 8)), a = mk(), b = mk();
  assert.deepStrictEqual(C.score(a, b), C.score(b, a));
  assert.ok(C.score(a, b).exact + C.score(a, b).near <= 5);
}

// codes follow the level's rules; incomplete guesses are refused and cost nothing
let repeats = 0;
for (let i = 1; i <= 300; i++) {
  const e = C.create('easy', rng(i)).code, h = C.create('hard', rng(i)).code;
  assert.ok(e.length === 4 && new Set(e).size === 4 && e.every((c) => c >= 0 && c < 6));
  assert.ok(h.length === 5 && h.every((c) => c >= 0 && c < 8));
  if (new Set(h).size < 5) repeats++;
}
assert.ok(repeats > 0, 'hard codes can repeat a colour');
const s = C.create('easy', rng(1));
for (const bad of [[0, 1, 2], [0, 1, 2, null], [0, 1, 2, 6], null]) assert.strictEqual(C.guess(s, bad), null);
assert.strictEqual(s.guesses.length, 0);

// ten wrong tries lose; the right one wins; nothing after the end
const wrong = s.code.slice().reverse();
for (let i = 0; i < 10; i++) { assert.strictEqual(s.over, false); C.guess(s, wrong); }
assert.ok(s.over && !s.won);
assert.strictEqual(C.guess(s, s.code), null);
const w = C.create('hard', rng(9));
C.guess(w, w.code);
assert.ok(w.over && w.won);

// a careful player (any row that fits every clue so far) nearly always gets there in ten
for (const level of ['easy', 'hard']) {
  const L = C.LEVELS[level], all = [];
  (function build(row) {
    if (row.length === L.size) { all.push(row); return; }
    for (let c = 0; c < L.colours; c++) if (L.repeats || !row.includes(c)) build([...row, c]);
  })([]);
  let won = 0, tries = 0;
  const games = 40;
  for (let i = 0; i < games; i++) {
    const r = rng(100 + i), g = C.create(level, r);
    let fits = all;
    while (!g.over) {
      const row = fits[Math.floor(r() * fits.length)], k = C.guess(g, row);
      fits = fits.filter((x) => { const t = C.score(row, x); return t.exact === k.exact && t.near === k.near; });
    }
    if (g.won) won++;
    tries += g.guesses.length;
  }
  console.log(`${level}: careful play solves ${won}/${games}, ${(tries / games).toFixed(1)} tries on average`);
  assert.ok(won >= games * 0.95);
}
console.log('codebreaker ok');
