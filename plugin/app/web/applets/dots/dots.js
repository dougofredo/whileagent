// Dots and Boxes: the rules and the computer player. No page code here, so it can be tested on its own
// (node tests/dots_check.js).
//
// A board of n×n boxes has (n+1)×(n+1) dots and 2n(n+1) lines. Lines are numbered:
//   horizontal (r, c), r = 0..n, c = 0..n-1  ->  r*n + c
//   vertical   (r, c), r = 0..n-1, c = 0..n  ->  H + r*(n+1) + c        (H = n*(n+1))
// Players: 1 = you, 2 = the computer. Drawing the 4th side of a box claims it and you play again.
'use strict';
const Dots = (() => {
  function geometry(n) {
    const H = n * (n + 1), E = 2 * H;
    const boxLines = [];                           // the 4 lines of each box
    const lineBoxes = Array.from({ length: E }, () => []);   // the 1–2 boxes each line borders
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) {
      const b = r * n + c;
      const lines = [r * n + c, (r + 1) * n + c, H + r * (n + 1) + c, H + r * (n + 1) + c + 1];
      boxLines[b] = lines;
      for (const e of lines) lineBoxes[e].push(b);
    }
    return { n, H, E, boxLines, lineBoxes };
  }
  const cache = {};
  const geo = (n) => cache[n] || (cache[n] = geometry(n));

  function create(n, first = 1) {
    return { n, lines: Array(geo(n).E).fill(0), boxes: Array(n * n).fill(0), turn: first, score: [0, 0, 0], last: -1 };
  }

  const sides = (lines, g, b) => g.boxLines[b].reduce((s, e) => s + (lines[e] ? 1 : 0), 0);
  const isOver = (s) => s.score[1] + s.score[2] === s.n * s.n;

  // Draw line e for the player whose turn it is. Returns the number of boxes claimed (0 = turn passes).
  function play(s, e) {
    const g = geo(s.n);
    if (s.lines[e] || isOver(s)) return -1;
    s.lines[e] = s.turn;
    s.last = e;
    let claimed = 0;
    for (const b of g.lineBoxes[e]) {
      if (sides(s.lines, g, b) === 4) { s.boxes[b] = s.turn; claimed++; }
    }
    s.score[s.turn] += claimed;
    if (!claimed && !isOver(s)) s.turn = 3 - s.turn;
    return claimed;
  }

  // ------------------------------------------------------------ the computer
  const free = (s) => s.lines.map((v, e) => (v ? -1 : e)).filter((e) => e >= 0);

  function completing(lines, g) {                  // lines that finish a box right now
    const out = [];
    for (let e = 0; e < g.E; e++) {
      if (!lines[e] && g.lineBoxes[e].some((b) => sides(lines, g, b) === 3)) out.push(e);
    }
    return out;
  }

  function safe(lines, g, e) {                     // doesn't give a box away (no box gets a 3rd side)
    return g.lineBoxes[e].every((b) => sides(lines, g, b) !== 2);
  }

  // How many boxes the other player can take in a row after we draw e (they take everything they can).
  function giveaway(lines, g, e) {
    const l = lines.slice();
    l[e] = 9;
    let taken = 0;
    for (;;) {
      const c = completing(l, g);
      if (!c.length) return taken;
      const before = g.lineBoxes[c[0]].filter((b) => sides(l, g, b) === 3).length;
      l[c[0]] = 9;
      taken += before;
    }
  }

  const pick = (a, rnd) => a[Math.floor(rnd() * a.length)];

  // The computer's next line. level: 'easy' | 'hard'.
  function choose(s, level = 'hard', rnd = Math.random) {
    const g = geo(s.n), lines = s.lines;
    const options = free(s);
    const take = completing(lines, g);
    if (take.length) return pick(take, rnd);      // a box is there: take it
    const safeOnes = options.filter((e) => safe(lines, g, e));
    if (level === 'easy') {
      if (safeOnes.length && rnd() < 0.6) return pick(safeOnes, rnd);
      return pick(options, rnd);
    }
    if (safeOnes.length) return pick(safeOnes, rnd);
    // Every line gives something away: give the fewest boxes.
    let best = Infinity, bestOnes = [];
    for (const e of options) {
      const n = giveaway(lines, g, e);
      if (n < best) { best = n; bestOnes = [e]; } else if (n === best) bestOnes.push(e);
    }
    return pick(bestOnes, rnd);
  }

  return { geo, create, play, choose, isOver, sides };
})();
if (typeof module !== 'undefined') module.exports = Dots;
