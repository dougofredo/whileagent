// Pixel puzzle logic: clues, a line solver (proves a puzzle has one answer reachable by logic alone),
// a random generator, and a small library of original pictures. Works in the browser and in node.
(function (root) {
  'use strict';

  // Pictures: '#' = filled. All original drawings for WhileAgent.
  const LIBRARY = [
    { name: 'heart', icon: '❤️', rows: ['.#.#.', '#####', '#####', '.###.', '..#..'] },
    { name: 'arrow', icon: '⬆️', rows: ['..#..', '.###.', '#.#.#', '..#..', '..#..'] },
    { name: 'smile', icon: '🙂', rows: ['.###.', '#.#.#', '#####', '#...#', '.###.'] },
    { name: 'house', icon: '🏠', rows: ['..#..', '.###.', '#####', '#.#.#', '#.###'] },
    { name: 'key', icon: '🔑', rows: ['###..', '#.###', '###.#', '.....', '.....'] },
    { name: 'tree', icon: '🌲', rows: ['..#..', '.###.', '#####', '..#..', '.###.'] },
    { name: 'hourglass', icon: '⏳', rows: ['########', '.#....#.', '..#..#..', '...##...', '...##...', '..####..', '.######.', '########'] },
    { name: 'fox', icon: '🦊', rows: ['#......#', '##....##', '###..###', '########', '#.####.#', '########', '.######.', '...##...'] },
    { name: 'mushroom', icon: '🍄', rows: ['..####..', '.##..##.', '########', '#..##..#', '########', '...##...', '..####..', '..####..'] },
    { name: 'rocket', icon: '🚀', rows: ['...##...', '..####..', '.##..##.', '.######.', '.######.', '########', '##.##.##', '#......#'] },
    { name: 'ghost', icon: '👻', rows: ['..####..', '.######.', '##.##.##', '########', '########', '########', '########', '#.#..#.#'] },
    { name: 'bug', icon: '🐞', rows: ['.#....#.', '..#..#..', '.######.', '##.##.##', '########', '.######.', '#.#..#.#', '#......#'] },
    { name: 'music note', icon: '🎵', rows: ['...####.', '...####.', '...#..#.', '...#..#.', '...#..#.', '.###.##.', '####.##.', '.##.....'] },
    { name: 'cat', icon: '🐱', rows: ['#......#', '##....##', '########', '#.#..#.#', '########', '##.##.##', '.######.', '..#..#..'] },
    { name: 'star', icon: '⭐', rows: ['...##...', '...##...', '########', '.######.', '..####..', '.######.', '.##..##.', '##....##'] },
    { name: 'snail', icon: '🐌', rows: ['..####..', '.##..##.', '.#.##.#.', '.#.#.##.', '.##..#..', '#.####..', '##......', '########'] },
  ];

  const clueOf = (line) => { const out = []; let run = 0; for (const c of line) { if (c) run++; else if (run) { out.push(run); run = 0; } } if (run) out.push(run); return out; };
  const cluesOf = (grid) => ({ rows: grid.map(clueOf), cols: grid[0].map((_, x) => clueOf(grid.map((r) => r[x]))) });

  // every way to place `clue` blocks in a line of length n (cached)
  const optCache = new Map();
  function options(clue, n) {
    const key = clue.join(',') + '/' + n;
    if (optCache.has(key)) return optCache.get(key);
    const out = [];
    (function place(i, start, line) {
      if (i === clue.length) { out.push(line.slice()); return; }
      const rest = clue.slice(i + 1).reduce((a, b) => a + b + 1, 0);
      for (let s = start; s + clue[i] + rest <= n; s++) {
        const l = line.slice(); for (let k = 0; k < clue[i]; k++) l[s + k] = 1;
        place(i + 1, s + clue[i] + 1, l);
      }
    })(0, 0, new Array(n).fill(0));
    optCache.set(key, out);
    return out;
  }

  // narrow one line: cells are -1 unknown, 0 empty, 1 filled. Returns the new line, or null if impossible.
  function solveLine(clue, cells) {
    const fits = options(clue, cells.length).filter((o) => o.every((v, i) => cells[i] < 0 || cells[i] === v));
    if (!fits.length) return null;
    return cells.map((c, i) => (c >= 0 ? c : fits.every((o) => o[i] === 1) ? 1 : fits.every((o) => o[i] === 0) ? 0 : -1));
  }

  // true if line logic alone fills the whole grid (so the answer is unique and needs no guessing)
  function solvable(clues) {
    const h = clues.rows.length, w = clues.cols.length;
    const g = Array.from({ length: h }, () => new Array(w).fill(-1));
    for (let changed = true; changed;) {
      changed = false;
      for (let y = 0; y < h; y++) {
        const r = solveLine(clues.rows[y], g[y]); if (!r) return false;
        if (r.some((v, i) => v !== g[y][i])) { g[y] = r; changed = true; }
      }
      for (let x = 0; x < w; x++) {
        const col = g.map((row) => row[x]), c = solveLine(clues.cols[x], col); if (!c) return false;
        if (c.some((v, i) => v !== col[i])) { c.forEach((v, y) => (g[y][x] = v)); changed = true; }
      }
    }
    return g.every((row) => row.every((v) => v >= 0));
  }

  const parse = (rows) => rows.map((r) => [...r].map((c) => (c === '#' ? 1 : 0)));
  const pictures = LIBRARY.map((p) => ({ ...p, grid: parse(p.rows) })).filter((p) => solvable(cluesOf(p.grid)));

  function random(size, rnd = Math.random) {
    for (let tries = 0; tries < 500; tries++) {
      const grid = Array.from({ length: size }, () => Array.from({ length: size }, () => (rnd() < 0.6 ? 1 : 0)));
      if (grid.every((r) => r.some((v) => v)) && solvable(cluesOf(grid))) return { name: '', icon: '', grid };
    }
    return pictures.find((p) => p.grid.length === size) || pictures[0];
  }

  const api = { LIBRARY, pictures, cluesOf, clueOf, solvable, random };
  if (typeof module !== 'undefined') module.exports = api; else root.Puzzles = api;
})(this);
