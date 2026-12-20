// Sudoku engine: grid sizes 4 (2×2 boxes), 6 (2×3 boxes) and 9 (3×3 boxes).
// Puzzles are generated here and accepted only if they have exactly one solution AND can be solved
// by logic alone with the techniques allowed for their level (never by guessing).
// A grid is a flat array, 0 = empty. Candidates are bitmasks (bit v set = value v possible).
(function (root) {
  'use strict';
  const BOX = { 4: [2, 2], 6: [2, 3], 9: [3, 3] };       // box rows × box cols
  const geo = {};

  function geometry(n) {
    if (geo[n]) return geo[n];
    const [br, bc] = BOX[n];
    const units = [];
    for (let r = 0; r < n; r++) units.push([...Array(n)].map((_, c) => r * n + c));          // rows
    for (let c = 0; c < n; c++) units.push([...Array(n)].map((_, r) => r * n + c));          // columns
    for (let r0 = 0; r0 < n; r0 += br) for (let c0 = 0; c0 < n; c0 += bc) {                  // boxes
      const u = [];
      for (let r = 0; r < br; r++) for (let c = 0; c < bc; c++) u.push((r0 + r) * n + c0 + c);
      units.push(u);
    }
    const peers = [...Array(n * n)].map((_, i) => {
      const s = new Set();
      for (const u of units) if (u.includes(i)) u.forEach((j) => j !== i && s.add(j));
      return [...s];
    });
    const unitsOf = [...Array(n * n)].map((_, i) => units.filter((u) => u.includes(i)));
    const boxOf = (i) => Math.floor(Math.floor(i / n) / br) * (n / bc) + Math.floor((i % n) / bc);
    return (geo[n] = { n, br, bc, units, peers, unitsOf, boxOf, all: ((1 << (n + 1)) - 2) });
  }

  const bits = (m) => { let c = 0; while (m) { m &= m - 1; c++; } return c; };
  const values = (m) => { const out = []; for (let v = 1; m >> v; v++) if (m & (1 << v)) out.push(v); return out; };

  function shuffle(a, rnd) {
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  }

  // Count solutions (stops at `limit`). Plain backtracking on the most constrained cell.
  function countSolutions(grid, n, limit = 2) {
    const G = geometry(n), g = grid.slice();
    let count = 0;
    (function search() {
      if (count >= limit) return;
      let best = -1, bestMask = 0, bestBits = 99;
      for (let i = 0; i < n * n; i++) {
        if (g[i]) continue;
        let used = 0;
        for (const p of G.peers[i]) if (g[p]) used |= 1 << g[p];
        const mask = G.all & ~used, b = bits(mask);
        if (b === 0) return;                       // dead end
        if (b < bestBits) { best = i; bestMask = mask; bestBits = b; if (b === 1) break; }
      }
      if (best < 0) { count++; return; }
      for (const v of values(bestMask)) { g[best] = v; search(); g[best] = 0; if (count >= limit) return; }
    })();
    return count;
  }

  function fullGrid(n, rnd) {
    const G = geometry(n), g = Array(n * n).fill(0);
    (function fill(i) {
      if (i === n * n) return true;
      let used = 0;
      for (const p of G.peers[i]) if (g[p]) used |= 1 << g[p];
      for (const v of shuffle(values(G.all & ~used), rnd)) { g[i] = v; if (fill(i + 1)) return true; }
      g[i] = 0;
      return false;
    })(0);
    return g;
  }

  // ---------------------------------------------------------------- logical solver
  // Techniques, easiest first. Returns { solved, grid, used: Set of technique names }.
  const TECHNIQUES = ['single', 'hidden', 'pointing', 'pair', 'hiddenpair'];
  function logicSolve(puzzle, n, allowed) {
    const G = geometry(n), g = puzzle.slice(), cand = Array(n * n).fill(0);
    const used = new Set();
    for (let i = 0; i < n * n; i++) if (!g[i]) {
      let u = 0; for (const p of G.peers[i]) if (g[p]) u |= 1 << g[p];
      cand[i] = G.all & ~u;
    }
    const place = (i, v) => { g[i] = v; cand[i] = 0; for (const p of G.peers[i]) cand[p] &= ~(1 << v); };
    for (;;) {
      if (g.every((v) => v)) return { solved: true, grid: g, used };
      if (cand.some((m, i) => !g[i] && !m)) return { solved: false, grid: g, used };   // contradiction
      let progress = false;
      // naked single: a cell with one candidate
      if (allowed.has('single')) for (let i = 0; i < n * n; i++) if (!g[i] && bits(cand[i]) === 1) { place(i, values(cand[i])[0]); used.add('single'); progress = true; }
      if (progress) continue;
      // hidden single: a value that fits only one cell of a unit
      if (allowed.has('hidden')) for (const u of G.units) for (let v = 1; v <= n; v++) {
        const spots = u.filter((i) => !g[i] && cand[i] & (1 << v));
        if (spots.length === 1 && !u.some((i) => g[i] === v)) { place(spots[0], v); used.add('hidden'); progress = true; }
      }
      if (progress) continue;
      // pointing / box-line: inside a box a value sits on one row/col only -> remove it elsewhere on that line (and back)
      if (allowed.has('pointing')) {
        const rows = G.units.slice(0, n), cols = G.units.slice(n, 2 * n), boxes = G.units.slice(2 * n);
        for (const box of boxes) for (let v = 1; v <= n; v++) {
          const spots = box.filter((i) => !g[i] && cand[i] & (1 << v));
          if (spots.length < 2) continue;
          for (const lines of [rows, cols]) {
            const line = lines.find((l) => spots.every((i) => l.includes(i)));
            if (!line) continue;
            for (const i of line) if (!box.includes(i) && !g[i] && cand[i] & (1 << v)) { cand[i] &= ~(1 << v); used.add('pointing'); progress = true; }
          }
        }
        for (const lines of [rows, cols]) for (const line of lines) for (let v = 1; v <= n; v++) {
          const spots = line.filter((i) => !g[i] && cand[i] & (1 << v));
          if (spots.length < 2) continue;
          const box = boxes.find((b) => spots.every((i) => b.includes(i)));
          if (!box) continue;
          for (const i of box) if (!line.includes(i) && !g[i] && cand[i] & (1 << v)) { cand[i] &= ~(1 << v); used.add('pointing'); progress = true; }
        }
      }
      if (progress) continue;
      // naked pair: two cells of a unit with the same two candidates -> remove them from the rest
      if (allowed.has('pair')) for (const u of G.units) {
        const two = u.filter((i) => !g[i] && bits(cand[i]) === 2);
        for (let a = 0; a < two.length; a++) for (let b = a + 1; b < two.length; b++) {
          if (cand[two[a]] !== cand[two[b]]) continue;
          const m = cand[two[a]];
          for (const i of u) if (i !== two[a] && i !== two[b] && !g[i] && cand[i] & m) { cand[i] &= ~m; used.add('pair'); progress = true; }
        }
      }
      if (progress) continue;
      // hidden pair: two values that fit only the same two cells of a unit -> those cells hold only them
      if (allowed.has('hiddenpair')) for (const u of G.units) {
        const where = {};
        for (let v = 1; v <= n; v++) { const s = u.filter((i) => !g[i] && cand[i] & (1 << v)); if (s.length === 2) where[v] = s; }
        const vs = Object.keys(where).map(Number);
        for (let a = 0; a < vs.length; a++) for (let b = a + 1; b < vs.length; b++) {
          const A = where[vs[a]], B = where[vs[b]];
          if (A[0] !== B[0] || A[1] !== B[1]) continue;
          const m = (1 << vs[a]) | (1 << vs[b]);
          for (const i of A) if (cand[i] & ~m) { cand[i] &= m; used.add('hiddenpair'); progress = true; }
        }
      }
      if (!progress) return { solved: false, grid: g, used };
    }
  }

  // ---------------------------------------------------------------- generator
  const LEVELS = {
    easy:   { techniques: ['single', 'hidden'], minClues: { 4: 6, 6: 14, 9: 34 } },
    medium: { techniques: ['single', 'hidden', 'pointing', 'pair'], minClues: { 4: 5, 6: 12, 9: 28 } },
    hard:   { techniques: TECHNIQUES, minClues: { 4: 4, 6: 10, 9: 23 } },
  };

  function carve(n, level, rnd) {
    const L = LEVELS[level], allowed = new Set(L.techniques);
    const solution = fullGrid(n, rnd);
    const puzzle = solution.slice();
    let clues = n * n;
    for (const i of shuffle([...Array(n * n).keys()], rnd)) {
      if (clues <= L.minClues[n]) break;
      const keep = puzzle[i];
      puzzle[i] = 0;
      if (countSolutions(puzzle, n, 2) === 1 && logicSolve(puzzle, n, allowed).solved) clues--;
      else puzzle[i] = keep;
    }
    return { n, level, puzzle, solution, clues };
  }

  // A puzzle for this size and level. Medium and hard must really need their techniques
  // (not just have fewer clues), so we carve until one does; mini grids are always easy.
  function generate(n, level = 'easy', rnd = Math.random, maxTries = 400) {
    if (n === 4) level = 'easy';
    let best = null;
    for (let t = 0; t < maxTries; t++) {
      const p = carve(n, level, rnd);
      p.grade = grade(p.puzzle, n);
      if (p.grade === level) return p;
      if (!best || (level !== 'easy' && p.grade !== 'easy')) best = p;
    }
    return best;                                   // very rare: the closest we found
  }

  // Which techniques a puzzle needs at least (for the label): try the easiest set that solves it.
  function grade(puzzle, n) {
    for (const level of ['easy', 'medium', 'hard']) if (logicSolve(puzzle, n, new Set(LEVELS[level].techniques)).solved) return level;
    return 'expert';
  }

  const api = { geometry, generate, countSolutions, logicSolve, grade, LEVELS, BOX };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Sudoku = api;
})(this);
