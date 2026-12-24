// node tests/sdk_check.js: the applet SDK in a fake frame. Sounds are silent until "Game sounds" is on,
// and the light theme reaches the page.
const fs = require('fs');
const path = require('path');
const assert = require('assert');

const listeners = {};
let oscillators = 0;
const parent = { postMessage() {} };
const root = { dataset: {}, style: {} };
const head = { children: [], appendChild(x) { this.children.push(x); } };
class AudioContext {
  constructor() { this.currentTime = 0; this.state = 'running'; this.destination = {}; }
  createOscillator() { oscillators++; return { frequency: {}, connect: (g) => g, start() {}, stop() {} }; }
  createGain() { return { gain: { setValueAtTime() {}, exponentialRampToValueAtTime() {} }, connect: (d) => d }; }
}
const window = { parent, AudioContext };
global.window = window;
global.location = { pathname: '/applets/demo/index.html' };
global.document = { documentElement: root, head, getElementById: (id) => head.children.find((c) => c.id === id) || null, createElement: () => ({}) };
global.addEventListener = (type, fn) => { (listeners[type] = listeners[type] || []).push(fn); };
const deliver = (data) => listeners.message.forEach((fn) => fn({ source: parent, data: { whileagent: 1, ...data } }));

new Function(fs.readFileSync(path.join(__dirname, '../plugin/app/web/shell/sdk.js'), 'utf8'))();
const W = window.WhileAgent;
let looks = 0;
W.onLook(() => looks++);

deliver({ type: 'init', storage: {}, context: {}, look: { theme: 'light', text: 'normal', sounds: false } });
assert.strictEqual(root.dataset.theme, 'light', 'light theme set on <html>');
assert.ok(head.children.some((c) => c.id === 'whileagent-look' && c.textContent.includes('html[data-theme=light]')), 'light palette added');
W.sound('win');
assert.strictEqual(oscillators, 0, 'silent while Game sounds is off');

deliver({ type: 'look', look: { theme: 'dark', text: 'large', sounds: true } });
assert.strictEqual(root.dataset.theme, 'dark');
assert.deepStrictEqual(W.look, { theme: 'dark', text: 'large', sounds: true });
W.sound('win');
assert.strictEqual(oscillators, 4, 'win plays four notes');
W.sound('nonsense');
assert.strictEqual(oscillators, 4, 'unknown sounds are ignored');
assert.strictEqual(looks, 2, 'onLook fires on init and on change');
assert.strictEqual(head.children.length, 1, 'palette added once');
console.log('sdk ok');
