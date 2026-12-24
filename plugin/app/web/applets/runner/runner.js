'use strict';
// Runner applet: an endless runner that plays while Claude works and freezes when it stops.

const W = 320, H = 140, GY = 116, PX = 40;
const cv = document.getElementById('game');
const ctx = cv.getContext('2d');
const $ = (id) => document.getElementById(id);
const lerp = (a, b, t) => a + (b - a) * t;

// ---------------------------------------------------------------- sprites
const PAL = { o: '#e07b39', k: '#1b1b2a', w: '#ffffff', c: '#9aa3b2', C: '#6b7280', n: '#b07a45', N: '#6b4423',
              g: '#3f9f5a', G: '#2c7a44', y: '#ffd54a', Y: '#d9a400', a: '#5ce1e6', A: '#c4f8ff' };
const SPR = {
  run1: ['.......o.o..', '.......oooo.', '......ookoow', 'ww...ooooo..', '.oo.ooooooo.', '..oooooooo..', '...ooowwoo..', '...k.k...k.k'],
  run2: ['.......o.o..', '.......oooo.', '......ookoow', 'ww...ooooo..', '.oo.ooooooo.', '..oooooooo..', '...ooowwoo..', '....k.k.k.k.'],
  jump: ['.......o.o..', '.......oooo.', '......ookoow', 'ww...ooooo..', '.oo.ooooooo.', '..oooooooo..', '...ooowwoo..', '..k.k...kk..'],
  rock: ['..ccc...', '.cccccc.', 'cccCcccc', 'ccccccCc', 'cccccccc'],
  crate: ['NNNNNNNNNN', 'NnnnnnnnnN', 'NnNnnnnNnN', 'NnnNnnNnnN', 'NnnnNNnnnN', 'NnnnNNnnnN', 'NnnNnnNnnN', 'NnNnnnnNnN', 'NnnnnnnnnN', 'NNNNNNNNNN'],
  bush: ['...gg.....', '..gggg.gg.', '.gggGgggg.', 'gggggggGgg', 'gGggggggg.', '.ggggGggg.', '..ggggggg.', '...NN.NN..', '...NN.NN..', '...NN.NN..',
         '...NN.NN..', '...NN.NN..', '...NN.NN..', '...NN.NN..'],
  bird1: ['ww.....ww', '..wwwwwy.', '...www...'],
  bird2: ['.........', 'wwwwwwwy.', '...www...'],
  gem: ['..aa..', '.aAAa.', 'aAAAAa', '.aAAa.', '..aa..'],
};
const IMG = {};
for (const [n, rows] of Object.entries(SPR)) {
  const c = document.createElement('canvas'); c.width = rows[0].length; c.height = rows.length;
  const g = c.getContext('2d');
  rows.forEach((r, y) => [...r].forEach((ch, x) => { if (ch !== '.') { g.fillStyle = PAL[ch]; g.fillRect(x, y, 1, 1); } }));
  IMG[n] = c;
}
const rect = (x, y, w, h, c) => { ctx.fillStyle = c; ctx.fillRect(Math.round(x), Math.round(y), w, h); };

// harm: ends the run · lift: height above ground · pick: points when collected
const KINDS = {
  rock: { w: 8, h: 5, harm: true }, crate: { w: 10, h: 10, harm: true }, bush: { w: 10, h: 14, harm: true },
  bird: { w: 9, h: 3, harm: true, lift: 26 }, gem: { w: 6, h: 5, lift: 18, pick: 10 },
};

// ---------------------------------------------------------------- state
const S = { mode: 'ready', speed: 80, dist: 0, score: 0, best: 0, gap: 60, t: 0, countdown: 0, flash: 0 };
const fox = { y: GY, vy: 0, ground: true, frame: 0 };
let track = [], parts = [];
const clouds = Array.from({ length: 5 }, (_, i) => ({ x: i * 70 + Math.random() * 40, y: 10 + Math.random() * 35, w: 20 + Math.random() * 20 }));

function newRun() {
  track = []; parts = []; S.speed = 80; S.dist = 0; S.score = 0; S.gap = 80;
  fox.y = GY; fox.vy = 0; fox.ground = true;
  S.mode = WhileAgent.playing ? 'run' : 'paused';
}
newRun(); S.mode = 'ready';

