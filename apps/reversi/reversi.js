// Reversi: the rules and the computer player. No page code here, so it can be tested with node (tests/reversi_check.js).
//
// The board is 64 squares, index = row * 8 + col; 0 empty, 1 you, 2 the computer.
// A move must outflank: it closes a straight line of the other side's discs between the new disc and one of yours,
// and all those discs flip. No legal move: your turn passes. Neither side can move: the game is over.
(function (root) {
  'use strict';
  const N = 8;
  const DIRS = [[-1, -1], [-1, 0], [-1, 1], [0, -1], [0, 1], [1, -1], [1, 0], [1, 1]];

  // How good a square is to own, for the computer's judgement: corners are safe forever, the squares next to an
  // empty corner tend to give it away.
  const WEIGHT = [
    120, -20, 20,  5,  5, 20, -20, 120,
    -20, -40, -5, -5, -5, -5, -40, -20,
     20,  -5, 15,  3,  3, 15,  -5,  20,
      5,  -5,  3,  3,  3,  3,  -5,   5,
      5,  -5,  3,  3,  3,  3,  -5,   5,
     20,  -5, 15,  3,  3, 15,  -5,  20,
    -20, -40, -5, -5, -5, -5, -40, -20,
    120, -20, 20,  5,  5, 20, -20, 120,
  ];
  const CORNER_NEIGHBOURS = { 0: [1, 8, 9], 7: [6, 15, 14], 56: [48, 57, 49], 63: [55, 62, 54] };

  function flips(b, i, p) {
    if (b[i]) return [];
    const r0 = Math.floor(i / N), c0 = i % N, o = 3 - p, out = [];
    for (const [dr, dc] of DIRS) {
      let r = r0 + dr, c = c0 + dc;
      const line = [];
      while (r >= 0 && r < N && c >= 0 && c < N && b[r * N + c] === o) { line.push(r * N + c); r += dr; c += dc; }
      if (line.length && r >= 0 && r < N && c >= 0 && c < N && b[r * N + c] === p) out.push(...line);
    }
    return out;
  }

  function moves(b, p) {
    const out = [];
    for (let i = 0; i < N * N; i++) if (!b[i] && flips(b, i, p).length) out.push(i);
    return out;
  }

  function count(b) {
    const s = [0, 0, 0];
    for (const v of b) s[v]++;
    return s;
  }

  // A new game; `first` (1 or 2) moves first.
  function create(first) {
    const board = new Array(N * N).fill(0);
    board[27] = board[36] = 2;       // d4, e5
    board[28] = board[35] = 1;       // e4, d5
    return { board, turn: first === 2 ? 2 : 1, first: first === 2 ? 2 : 1, last: -1, flipped: [], passed: 0, over: false };
  }

  // Play square i for whoever's turn it is. Returns false if that isn't a legal move.
  function play(s, i) {
    if (s.over) return false;
    const f = flips(s.board, i, s.turn);
    if (!f.length) return false;
    s.board[i] = s.turn;
    for (const j of f) s.board[j] = s.turn;
    s.last = i; s.flipped = f; s.passed = 0;
    const next = 3 - s.turn;
    if (moves(s.board, next).length) s.turn = next;
    else if (moves(s.board, s.turn).length) s.passed = next;      // the other side can't move: same player again
    else s.over = true;
    return true;
  }

  // ---------------------------------------------------------------- the computer
  function evaluate(b, p) {
    const o = 3 - p;
    let pos = 0;
    for (let i = 0; i < N * N; i++) {
      if (!b[i]) continue;
      let w = WEIGHT[i];
      for (const corner in CORNER_NEIGHBOURS)      // next to a corner that's already taken: no longer dangerous
        if (b[corner] && CORNER_NEIGHBOURS[corner].includes(i)) w = 8;
      pos += b[i] === p ? w : -w;
    }
    const mp = moves(b, p).length, mo = moves(b, o).length;
    const mobility = mp + mo ? (100 * (mp - mo)) / (mp + mo) : 0;
    return pos + 1.5 * mobility;
  }

  function apply(b, i, p) {
    const nb = b.slice();
    nb[i] = p;
    for (const j of flips(b, i, p)) nb[j] = p;
    return nb;
  }

  // Negamax with alpha-beta: the best score p can force, looking `depth` moves ahead.
  function search(b, p, depth, alpha, beta, passed) {
    const ms = moves(b, p);
    if (!ms.length) {
      if (passed || !moves(b, 3 - p).length) {                    // game over: only the disc count matters
        const c = count(b);
        return 10000 * Math.sign(c[p] - c[3 - p]) + (c[p] - c[3 - p]);
      }
      return -search(b, 3 - p, depth, -beta, -alpha, true);
    }
    if (depth <= 0) return evaluate(b, p);
    ms.sort((x, y) => WEIGHT[y] - WEIGHT[x]);                      // good squares first: prunes far more
    let best = -Infinity;
    for (const m of ms) {
      const v = -search(apply(b, m, p), 3 - p, depth - 1, -beta, -alpha, false);
      if (v > best) best = v;
      if (best > alpha) alpha = best;
      if (alpha >= beta) break;
    }
    return best;
  }

  // The computer's move for whoever's turn it is in s. level: 'easy' or 'hard'.
  function choose(s, level, rnd = Math.random) {
    const p = s.turn, b = s.board, ms = moves(b, p);
    if (!ms.length) return -1;
    if (level === 'easy') {
      // greedy on square values, with plenty of noise, and it never looks ahead
      if (rnd() < 0.3) return ms[Math.floor(rnd() * ms.length)];
      let best = ms[0], bestV = -Infinity;
      for (const m of ms) {
        const v = WEIGHT[m] + flips(b, m, p).length * 2 + rnd() * 40;
        if (v > bestV) { bestV = v; best = m; }
      }
      return best;
    }
    const empty = b.filter((v) => !v).length;
    const depth = empty <= 10 ? empty : 4;                         // near the end: play it out perfectly
    let best = ms[0], bestV = -Infinity;
    const order = ms.slice().sort((x, y) => WEIGHT[y] - WEIGHT[x]);
    for (const m of order) {
      const v = -search(apply(b, m, p), 3 - p, depth - 1, -Infinity, -bestV, false) + rnd() * 0.01;   // tiny noise: varied games
      if (v > bestV) { bestV = v; best = m; }
    }
    return best;
  }

  const api = { N, create, play, choose, moves, flips, count };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Reversi = api;
})(this);
