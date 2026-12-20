const C = require(require('path').resolve(process.argv[2]));
const perft = (p, d) => d === 0 ? 1 : C.legal(p).reduce((n, m) => n + perft(C.make(p, m), d - 1), 0);
const cases = [
  ['rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w - - 0 1', [20, 400, 8902, 197281]],
  ['8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1', [14, 191, 2812, 43238, 674624]],
];
let ok = true;
for (const [fen, want] of cases) want.forEach((n, i) => { const got = perft(C.fromFEN(fen), i + 1); if (got !== n) ok = false; console.log(`depth ${i + 1}: ${got} ${got === n ? '✓' : '✗ want ' + n}`); });
console.log(ok ? 'PERFT OK' : 'PERFT FAIL');