// ---------------------------------------------------------------- sound
let AC = null;
function tone(f, d, type = 'square', v = 0.04, when = 0, to = null) {
  if (!(WhileAgent.look && WhileAgent.look.sounds)) return;     // Settings → Game sounds (off by default)
  try {
    AC = AC || new (window.AudioContext || window.webkitAudioContext)();
    const t = AC.currentTime + when, o = AC.createOscillator(), g = AC.createGain();
    o.type = type; o.frequency.setValueAtTime(f, t); if (to) o.frequency.exponentialRampToValueAtTime(to, t + d);
    g.gain.setValueAtTime(v, t); g.gain.exponentialRampToValueAtTime(0.0001, t + d);
    o.connect(g).connect(AC.destination); o.start(t); o.stop(t + d + 0.05);
  } catch (e) { /* no audio */ }
}
const sfxJump = () => tone(420, 0.12, 'square', 0.03, 0, 760);
const sfxGem = () => { tone(1320, 0.06); tone(1760, 0.08, 'square', 0.04, 0.05); };
const sfxHit = () => tone(180, 0.35, 'sawtooth', 0.06, 0, 50);

// ---------------------------------------------------------------- control
let holding = false;
function press() {
  if (S.mode === 'over' || S.mode === 'ready') { if (WhileAgent.playing && S.t - (S.overAt || 0) > 0.4) { newRun(); S.mode = 'run'; } return; }
  if (S.mode !== 'run') return;
  if (fox.ground) { fox.vy = -300; fox.ground = false; sfxJump(); }
}
function release() { holding = false; if (fox.vy < -130) fox.vy = -130; }
addEventListener('keydown', (e) => {
  if (['Space', 'ArrowUp', 'KeyW'].includes(e.code)) { e.preventDefault(); if (!holding) { holding = true; press(); } }
});
addEventListener('keyup', (e) => { if (['Space', 'ArrowUp', 'KeyW'].includes(e.code)) release(); });
cv.addEventListener('pointerdown', () => { holding = true; press(); });
addEventListener('pointerup', release);

WhileAgent.onPlay(() => { if (S.mode === 'paused') { S.mode = 'countdown'; S.countdown = 1.5; } });
WhileAgent.onPause(() => { if (S.mode === 'run' || S.mode === 'countdown') S.mode = 'paused'; });

// ---------------------------------------------------------------- spawning
function spawn() {
  // Difficulty: faster, tighter and more varied the further you get.
  const d = S.dist / 1000;
  const r = Math.random();
  let kind;
  if (r < 0.18) kind = 'gem';
  else if (d > 1.5 && r < 0.32) kind = 'bird';
  else if (d > 0.8 && r < 0.48) kind = 'bush';
  else if (r < 0.7) kind = 'rock';
  else kind = 'crate';
  const k = KINDS[kind];
  track.push({ kind, x: W + 6, y: GY - k.h - (k.lift || 0), w: k.w, h: k.h, t: Math.random() * 3 });
  const airtime = 0.67 * S.speed;                         // distance covered by one full jump
  const minGap = k.harm ? airtime + 18 : 30;
  S.gap = minGap + Math.random() * Math.max(30, 150 - d * 25);
  if (k.harm && d > 2 && Math.random() < 0.2) S.gap = 14;  // occasional double obstacle late in a run
}

// ---------------------------------------------------------------- update
function update(dt) {
  S.t += dt; S.flash = Math.max(0, S.flash - dt);
  for (const c of clouds) { c.x -= (S.mode === 'run' ? S.speed : 10) * 0.15 * dt; if (c.x < -c.w) { c.x = W + 5; c.y = 8 + Math.random() * 35; } }
  if (S.mode === 'countdown') { S.countdown -= dt; if (S.countdown <= 0) S.mode = 'run'; return; }
  if (S.mode !== 'run') return;

  S.speed = Math.min(190, 80 + S.dist / 60);
  const dx = S.speed * dt;
  S.dist += dx; S.score += dx / 10;
  S.gap -= dx; if (S.gap <= 0) spawn();

  if (!fox.ground) { fox.vy += 900 * dt; fox.y += fox.vy * dt; if (fox.y >= GY) { fox.y = GY; fox.vy = 0; fox.ground = true; } }
  fox.frame += dt * S.speed / 8;

  const fx = PX + 2, fw = 9, fy = fox.y - 7, fh = 7;
  for (const o of track) {
    o.x -= dx; o.t += dt;
    if (o.kind === 'bird') o.y += Math.sin(o.t * 4) * 6 * dt;
    if (o.dead) continue;
    const k = KINDS[o.kind];
    const hit = fx < o.x + o.w - 1 && fx + fw > o.x + 1 && fy < o.y + o.h - 1 && fy + fh > o.y + 1;
    if (!hit) continue;
    if (k.pick) {
      o.dead = true; S.score += k.pick; sfxGem();
      parts.push({ x: o.x, y: o.y - 4, vy: -20, life: 0.8, text: `+${k.pick}` });
    } else if (k.harm) {
      S.mode = 'over'; S.overAt = S.t; S.flash = 0.25; sfxHit();
      const s = Math.floor(S.score);
      WhileAgent.reportProgress('runs', 1);
      if (s > S.best) { S.best = s; WhileAgent.store.set('best', s); S.newBest = true; } else S.newBest = false;
    }
  }
  track = track.filter((o) => o.x > -20 && !o.dead);
  for (const p of parts) { p.life -= dt; p.y += p.vy * dt; }
  parts = parts.filter((p) => p.life > 0);
}

