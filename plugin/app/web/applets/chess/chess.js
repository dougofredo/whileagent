// A small, complete-enough chess move generator for checkmate puzzles: legal moves with checks,
// pins, en passant and promotion. No castling (puzzles never need it; it can't escape check).
// Squares are 0..63, a8 = 0, h1 = 63. Pieces: "PNBRQK" white, "pnbrqk" black, null empty.
(function (root) {
  'use strict';
  const FILES = 'abcdefgh';
  const KNIGHT = [[-2, -1], [-2, 1], [-1, -2], [-1, 2], [1, -2], [1, 2], [2, -1], [2, 1]];
  const DIAG = [[-1, -1], [-1, 1], [1, -1], [1, 1]];
  const ORTH = [[-1, 0], [1, 0], [0, -1], [0, 1]];
  const ALL = DIAG.concat(ORTH);

  const name = (i) => FILES[i & 7] + (8 - (i >> 3));
  const parse = (s) => (8 - +s[1]) * 8 + FILES.indexOf(s[0]);
  const colorOf = (p) => (p ? (p === p.toUpperCase() ? 'w' : 'b') : null);
  const other = (c) => (c === 'w' ? 'b' : 'w');
  const as = (c, p) => (c === 'w' ? p.toUpperCase() : p.toLowerCase());

  function fromFEN(fen) {
    const [placement, turn = 'w', , ep = '-'] = fen.trim().split(/\s+/);
    const b = Array(64).fill(null);
    let i = 0;
    for (const ch of placement) {
      if (ch === '/') continue;
      if (/\d/.test(ch)) i += +ch;
      else b[i++] = ch;
    }
    return { b, turn, ep: ep !== '-' ? parse(ep) : -1 };
  }

  function toFEN(pos) {
    let out = '';
    for (let r = 0; r < 8; r++) {
      let run = 0;
      for (let f = 0; f < 8; f++) {
        const p = pos.b[r * 8 + f];
        if (!p) { run++; continue; }
        if (run) { out += run; run = 0; }
        out += p;
      }
      if (run) out += run;
      if (r < 7) out += '/';
    }
    return `${out} ${pos.turn} - ${pos.ep >= 0 ? name(pos.ep) : '-'} 0 1`;
  }

  // Is square i attacked by colour `by`?
  function attacked(pos, i, by) {
    const b = pos.b, r = i >> 3, f = i & 7;
    const pr = by === 'w' ? r + 1 : r - 1;            // white pawns attack upwards (towards row 0)
    for (const df of [-1, 1]) {
      const ff = f + df;
      if (pr >= 0 && pr < 8 && ff >= 0 && ff < 8 && b[pr * 8 + ff] === as(by, 'p')) return true;
    }
    for (const [dr, df] of KNIGHT) {
      const rr = r + dr, ff = f + df;
      if (rr >= 0 && rr < 8 && ff >= 0 && ff < 8 && b[rr * 8 + ff] === as(by, 'n')) return true;
    }
    for (const [dr, df] of ALL) {
      const rr = r + dr, ff = f + df;
      if (rr >= 0 && rr < 8 && ff >= 0 && ff < 8 && b[rr * 8 + ff] === as(by, 'k')) return true;
    }
    for (const [dirs, kinds] of [[DIAG, 'bq'], [ORTH, 'rq']]) {
      for (const [dr, df] of dirs) {
        let rr = r + dr, ff = f + df;
        while (rr >= 0 && rr < 8 && ff >= 0 && ff < 8) {
          const p = b[rr * 8 + ff];
          if (p) { if (colorOf(p) === by && kinds.includes(p.toLowerCase())) return true; break; }
          rr += dr; ff += df;
        }
      }
    }
    return false;
  }

  const kingOf = (pos, c) => pos.b.indexOf(as(c, 'k'));
  const inCheck = (pos, c = pos.turn) => { const k = kingOf(pos, c); return k >= 0 && attacked(pos, k, other(c)); };

  function pseudo(pos) {
    const b = pos.b, c = pos.turn, moves = [];
    for (let i = 0; i < 64; i++) {
      const p = b[i];
      if (!p || colorOf(p) !== c) continue;
      const r = i >> 3, f = i & 7, kind = p.toLowerCase();
      const add = (to, extra) => moves.push({ from: i, to, piece: p, capture: b[to] || (extra && extra.ep ? as(other(c), 'p') : null), ...extra });
      if (kind === 'p') {
        const dir = c === 'w' ? -1 : 1, start = c === 'w' ? 6 : 1, last = c === 'w' ? 0 : 7;
        const one = i + dir * 8;
        const push = (to, extra = {}) => {
          if ((to >> 3) === last) for (const q of 'qrbn') add(to, { ...extra, promo: as(c, q) });
          else add(to, extra);
        };
        if (r + dir >= 0 && r + dir < 8 && !b[one]) {
          push(one);
          const two = i + dir * 16;
          if (r === start && !b[two]) add(two, { double: true });
        }
        for (const df of [-1, 1]) {
          const ff = f + df, rr = r + dir;
          if (ff < 0 || ff > 7 || rr < 0 || rr > 7) continue;
          const to = rr * 8 + ff;
          if (b[to] && colorOf(b[to]) !== c) push(to);
          else if (to === pos.ep) add(to, { ep: true });
        }
      } else if (kind === 'n' || kind === 'k') {
        for (const [dr, df] of kind === 'n' ? KNIGHT : ALL) {
          const rr = r + dr, ff = f + df;
          if (rr < 0 || rr > 7 || ff < 0 || ff > 7) continue;
          const to = rr * 8 + ff;
          if (!b[to] || colorOf(b[to]) !== c) add(to);
        }
      } else {
        const dirs = kind === 'b' ? DIAG : kind === 'r' ? ORTH : ALL;
        for (const [dr, df] of dirs) {
          let rr = r + dr, ff = f + df;
          while (rr >= 0 && rr < 8 && ff >= 0 && ff < 8) {
            const to = rr * 8 + ff;
            if (b[to]) { if (colorOf(b[to]) !== c) add(to); break; }
            add(to);
            rr += dr; ff += df;
          }
        }
      }
    }
    return moves;
  }

  function make(pos, m) {
    const b = pos.b.slice();
    b[m.to] = m.promo || b[m.from];
    b[m.from] = null;
    if (m.ep) b[m.to + (pos.turn === 'w' ? 8 : -8)] = null;
    return { b, turn: other(pos.turn), ep: m.double ? (m.from + m.to) / 2 : -1 };
  }

  const legal = (pos) => pseudo(pos).filter((m) => !inCheck(make(pos, m), pos.turn));
  const hasLegal = (pos) => pseudo(pos).some((m) => !inCheck(make(pos, m), pos.turn));
  const isMate = (pos) => inCheck(pos) && !hasLegal(pos);
  const plainPromo = (m) => !m.promo || m.promo.toLowerCase() === 'q';   // the board promotes to a queen

  // Moves that mate at once (queen promotions only, like the board plays them).
  const matesIn1 = (pos) => legal(pos).filter((m) => plainPromo(m) && isMate(make(pos, m)));

  // First moves that force mate on the next move, whatever the reply.
  function matesIn2(pos) {
    const keys = [];
    for (const m of legal(pos)) {
      if (!plainPromo(m)) continue;
      const next = make(pos, m);
      const replies = legal(next);
      if (!replies.length) continue;                   // mate or stalemate, not a mate in 2
      if (replies.every((r) => matesIn1(make(next, r)).length)) keys.push(m);
    }
    return keys;
  }

  function san(pos, m) {
    const kind = m.piece.toLowerCase();
    const next = make(pos, m);
    const tail = isMate(next) ? '#' : inCheck(next) ? '+' : '';
    const promo = m.promo ? '=' + m.promo.toUpperCase() : '';
    if (kind === 'p') return (m.capture ? FILES[m.from & 7] + 'x' : '') + name(m.to) + promo + tail;
    const twins = legal(pos).filter((o) => o.piece === m.piece && o.to === m.to && o.from !== m.from);
    let dis = '';
    if (twins.length) dis = twins.some((o) => (o.from & 7) === (m.from & 7)) ? String(8 - (m.from >> 3)) : FILES[m.from & 7];
    return kind.toUpperCase() + dis + (m.capture ? 'x' : '') + name(m.to) + tail;
  }

  const api = { fromFEN, toFEN, legal, make, inCheck, isMate, matesIn1, matesIn2, san, name, parse, colorOf, other };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Chess = api;
})(this);
