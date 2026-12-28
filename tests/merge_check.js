// Checks the Merge rules (apps/merge/merge.js). Run: node tests/merge_check.js
'use strict';
const assert = require('assert');
const M = require('../apps/merge/merge.js');

// seeded random numbers, so a failure can be repeated
function rng(seed) { return () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648); }
const row = (r, dir) => M.slide([...r, ...new Array(12).fill(0)], 4, dir).grid.slice(0, 4);

// sliding and merging: each tile merges once, the pair nearest the edge first
assert.deepStrictEqual(row([0, 2, 0, 2], 'left'), [4, 0, 0, 0]);
assert.deepStrictEqual(row([2, 2, 2, 2], 'left'), [4, 4, 0, 0]);
assert.deepStrictEqual(row([2, 2, 2, 0], 'left'), [4, 2, 0, 0]);
assert.deepStrictEqual(row([2, 2, 2, 0], 'right'), [0, 0, 2, 4]);
assert.deepStrictEqual(row([4, 2, 2, 0], 'left'), [4, 4, 0, 0], 'a merged tile does not merge again');
assert.deepStrictEqual(row([2, 4, 2, 0], 'left'), [2, 4, 2, 0]);
const col = M.slide([2, 0, 0, 2, 0, 0, 4, 0, 0], 3, 'down');
assert.deepStrictEqual(col.grid, [0, 0, 0, 4, 0, 0, 4, 0, 0]);
assert.deepStrictEqual([col.gained, col.merged], [4, [3]]);
assert.deepStrictEqual(M.slide([2, 0, 0, 2, 0, 0, 4, 0, 0], 3, 'up').grid, [4, 0, 0, 4, 0, 0, 0, 0, 0]);

// a move that changes nothing is refused and adds no tile
const still = { ...M.create(3), grid: [2, 0, 0, 4, 0, 0, 0, 0, 0] };
assert.strictEqual(M.play(still, 'left', rng(1)), null);
assert.deepStrictEqual(still.grid, [2, 0, 0, 4, 0, 0, 0, 0, 0]);

// reaching the goal wins once, the game goes on, and undo takes the move back
const goal = { ...M.create(3), grid: [64, 64, 0, 0, 0, 0, 0, 0, 0] };
assert.strictEqual(M.play(goal, 'left', rng(2)).justWon, true);
assert.ok(goal.won && !goal.over && goal.score === 128);
assert.ok(M.undo(goal));
assert.deepStrictEqual([goal.grid, goal.score, goal.won], [[64, 64, 0, 0, 0, 0, 0, 0, 0], 0, false]);
assert.strictEqual(M.undo(goal), false, 'one step back only');

// a full grid is over only when no two neighbours match
assert.strictEqual(M.canMove([2, 4, 2, 4, 2, 4, 2, 4, 2], 3), false);
assert.strictEqual(M.canMove([2, 4, 2, 4, 2, 4, 2, 4, 4], 3), true);

// full random games: tiles never appear or vanish except the new one, and every game ends
for (const n of [3, 4]) for (let g = 0; g < 200; g++) {
  const r = rng(g + 1), s = M.create(n, r);
  assert.strictEqual(s.grid.filter(Boolean).length, 2);
  let k = 0;
  while (!s.over) {
    const sum = s.grid.reduce((a, b) => a + b, 0), had = s.grid.filter(Boolean).length;
    const res = M.play(s, M.DIRS[Math.floor(r() * 4)], r);
    if (!res) continue;
    assert.strictEqual(res.steps.length, had, 'every tile is accounted for');
    assert.strictEqual(s.grid.reduce((a, b) => a + b, 0), sum + s.grid[res.added]);
    assert.ok(++k < 5000);
  }
  assert.strictEqual(M.canMove(s.grid, n), false);
}
console.log('merge ok');
