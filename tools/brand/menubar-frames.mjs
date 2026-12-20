// Renders the menu-bar icon (assets/brand/menubar-animated.svg) into PNG frames for macOS, because the
// menu bar can't play SVG animations. Same motion as the SVG: each dot fades and shrinks over 1.6 s,
// the right one 0.2 s behind. Frames are black on transparent ("template" images: macOS recolours them).
//   node tools/brand/menubar-frames.mjs      (needs Google Chrome)
// Writes plugin/app/icons/menubar.png (still) and menubar-0.png … menubar-7.png (36×36, for an 18 pt icon at 2x).
import { spawn } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
const root = join(dirname(fileURLToPath(import.meta.url)), '../..');
const svg = readFileSync(join(root, 'assets/brand/menubar-animated.svg'), 'utf8').replace(/<style>[\s\S]*?<\/style>/, '');
const FRAMES = 8, CYCLE = 1.6, DELAY = 0.2;
const ease = (x) => x * x * (3 - 2 * x);                       // close to CSS ease-in-out
function dot(t) {                                              // opacity, scale at time t (s), as in the SVG's keyframes
  const p = (((t % CYCLE) + CYCLE) % CYCLE) / CYCLE;
  const k = p < 0.45 ? ease(p / 0.45) : p <= 0.55 ? 1 : 1 - ease((p - 0.55) / 0.45);
  return [1 - 0.92 * k, 1 - 0.45 * k];
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--disable-gpu', '--remote-debugging-port=9351', `--user-data-dir=${process.env.TMPDIR || '/tmp'}/wa-frames-${Date.now()}`, 'about:blank'], { stdio: 'ignore' });
let ws; for (let i = 0; i < 40 && !ws; i++) { try { ws = (await (await fetch('http://127.0.0.1:9351/json')).json()).find((x) => x.type === 'page')?.webSocketDebuggerUrl; } catch {} if (!ws) await sleep(250); }
const sock = new WebSocket(ws); await new Promise((r) => (sock.onopen = r));
let id = 0; const pending = new Map();
sock.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d.result); pending.delete(d.id); } };
const send = (method, params = {}) => new Promise((r) => { pending.set(++id, r); sock.send(JSON.stringify({ id, method, params })); });
await send('Emulation.setDeviceMetricsOverride', { width: 36, height: 36, deviceScaleFactor: 1, mobile: false });
await send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
for (let f = -1; f < FRAMES; f++) {               // -1 = the still icon (both dots on), menubar.png
  const t = f * CYCLE / FRAMES, [lo, ls] = f < 0 ? [1, 1] : dot(t), [ro, rs] = f < 0 ? [1, 1] : dot(t - DELAY);
  const style = `<style>html,body{margin:0;background:transparent;color:#000}svg{width:36px;height:36px;display:block}
    .dot-left,.dot-right{transform-box:fill-box;transform-origin:center}
    .dot-left{opacity:${lo};transform:scale(${ls})}.dot-right{opacity:${ro};transform:scale(${rs})}</style>`;
  await send('Page.navigate', { url: 'data:text/html;base64,' + Buffer.from(style + svg).toString('base64') }); await sleep(250);
  const png = (await send('Page.captureScreenshot', { format: 'png', omitBackground: true })).data;
  writeFileSync(join(root, f < 0 ? 'plugin/app/icons/menubar.png' : `plugin/app/icons/menubar-${f}.png`), Buffer.from(png, 'base64'));
  console.log(`${f < 0 ? 'still' : 'frame ' + f}: left ${lo.toFixed(2)} right ${ro.toFixed(2)}`);
}
sock.close(); chrome.kill(); process.exit(0);
