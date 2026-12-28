// Checks the Four in a row rules and computer player (apps/four/four.js). Run: node tests/four_check.js
'use strict';
const assert = require('assert');
const F = require('../apps/four/four.js');

// seeded random numbers, so a failure can be repeated
function rng(seed) { return () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648); }
const board = (...rows) => rows.join('').split('').map(Number);
const run = (cols, first = 1) => { const s = F.create(first); for (const c of cols) assert.ok(F.play(s, c)); return s; };

// discs fall to the bottom, stack up, and a full column refuses more
const s = run([3, 3, 3, 3, 3, 3]);
assert.deepStrictEqual([38, 31, 24, 17, 10, 3].map((i) => s.board[i]), [1, 2, 1, 2, 1, 2]);
assert.strictEqual(F.play(s, 3), false);
assert.strictEqual(F.play(s, 7), false);
assert.strictEqual(F.play(s, -1), false);
assert.strictEqual(s.turn, 1, 'a refused move does not use up the turn');

// wins in all four directions, with the right squares; nothing after the end
const wins = {
  across: [[0, 0, 1, 1, 2, 2, 3], [35, 36, 37, 38]],
  up: [[0, 1, 0, 1, 0, 1, 0], [14, 21, 28, 35]],
  rising: [[0, 1, 1, 2, 2, 3, 2, 3, 3, 6, 3], [17, 23, 29, 35]],
  falling: [[6, 5, 5, 4, 4, 3, 4, 3, 3, 0, 3], [17, 25, 33, 41]],
};
for (const [name, [cols, line]] of Object.entries(wins)) {
  const g = run(cols);
  assert.ok(g.over && g.winner === 1, name);
  assert.deepStrictEqual(g.line.slice().sort((a, b) => a - b), line, name);
  assert.strictEqual(F.play(g, 5), false, 'the game is over');
}
// three at the end of one row and one at the start of the next are not a line
const wrap = new Array(42).fill(0);
[32, 33, 34, 35].forEach((i) => { wrap[i] = 1; });
assert.deepStrictEqual(F.winAt(wrap, 35), [], 'no wrapping around the edge');

// hard takes a win, and blocks one, whatever the random numbers
for (let seed = 1; seed <= 10; seed++) {
  const base = ['0000000', '0000000', '0000000', '0000000'];
  const win = { ...F.create(2), board: board(...base, '1100000', '1112220') };
  assert.ok([3, 6].includes(F.choose(win, 'hard', rng(seed))) && F.play(win, F.choose(win, 'hard', rng(seed))));
  assert.strictEqual(win.winner, 2, 'takes the win');
  const block = { ...F.create(2), board: board(...base, '2200000', '1110000') };
  assert.strictEqual(F.choose(block, 'hard', rng(seed)), 3, 'blocks');
}

// full games: always legal, always ending; hard beats easy; no slow moves
let slowest = 0;
function game(l1, l2, seed, first) {
  const r = rng(seed), g = F.create(first);
  let n = 0;
  while (!g.over) {
    const t = Date.now(), before = g.board.slice(), c = F.choose(g, g.turn === 1 ? l1 : l2, r);
    slowest = Math.max(slowest, Date.now() - t);
    assert.deepStrictEqual(g.board, before, 'thinking leaves the board alone');
    assert.ok(F.play(g, c), 'the computer only plays legal moves');
    assert.ok(++n <= 42);
  }
  return g.winner;
}
let won = 0, lost = 0;
const games = 30;
for (let i = 0; i < games; i++) { const w = game('hard', 'easy', 500 + i, 1 + (i % 2)); if (w === 1) won++; else if (w === 2) lost++; }
console.log(`hard beat easy ${won}/${games} (easy won ${lost}); slowest move ${slowest} ms`);
assert.ok(won >= games * 0.8, 'hard should beat easy most of the time');
assert.ok(slowest < 1500, 'hard must answer quickly');
console.log('four ok');
