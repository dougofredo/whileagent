// Four in a row: the rules and the computer player. No page code here, so it can be tested with node (tests/four_check.js).
//
// The board is 7 columns by 6 rows, index = row * 7 + col, row 0 at the top; 0 empty, 1 you, 2 the computer.
// A disc falls to the lowest empty square of its column. Four of your discs in a straight line win.
(function (root) {
  'use strict';
  const W = 7, H = 6, SIZE = W * H;
  const WIN = 100000;
  const ORDER = [3, 2, 4, 1, 5, 0, 6];                 // middle first: usually better, so the search prunes more

  // Every line of four squares, and for each square the lines through it.
  const LINES = [], THROUGH = Array.from({ length: SIZE }, () => []);
  for (let r = 0; r < H; r++) for (let c = 0; c < W; c++) for (const [dr, dc] of [[0, 1], [1, 0], [1, 1], [1, -1]]) {
    const er = r + 3 * dr, ec = c + 3 * dc;
    if (er >= H || ec < 0 || ec >= W) continue;
    const line = [0, 1, 2, 3].map((k) => (r + k * dr) * W + c + k * dc);
    LINES.push(line);
    for (const i of line) THROUGH[i].push(line);
  }

  // The square a disc dropped in this column lands on, or -1 if the column is full.
  function landing(b, col) {
    if (!Number.isInteger(col) || col < 0 || col >= W) return -1;
    for (let r = H - 1; r >= 0; r--) if (!b[r * W + col]) return r * W + col;
    return -1;
  }
  const moves = (b) => ORDER.filter((c) => !b[c]);

  // The squares of the winning line(s) through square i, or [] if there is none.
  function winAt(b, i) {
    const p = b[i], out = new Set();
    if (p) for (const l of THROUGH[i]) if (b[l[0]] === p && b[l[1]] === p && b[l[2]] === p && b[l[3]] === p) l.forEach((j) => out.add(j));
    return [...out];
  }

  // A new game; `first` (1 or 2) moves first.
  function create(first) {
    const f = first === 2 ? 2 : 1;
    return { board: new Array(SIZE).fill(0), turn: f, first: f, last: -1, line: [], winner: 0, over: false };
  }

  // Drop a disc in a column for whoever's turn it is. Returns false if that isn't possible.
  function play(s, col) {
    if (s.over) return false;
    const i = landing(s.board, col);
    if (i < 0) return false;
    s.board[i] = s.turn;
    s.last = i;
    s.line = winAt(s.board, i);
    if (s.line.length) { s.winner = s.turn; s.over = true; }
    else if (!moves(s.board).length) s.over = true;     // full board: a draw
    else s.turn = 3 - s.turn;
    return true;
  }

  // ---------------------------------------------------------------- the computer
  // Lines still open to one side only are worth more the fuller they are.
  const WORTH = [0, 1, 6, 30, 0];
  function evaluate(b, p) {
    let v = 0;
    for (const l of LINES) {
      let mine = 0, theirs = 0;
      for (let k = 0; k < 4; k++) { const x = b[l[k]]; if (x === p) mine++; else if (x) theirs++; }
      if (!theirs) v += WORTH[mine]; else if (!mine) v -= WORTH[theirs];
    }
    return v;
  }

  // Negamax with alpha-beta: the best score p can force. Quicker wins (and slower losses) score higher.
  function search(b, p, depth, alpha, beta) {
    const ms = moves(b);
    if (!ms.length) return 0;
    if (depth <= 0) return evaluate(b, p);
    let best = -Infinity;
    for (const c of ms) {
      const i = landing(b, c);
      b[i] = p;
      const v = winAt(b, i).length ? WIN + depth : -search(b, 3 - p, depth - 1, -beta, -alpha);
      b[i] = 0;
      if (v > best) best = v;
      if (best > alpha) alpha = best;
      if (alpha >= beta) break;
    }
    return best;
  }

  // The computer's column for whoever's turn it is in s. level: 'easy' or 'hard'.
  function choose(s, level, rnd = Math.random) {
    const b = s.board.slice(), p = s.turn, ms = moves(b);
    if (s.over || !ms.length) return -1;
    if (level === 'easy' && rnd() < 0.25) return ms[Math.floor(rnd() * ms.length)];    // easy: careless now and then
    const depth = level === 'easy' ? 2 : 8;
    let best = [], bestV = -Infinity;
    for (const c of ms) {
      const i = landing(b, c);
      b[i] = p;
      // the window is one point wider than needed, so equally good moves get their exact score and can be picked from
      const v = winAt(b, i).length ? WIN + depth : -search(b, 3 - p, depth - 1, -Infinity, -(bestV - 1));
      b[i] = 0;
      if (v > bestV) { bestV = v; best = [c]; } else if (v === bestV) best.push(c);
    }
    return best[Math.floor(rnd() * best.length)];
  }

  const api = { W, H, create, play, choose, moves, landing, winAt };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Four = api;
})(this);
