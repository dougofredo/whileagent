const Su = require(require('path').resolve(process.argv[2]));
// a known hard-ish puzzle must be solved correctly by the logic solver or rejected; known unique puzzle
const known = '530070000600195000098000060800060003400803001700020006060000280000419005000080079'.split('').map(Number);
console.log('known puzzle solutions:', Su.countSolutions(known, 9, 3), '| grade:', Su.grade(known, 9));
let ok = true;
for (const [n, level, k] of [[4, 'easy', 30], [6, 'easy', 30], [6, 'medium', 20], [9, 'easy', 20], [9, 'medium', 20], [9, 'hard', 20]]) {
  const times = [], clues = [], grades = {};
  for (let t = 0; t < k; t++) {
    const t0 = performance.now(); const p = Su.generate(n, level); times.push(performance.now() - t0);
    clues.push(p.clues);
    if (Su.countSolutions(p.puzzle, n, 2) !== 1) { ok = false; console.log('NOT UNIQUE', n, level); }
    const s = Su.logicSolve(p.puzzle, n, new Set(Su.LEVELS[level].techniques));
    if (!s.solved || s.grid.join() !== p.solution.join()) { ok = false; console.log('LOGIC FAIL', n, level); }
    // solution is a valid sudoku
    const G = Su.geometry(n);
    for (const u of G.units) if (new Set(u.map((i) => p.solution[i])).size !== n) { ok = false; console.log('BAD GRID'); }
    for (let i = 0; i < n * n; i++) if (p.puzzle[i] && p.puzzle[i] !== p.solution[i]) { ok = false; console.log('CLUE MISMATCH'); }
    const g = Su.grade(p.puzzle, n); grades[g] = (grades[g] || 0) + 1;
  }
  times.sort((a, b) => a - b);
  console.log(`${n}x${n} ${level.padEnd(6)} clues ${Math.min(...clues)}-${Math.max(...clues)}  time median ${times[times.length >> 1].toFixed(0)}ms max ${times[times.length - 1].toFixed(0)}ms  needs: ${JSON.stringify(grades)}`);
}
console.log(ok ? 'ALL OK' : 'FAILURES');
