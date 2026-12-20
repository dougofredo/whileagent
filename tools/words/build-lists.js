// Builds applets/words/words.js: the ENABLE list (public domain) for checking steps, our own common
// list for puzzles and hints, and the puzzles' reachability, checked here.
const fs = require('fs');
const [enablePath, commonPath, out] = process.argv.slice(2);
const enable = new Set(fs.readFileSync(enablePath, 'utf8').split(/\r?\n/).filter((w) => /^[a-z]{3,5}$/.test(w)));
const common = {}, dropped = [];
for (const line of fs.readFileSync(commonPath, 'utf8').trim().split('\n')) {
  const [len, rest] = line.split(':');
  const words = [...new Set(rest.trim().split(/\s+/))].filter((w) => w.length === +len);
  common[len] = words.filter((w) => enable.has(w) || (dropped.push(w), false)).sort();
}
// how connected is each common graph (only common words count for puzzles and par)
function stats(words) {
  const set = new Set(words), buckets = {};
  for (const w of words) for (let i = 0; i < w.length; i++) (buckets[w.slice(0, i) + '_' + w.slice(i + 1)] ||= []).push(w);
  const nb = (w) => [...new Set([...Array(w.length)].flatMap((_, i) => buckets[w.slice(0, i) + '_' + w.slice(i + 1)]))].filter((x) => x !== w);
  // size of the biggest connected group, and how many start words have a target 3-6 steps away
  const seen = new Set(); let biggest = 0;
  for (const w of words) {
    if (seen.has(w)) continue;
    let q = [w], size = 0; seen.add(w);
    while (q.length) { const x = q.pop(); size++; for (const y of nb(x)) if (!seen.has(y)) { seen.add(y); q.push(y); } }
    biggest = Math.max(biggest, size);
  }
  let good = 0;
  for (const w of words) {
    const dist = new Map([[w, 0]]); let q = [w];
    while (q.length) { const nq = []; for (const x of q) for (const y of nb(x)) if (!dist.has(y)) { dist.set(y, dist.get(x) + 1); nq.push(y); } q = nq; }
    if ([...dist.values()].some((d) => d >= 3 && d <= 6)) good++;
  }
  return { biggest, good };
}
for (const len of ['3', '4', '5']) {
  const st = stats(common[len]);
  console.log(`${len} letters: ${common[len].length} common words (dictionary: ${[...enable].filter((w) => w.length === +len).length}); biggest linked group ${st.biggest}; ${st.good} can start a 3-6 step puzzle`);
}
console.log('not in ENABLE, dropped:', dropped.join(' ') || 'none');
const dict = { 3: [], 4: [], 5: [] };
for (const w of enable) dict[w.length].push(w);
for (const k in dict) dict[k].sort();
fs.writeFileSync(out, `// Word lists for the word ladder.
// DICT: every 3-5 letter word in ENABLE (public domain), used to check that a step is a real word.
// COMMON: everyday words chosen for WhileAgent; puzzles, par and hints use only these.
const DICT = ${JSON.stringify(Object.fromEntries(Object.entries(dict).map(([k, v]) => [k, v.join(' ')])))};
const COMMON = ${JSON.stringify(Object.fromEntries(Object.entries(common).map(([k, v]) => [k, v.join(' ')])))};
if (typeof module !== 'undefined') module.exports = { DICT, COMMON };
`);
console.log('wrote', out, (fs.statSync(out).size / 1024).toFixed(0) + ' KB');
