// Codebreaker: the rules. No page code here, so it can be tested with node (tests/codebreaker_check.js).
//
// The computer hides a row of colours (numbers 0, 1, 2…). After each guess you get two clues:
//   exact: how many are the right colour in the right place
//   near:  how many more are the right colour, but in the wrong place
(function (root) {
  'use strict';
  const LEVELS = {
    easy: { size: 4, colours: 6, repeats: false, tries: 10 },
    hard: { size: 5, colours: 8, repeats: true, tries: 10 },
  };

  function score(guess, code) {
    let exact = 0, near = 0;
    const left = {};
    guess.forEach((g, i) => { if (g === code[i]) exact++; else left[code[i]] = (left[code[i]] || 0) + 1; });
    guess.forEach((g, i) => { if (g !== code[i] && left[g]) { left[g]--; near++; } });
    return { exact, near };
  }

  function create(level, rnd = Math.random) {
    const name = LEVELS[level] ? level : 'easy', L = LEVELS[name], code = [];
    while (code.length < L.size) {
      const c = Math.floor(rnd() * L.colours);
      if (L.repeats || !code.includes(c)) code.push(c);
    }
    return { level: name, code, guesses: [], won: false, over: false };
  }

  // Try a full row of colours. Returns its clues, or null if it isn't a complete guess.
  function guess(s, row) {
    const L = LEVELS[s.level];
    if (s.over || !Array.isArray(row) || row.length !== L.size) return null;
    if (!row.every((c) => Number.isInteger(c) && c >= 0 && c < L.colours)) return null;
    const clue = score(row, s.code);
    s.guesses.push({ row: row.slice(), ...clue });
    s.won = clue.exact === L.size;
    s.over = s.won || s.guesses.length >= L.tries;
    return clue;
  }

  const api = { LEVELS, create, guess, score };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Codebreaker = api;
})(this);