// ---------------------------------------------------------------- draw
function draw() {
  const night = Math.min(1, S.dist / 12000);   // the day slowly turns to dusk on long runs
  const g = ctx.createLinearGradient(0, 0, 0, GY);
  g.addColorStop(0, mixc('#7cc8ff', '#3a3570', night)); g.addColorStop(1, mixc('#dff3ff', '#ff9f7a', night));
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, GY);
  ctx.fillStyle = '#ffe27a'; ctx.beginPath(); ctx.arc(255, 20 + night * 60, 8, 0, Math.PI * 2); ctx.fill();
  for (const c of clouds) { ctx.globalAlpha = 0.8; rect(c.x, c.y, c.w, 5, '#fff'); rect(c.x + 4, c.y - 3, c.w - 10, 4, '#fff'); ctx.globalAlpha = 1; }
  ctx.fillStyle = mixc('#5d9d7a', '#3a4a5a', night);
  const off = (S.dist * 0.2) % 400;
  for (let x = 0; x < W; x += 2) { const wx = x + off; ctx.fillRect(x, GY - (14 + Math.sin(wx / 31) * 7 + Math.sin(wx / 11) * 2), 2, 30); }
  rect(0, GY, W, H - GY, '#c9a46a'); rect(0, GY, W, 2, '#8a6a3a');
  const goff = S.dist % 24;
  for (let x = -goff; x < W; x += 24) { rect(x + 3, GY + 6, 3, 1, 'rgba(0,0,0,.18)'); rect(x + 14, GY + 12, 2, 1, 'rgba(0,0,0,.14)'); }

  for (const o of track) {
    const img = o.kind === 'bird' ? (Math.floor(o.t * 6) % 2 ? IMG.bird1 : IMG.bird2) : IMG[o.kind];
    ctx.drawImage(img, Math.round(o.x), Math.round(o.y + (KINDS[o.kind].pick ? Math.sin(o.t * 5) : 0)));
  }
  const img = !fox.ground ? IMG.jump : (S.mode === 'run' && Math.floor(fox.frame) % 2 ? IMG.run1 : IMG.run2);
  ctx.drawImage(img, PX, Math.round(fox.y - 8));
  ctx.font = 'bold 8px monospace'; ctx.textAlign = 'center';
  for (const p of parts) { ctx.fillStyle = '#ffd54a'; ctx.globalAlpha = Math.min(1, p.life * 2); ctx.fillText(p.text, Math.round(p.x), Math.round(p.y)); }
  ctx.globalAlpha = 1;
  if (S.flash > 0) { ctx.fillStyle = `rgba(255,255,255,${S.flash * 2})`; ctx.fillRect(0, 0, W, H); }

  const msg = S.mode === 'ready' ? (WhileAgent.playing ? 'press space to run' : 'waits for Claude to start working')
    : S.mode === 'over' ? (WhileAgent.playing ? `${S.newBest ? 'new best! ' : ''}space to run again` : 'run over')
    : S.mode === 'paused' ? '⏸ paused while Claude is idle'
    : S.mode === 'countdown' ? `ready… ${Math.ceil(S.countdown)}` : '';
  if (msg) {
    ctx.fillStyle = 'rgba(20,20,31,.7)'; ctx.fillRect(0, 50, W, 22);
    ctx.fillStyle = '#ffffff'; ctx.font = 'bold 9px monospace'; ctx.fillText(msg, W / 2, 64);
  }
  $('score').textContent = Math.floor(S.score);
  $('best').textContent = `best ${S.best}`;
}
function mixc(a, b, t) {
  const h = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
  const A = h(a), B = h(b);
  return `rgb(${A.map((v, i) => Math.round(lerp(v, B[i], t))).join(',')})`;
}

// ---------------------------------------------------------------- loop
function fit() {
  const s = Math.max(1, Math.floor(Math.min((innerWidth - 16) / W, (innerHeight - 60) / H) * 2) / 2);
  cv.style.width = `${W * s}px`; cv.style.height = `${H * s}px`;
}
WhileAgent.ready(() => { S.best = WhileAgent.store.get('best', 0); });
addEventListener('resize', fit); fit();
let last = performance.now();
function loop(now) { const dt = Math.min(0.05, (now - last) / 1000); last = now; update(dt); draw(); requestAnimationFrame(loop); }
if (new URLSearchParams(location.search).get('sim')) setInterval(() => { update(1 / 30); draw(); }, 33);
else requestAnimationFrame(loop);
