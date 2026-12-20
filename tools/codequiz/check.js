// Checks every Code quiz question by running it, so no wrong answer ships.
//   node tools/codequiz/check.js            (all packs)
//   node tools/codequiz/check.js sql        (only files whose name contains "sql")
// output: runs the code; the right choice must be exactly what it prints, and no other choice may be.
// bug:    code + test must fail; with line `answer` replaced by `fixed` it must pass.
// fix:    code + test must fail; only choices[answer] (put in place of line `line`) may pass.
// pick:   conceptual, cannot be run; listed so a person reviews them.
// Needs: node, python3, bash, git, sqlite3.
'use strict';
const fs = require('fs'), path = require('path'), os = require('os'), vm = require('vm');
const { spawnSync } = require('child_process');

const DIR = path.resolve(__dirname, '../../plugin/app/web/applets/codequiz/packs');
const only = process.argv[2] || '';
const QUIZ = { packs: [], courses: [], pack(p) { this.packs.push(p); }, course(c) { this.courses.push(c); } };
vm.createContext(QUIZ.ctx = { QUIZ });
for (const f of fs.readdirSync(DIR).filter((f) => f.endsWith('.js') && f.includes(only)).sort())
  vm.runInContext(fs.readFileSync(path.join(DIR, f), 'utf8'), QUIZ.ctx, { filename: f });

const TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'codequiz-'));
const gitcfg = path.join(TMP, 'gitconfig');
fs.writeFileSync(gitcfg, '[user]\n\tname = Quiz\n\temail = quiz@example.invalid\n[init]\n\tdefaultBranch = main\n[advice]\n\tdetachedHead = false\n');
const norm = (s) => s.replace(/\r/g, '').split('\n').map((l) => l.trim()).join('\n').trim();

// Run a snippet. mode 'output' -> what it prints (an uncaught error prints its type, e.g. TypeError);
// mode 'test' -> did it run without error. SQL: output is the query result, "Error" on failure.
function run(lang, code, { setup = '', test = '', mode }) {
  let r;
  if (lang === 'js') {
    const body = mode === 'output'
      ? `${setup}\n(async () => {\ntry {\n${code}\n} catch (e) { console.log(e.name); }\n})();`
      : `${setup}\n(async () => {\n${code}\n${test}\n})().catch((e) => { console.error(e); process.exit(3); });`;
    const f = path.join(TMP, 'q.js'); fs.writeFileSync(f, body);
    r = spawnSync('node', [f], { encoding: 'utf8', timeout: 5000 });
  } else if (lang === 'python') {
    const src = setup + '\n' + code + (mode === 'test' ? '\n' + test : '');
    const body = mode === 'output'
      ? `try:\n    exec(compile(${JSON.stringify(src)}, "q", "exec"), {"__name__": "__main__"})\nexcept Exception as e:\n    print(type(e).__name__)\n`
      : `exec(compile(${JSON.stringify(src)}, "q", "exec"), {"__name__": "__main__"})\n`;
    const f = path.join(TMP, 'q.py'); fs.writeFileSync(f, body);
    r = spawnSync('python3', ['-I', f], { encoding: 'utf8', timeout: 5000 });
  } else if (lang === 'bash') {
    const cwd = fs.mkdtempSync(path.join(TMP, 'sh-'));
    r = spawnSync('bash', ['-c', `${setup}\n${code}\n${mode === 'test' ? test : ''}`], {
      cwd, encoding: 'utf8', timeout: 8000,
      env: { PATH: process.env.PATH, HOME: cwd, GIT_CONFIG_GLOBAL: gitcfg, GIT_CONFIG_NOSYSTEM: '1', LC_ALL: 'C' },
    });
  } else if (lang === 'sql') {
    r = spawnSync('sqlite3', ['-batch', ':memory:'], { input: `${setup}\n${code}\n`, encoding: 'utf8', timeout: 5000 });
    const out = r.status === 0 && !r.stderr.trim() ? norm(r.stdout) : 'Error';
    return mode === 'output' ? out : out === norm(test);
  } else throw new Error('unknown lang ' + lang);
  return mode === 'output' ? norm(r.stdout) : r.status === 0;
}

