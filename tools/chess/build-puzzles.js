// Builds applets/chess/puzzles.js: checks hand-written patterns, generates original positions.
const C = require(require('path').resolve(process.argv[2]));
const out = process.argv[3];
const HAND = [
  ['6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1', 'Back-rank mate'],
  ['r5k1/5ppp/8/8/8/8/5PPP/6K1 b - - 0 1', 'Back-rank mate'],
  ['6k1/5ppp/8/8/8/8/8/3Q2K1 w - - 0 1', 'Back-rank mate'],
  ['3r2k1/5ppp/8/8/8/8/5PPP/6K1 b - - 0 1', 'Back-rank mate'],
  ['6rk/6pp/8/6N1/8/8/8/6K1 w - - 0 1', 'Smothered mate'],
  ['6k1/8/8/8/6n1/8/6PP/6RK b - - 0 1', 'Smothered mate'],
  ['8/4N1pk/8/8/8/3R4/8/K7 w - - 0 1', "Anastasia's mate"],
  ['7k/1R6/5N2/8/8/8/8/K7 w - - 0 1', 'Arabian mate'],
  ['5rk1/5pp1/8/7Q/8/3B4/8/6K1 w - - 0 1', 'Queen and bishop battery'],
  ['6k1/5p1p/5P1Q/8/8/8/8/6K1 w - - 0 1', 'Queen backed by a pawn'],
  ['7k/R7/8/8/8/8/8/1R4K1 w - - 0 1', 'Rook ladder'],
  ['3rkr2/8/8/8/8/8/Q7/4K3 w - - 0 1', 'Epaulette mate'],
  ['6k1/8/8/8/7n/5q2/5P1P/6K1 b - - 0 1', 'Queen and knight'],
  ['7k/5K1p/6P1/8/8/8/8/8 w - - 0 1', 'Pawn mate'],
  ['k7/8/1K6/8/8/8/8/3Q4 w - - 0 1', 'King and queen'],
];
const HAND2 = [
  ['7k/8/8/8/8/8/R7/1R4K1 w - - 0 1', 'Rook roller'],
];

// seeded random, so the set is the same on every build
let seed = 20261220;
const rnd = () => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff);
const pick = (a) => a[Math.floor(rnd() * a.length)];

function legalStart(pos) {
  const k = pos.b.filter((p) => p === 'K').length === 1 && pos.b.filter((p) => p === 'k').length === 1;
  const backPawns = [...pos.b.slice(0, 8), ...pos.b.slice(56)].some((p) => p && p.toLowerCase() === 'p');
  return k && !backPawns && !C.inCheck(pos, C.other(pos.turn)) && !C.inCheck(pos, pos.turn);
}

function randomPosition() {
  const b = Array(64).fill(null);
  const free = (i) => !b[i];
  const place = (p, choices) => { for (let t = 0; t < 50; t++) { const i = pick(choices); if (free(i)) { b[i] = p; return true; } } return false; };
  const all = [...Array(64).keys()];
  const edge = all.filter((i) => (i >> 3) === 0 || (i & 7) === 0 || (i & 7) === 7);
  place('k', rnd() < 0.85 ? edge : all);
  place('K', all);
  for (const p of pick([['Q', 'R'], ['R', 'R'], ['Q', 'N'], ['Q', 'B'], ['R', 'B'], ['R', 'N'], ['Q'], ['R', 'N', 'B'], ['Q', 'R', 'B'], ['B', 'B', 'R'], ['N', 'N', 'Q']])) place(p, all);
  const n = Math.floor(rnd() * 4), m = Math.floor(rnd() * 4);
  for (let i = 0; i < n; i++) place('P', all.filter((s) => (s >> 3) >= 2 && (s >> 3) <= 6));
  for (let i = 0; i < m; i++) place('p', all.filter((s) => (s >> 3) >= 1 && (s >> 3) <= 5));
  if (rnd() < 0.5) place(pick(['n', 'b', 'r']), all);
  return { b, turn: 'w', ep: -1 };
}

// the same puzzle with colours swapped, so half the set is Black to move
function flip(pos) {
  const b = Array(64).fill(null);
  for (let i = 0; i < 64; i++) {
    const p = pos.b[i];
    if (p) b[(7 - (i >> 3)) * 8 + (i & 7)] = p === p.toUpperCase() ? p.toLowerCase() : p.toUpperCase();
  }
  return { b, turn: C.other(pos.turn), ep: -1 };
}

const seen = new Set();
const list = [];
const report = [];
for (const [fen, theme] of HAND) {
  const pos = C.fromFEN(fen), mates = legalStart(pos) ? C.matesIn1(pos) : [];
  report.push(`${mates.length ? '✓' : '✗'} m1 ${theme.padEnd(26)} ${mates.map((m) => C.san(pos, m)).join(' ') || 'NO MATE / ILLEGAL'}`);
  if (mates.length && mates.length <= 2) { list.push({ fen: C.toFEN(pos), n: 1, theme }); seen.add(fen.split(' ')[0]); }
}
for (const [fen, theme] of HAND2) {
  const pos = C.fromFEN(fen), ok = legalStart(pos) && !C.matesIn1(pos).length, keys = ok ? C.matesIn2(pos) : [];
  report.push(`${keys.length ? '✓' : '✗'} m2 ${theme.padEnd(26)} ${keys.map((m) => C.san(pos, m)).join(' ') || 'NO MATE IN 2'}`);
  if (keys.length && keys.length <= 3) list.push({ fen: C.toFEN(pos), n: 2, theme });
}

let m1 = 0, m2 = 0, tries = 0;
const t0 = Date.now();
while ((m1 < 45 || m2 < 40) && tries < 400000) {
  tries++;
  let pos = randomPosition();
  if (!legalStart(pos) || !C.legal(pos).length) continue;
  const key = C.toFEN(pos).split(' ')[0];
  if (seen.has(key)) continue;
  const mates = C.matesIn1(pos);
  let n = 0;
  if (mates.length === 1 && m1 < 45) n = 1;
  else if (!mates.length && m2 < 40) {
    const keys = C.matesIn2(pos);
    if (keys.length !== 1) continue;
    const next = C.make(pos, keys[0]);
    if (C.legal(next).length < 2) continue;              // Black should have a real choice
    n = 2;
  }
  if (!n) continue;
  seen.add(key);
  if (rnd() < 0.5) pos = flip(pos);
  list.push({ fen: C.toFEN(pos), n });
  if (n === 1) m1++; else m2++;
}
// final check on everything we ship
for (const p of list) {
  const pos = C.fromFEN(p.fen);
  if (!legalStart(pos)) throw new Error('illegal ' + p.fen);
  if (p.n === 1 && !C.matesIn1(pos).length) throw new Error('no mate ' + p.fen);
  if (p.n === 2 && (C.matesIn1(pos).length || !C.matesIn2(pos).length)) throw new Error('bad m2 ' + p.fen);
}
console.log(report.join('\n'));
console.log(`generated ${m1} mate-in-1 and ${m2} mate-in-2 from ${tries} random positions in ${((Date.now() - t0) / 1000).toFixed(1)}s; total ${list.length}`);
require('fs').writeFileSync(out, `// Checkmate puzzles. Built and checked by the WhileAgent chess engine: every one has a forced mate,
// and the generated ones have exactly one winning first move. n = moves to mate. Positions are original.
const PUZZLES = ${JSON.stringify(list, null, 0).replace(/\},\{/g, '},\n  {').replace('[{', '[\n  {').replace('}]', '},\n]')};
if (typeof module !== 'undefined') module.exports = PUZZLES;
`);
