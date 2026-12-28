// Merge: the rules. No page code here, so it can be tested with node (tests/merge_check.js).
//
// The grid is size × size numbers, index = row * size + col, 0 = empty. A move slides every tile as far as it goes;
// two equal tiles that meet become one with their sum (each tile merges at most once a move). Then a new 2 (or
// sometimes a 4) appears on an empty square. No move left: the game is over. Reaching the goal wins; you can go on.
(function (root) {
  'use strict';
  const GOALS = { 3: 128, 4: 2048 };
  const DIRS = ['left', 'right', 'up', 'down'];

  // The squares of row or column k, starting from the edge the tiles slide towards.
  function lane(n, dir, k) {
    return Array.from({ length: n }, (_, j) => {
      const at = dir === 'right' || dir === 'down' ? n - 1 - j : j;
      return dir === 'left' || dir === 'right' ? k * n + at : at * n + k;
    });
  }

  // Slide without adding a tile. steps: where each tile went ({ from, to }), merged: the squares where two met.
  function slide(grid, n, dir) {
    const out = new Array(n * n).fill(0), steps = [], merged = [];
    let gained = 0;
    for (let k = 0; k < n; k++) {
      const sq = lane(n, dir, k);
      let pos = 0, open = 0;                            // open: the last tile's value while it can still merge
      for (const from of sq) {
        const v = grid[from];
        if (!v) continue;
        if (v === open) {
          const to = sq[pos - 1];
          out[to] = v * 2; gained += v * 2; open = 0;
          steps.push({ from, to }); merged.push(to);
        } else {
          const to = sq[pos++];
          out[to] = v; open = v;
          steps.push({ from, to });
        }
      }
    }
    return { grid: out, steps, merged, gained, moved: steps.some((t) => t.from !== t.to) };
  }

  const canMove = (grid, n) => DIRS.some((d) => slide(grid, n, d).moved);

  // Put a 2 (or one time in ten a 4) on a random empty square; returns the square.
  function spawn(grid, rnd) {
    const empty = grid.flatMap((v, i) => (v ? [] : [i]));
    if (!empty.length) return -1;
    const i = empty[Math.floor(rnd() * empty.length)];
    grid[i] = rnd() < 0.1 ? 4 : 2;
    return i;
  }

  function create(n, rnd = Math.random) {
    const size = n === 3 ? 3 : 4, grid = new Array(size * size).fill(0);
    spawn(grid, rnd); spawn(grid, rnd);
    return { size, grid, score: 0, won: false, over: false, undo: null };
  }

  const snapshot = (s) => ({ grid: s.grid.slice(), score: s.score, won: s.won, over: s.over });

  // Play a direction. Returns what happened (for the animation), or null if nothing can move that way.
  function play(s, dir, rnd = Math.random) {
    if (s.over || !DIRS.includes(dir)) return null;
    const r = slide(s.grid, s.size, dir);
    if (!r.moved) return null;
    s.undo = snapshot(s);
    s.grid = r.grid;
    s.score += r.gained;
    const added = spawn(s.grid, rnd);
    const justWon = !s.won && Math.max(...s.grid) >= GOALS[s.size];
    if (justWon) s.won = true;
    s.over = !canMove(s.grid, s.size);
    return { steps: r.steps, merged: r.merged, gained: r.gained, added, justWon };
  }

  // Take back the last move (one step).
  function undo(s) {
    if (!s.undo) return false;
    Object.assign(s, s.undo, { undo: null });
    return true;
  }

  const api = { GOALS, DIRS, create, play, undo, slide, canMove, snapshot };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Merge = api;
})(this);
