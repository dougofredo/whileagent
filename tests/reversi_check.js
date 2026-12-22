// Checks the Reversi rules and computer player (apps/reversi/reversi.js). Run: node tests/reversi_check.js
'use strict';
const assert = require('assert');
const R = require('../apps/reversi/reversi.js');

// seeded random numbers, so a failure can be repeated
function rng(seed) { return () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648); }

// the opening: 4 discs, 4 legal moves for each side, each flipping exactly one disc
const s0 = R.create(1);
assert.deepStrictEqual(R.count(s0.board), [60, 2, 2]);
assert.deepStrictEqual(R.moves(s0.board, 1).sort((a, b) => a - b), [19, 26, 37, 44]);
assert.deepStrictEqual(R.moves(s0.board, 2).sort((a, b) => a - b), [20, 29, 34, 43]);
assert.strictEqual(R.play(s0, 0), false, 'a corner is not legal at the start');
assert.strictEqual(R.play(s0, 19), true);
assert.deepStrictEqual(s0.flipped, [27]);
assert.deepStrictEqual(R.count(s0.board), [59, 4, 1]);
assert.strictEqual(s0.turn, 2);

// flips in several directions at once, and never past an empty square or the board edge
const b = new Array(64).fill(0);
b[0] = 1; b[1] = 2; b[2] = 2;                 // row 0: 1 2 2 _   → playing 3 flips 1 and 2
b[11] = 2; b[19] = 1;                          // column 3: _ 2 1  → playing 3 also flips 11
b[7] = 2; b[8] = 1;                            // 7 and 8 are not in a line (edge wrap): nothing
assert.deepStrictEqual(R.flips(b, 3, 1).sort((a, b) => a - b), [1, 2, 11]);
assert.deepStrictEqual(R.flips(b, 6, 1), [], 'no wrapping around the edge');

// a pass: after your move the computer can't move, so you go again; then nobody can, so it's over
const p = R.create(1);
p.board.fill(0);
p.board[0] = 1; p.board[1] = 2;                // row 0: 1 2 _
p.board[40] = 1; p.board[41] = 2;              // row 5: 1 2 _
assert.ok(R.play(p, 2));
assert.strictEqual(p.turn, 1, 'computer has no move: still your turn');
assert.strictEqual(p.passed, 2);
assert.ok(R.play(p, 42));
assert.strictEqual(p.over, true);
assert.deepStrictEqual(R.count(p.board).slice(1), [6, 0]);

// full games: always legal, always ending with the board's count adding up
function game(l1, l2, seed, first) {
  const r = rng(seed), s = R.create(first);
  let moves = 0;
  while (!s.over) {
    const m = R.choose(s, s.turn === 1 ? l1 : l2, r);
    assert.ok(m >= 0, 'a player with a turn always has a move');
    assert.ok(R.play(s, m), 'the computer only plays legal moves');
    assert.ok(++moves <= 60);
  }
  const c = R.count(s.board);
  assert.ok(!R.moves(s.board, 1).length && !R.moves(s.board, 2).length, 'over means nobody can move');
  return c[1] - c[2];
}

const t = Date.now();
let hardWins = 0, easyWins = 0, games = 0;
for (let i = 0; i < 40; i++) {
  const d = game('hard', 'easy', 1000 + i, i % 2 ? 1 : 2);
  games++;
  if (d > 0) hardWins++; else if (d < 0) easyWins++;
}
console.log(`hard beat easy ${hardWins}/${games} (easy won ${easyWins}) in ${((Date.now() - t) / 1000).toFixed(1)} s`);
assert.ok(hardWins >= games * 0.8, 'hard should beat easy most of the time');

// the hard player's thinking time on a busy midgame board stays short
const mid = R.create(1), r = rng(7);
for (let i = 0; i < 20 && !mid.over; i++) R.play(mid, R.choose(mid, 'easy', r));
const t2 = Date.now();
R.choose(mid, 'hard', r);
const ms = Date.now() - t2;
console.log(`hard move in the midgame: ${ms} ms`);
assert.ok(ms < 1500, 'hard must answer quickly');
console.log('reversi ok');