const replaceLine = (code, n, text) => code.split('\n').map((l, i) => (i === n - 1 ? text : l)).join('\n');
let fails = 0, checked = 0, picks = 0;
const fail = (where, msg) => { fails++; console.log(`  ✗ ${where}: ${msg}`); };

function check(q, where, lang, setup) {
  const L = q.lang || lang, S = (q.setup !== undefined ? q.setup : setup) || '';
  if (![1, 2, 3].includes(q.level)) fail(where, 'level must be 1, 2 or 3');
  if (!q.prompt) fail(where, 'no prompt');
  if (!q.explain) fail(where, 'no explanation');
  if (q.choices) {
    if (new Set(q.choices).size !== q.choices.length) fail(where, 'duplicate choices');
    if (!(q.answer >= 0 && q.answer < q.choices.length)) fail(where, 'answer out of range');
  }
  if (q.type === 'pick') { picks++; return; }
  checked++;
  if (q.type === 'output') {
    const out = run(L, q.code, { setup: S, mode: 'output' });
    if (out !== norm(q.choices[q.answer])) fail(where, `prints ${JSON.stringify(out)}, answer says ${JSON.stringify(q.choices[q.answer])}`);
    q.choices.forEach((c, i) => { if (i !== q.answer && norm(c) === out) fail(where, `choice ${i} is also right`); });
  } else if (q.type === 'bug') {
    if (run(L, q.code, { setup: S, test: q.test, mode: 'test' })) fail(where, 'the buggy code passes its test');
    if (!run(L, replaceLine(q.code, q.answer, q.fixed), { setup: S, test: q.test, mode: 'test' })) fail(where, `fixing line ${q.answer} doesn't pass the test`);
  } else if (q.type === 'fix') {
    if (run(L, q.code, { setup: S, test: q.test, mode: 'test' })) fail(where, 'the original code passes its test');
    q.choices.forEach((c, i) => {
      const ok = run(L, replaceLine(q.code, q.line, c), { setup: S, test: q.test, mode: 'test' });
      if (ok !== (i === q.answer)) fail(where, `choice ${i} ${ok ? 'passes' : 'fails'} (${JSON.stringify(c)})`);
    });
  } else fail(where, 'unknown type ' + q.type);
}

const ids = new Set();
for (const p of QUIZ.packs) {
  const lv = { 1: 0, 2: 0, 3: 0 };
  for (const q of p.questions) {
    const id = `${p.id}.${q.id}`;
    if (ids.has(id)) fail(id, 'duplicate id'); ids.add(id);
    lv[q.level]++;
    check(q, id, p.lang, p.setup);
  }
  console.log(`${p.title.padEnd(14)} beginner ${lv[1]} · intermediate ${lv[2]} · advanced ${lv[3]}`);
}
for (const c of QUIZ.courses) {
  let n = 0;
  for (const s of c.steps) if (s.q) {
    const id = `${c.id}.${s.q.id}`;
    if (ids.has(id)) fail(id, 'duplicate id'); ids.add(id);
    n++; check(s.q, id, c.lang, c.setup);
  } else if (!s.lesson || !s.lesson.title || !s.lesson.body) fail(c.id, 'a step needs q or lesson {title, body}');
  console.log(`course ${c.title.padEnd(20)} ${c.steps.length - n} lessons · ${n} questions`);
}
fs.rmSync(TMP, { recursive: true, force: true });
console.log(`\n${checked} questions run, ${picks} conceptual (review by hand). ${fails ? fails + ' FAILED' : 'ALL OK'}`);
process.exit(fails ? 1 : 0);
