// Checks the Dots and Boxes rules and computer player: node tests/dots_check.js (exit code 1 on failure).
'use strict';
const assert = require('assert');
const path = require('path');
const Dots = require(path.join(__dirname, '..', 'plugin', 'app', 'web', 'applets', 'dots', 'dots.js'));

let seed = 12345;                                   // repeatable "random"
const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648);

// Geometry: every box has 4 distinct lines; inner lines border 2 boxes, edge lines 1.
for (const n of [3, 4, 5]) {
  const g = Dots.geo(n);
  assert.strictEqual(g.E, 2 * n * (n + 1));
  g.boxLines.forEach((ls) => assert.strictEqual(new Set(ls).size, 4));
  const counts = g.lineBoxes.map((b) => b.length);
  assert.strictEqual(counts.filter((c) => c === 1).length, 4 * n, `n=${n}: outer lines`);
}

// A box is claimed by the player who draws its 4th side, and that player plays again.
{
  const s = Dots.create(3, 1);
  const g = Dots.geo(3);
  const [a, b, c, d] = g.boxLines[0];
  Dots.play(s, a); Dots.play(s, b); Dots.play(s, c);         // players 1, 2, 1
  assert.strictEqual(s.turn, 2);
  assert.strictEqual(Dots.play(s, d), 1);
  assert.strictEqual(s.boxes[0], 2);
  assert.strictEqual(s.turn, 2, 'claiming a box keeps the turn');
  assert.strictEqual(Dots.play(s, d), -1, 'a line can only be drawn once');
}

// Full games: always end, scores add up, every line drawn.
function game(n, level1, level2, first) {
  const s = Dots.create(n, first);
  let moves = 0;
  while (!Dots.isOver(s)) {
    const e = Dots.choose(s, s.turn === 1 ? level1 : level2, rnd);
    assert.ok(Dots.play(s, e) >= 0, 'the computer chose a free line');
    assert.ok(++moves <= Dots.geo(n).E);
  }
  assert.strictEqual(s.score[1] + s.score[2], n * n);
  assert.ok(s.lines.every(Boolean));
  return s.score[2] - s.score[1];                  // > 0: player 2 won
}
for (const n of [3, 4, 5]) {
  let hardWins = 0, easyWins = 0;
  const N = 300;
  for (let i = 0; i < N; i++) {
    const d = game(n, 'easy', 'hard', 1 + (i % 2));
    if (d > 0) hardWins++; else if (d < 0) easyWins++;
  }
  console.log(`${n}×${n}: hard beat easy ${hardWins}/${N} (easy won ${easyWins})`);
  assert.ok(hardWins > N * 0.7, `hard should usually beat easy on ${n}×${n}`);
}
console.log('dots ok');
