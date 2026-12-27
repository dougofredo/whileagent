// WhileAgent applet SDK v2. Include in an applet page:  <script src="/shell/sdk.js"></script>
//
// Applets run in a sandboxed frame: no cookies, no shared storage, no access to WhileAgent's
// controls. Everything goes through this SDK, and what an applet may receive is set by the
// "permissions" in its manifest.json ("storage", "agent-status").
//
//   WhileAgent.ready(() => ...)               saved data has arrived: start here
//   WhileAgent.onPlay((ctx) => ...)           time to play (alias: onWake). ctx = { elapsedSec, agent, project, sessions }
//   WhileAgent.onPause((reason) => ...)       stop now (alias: onSleep). reason: "done" | "input" | "idle" | "hidden" (window closed) | "home" (you went home)
//   WhileAgent.onAgentStatus((s) => ...)      live status: { state: "working"|"input"|"done"|"idle", agent, project, elapsedSec, sessions }
//                                             s.agents: every session, [{ agent, project, state: "working"|"input"|"done", last }]
//   WhileAgent.playing                        current state
//   WhileAgent.store.get(key, fallback) / .set(key, value)    saved per applet ("storage" permission)
//   WhileAgent.reportProgress(unit, count=1)  e.g. ("cards", 1): feeds the daily "time reclaimed" summary
//   WhileAgent.copy(text) -> Promise<bool>     put text on the clipboard ("clipboard" permission)
//   WhileAgent.sound(kind)                    a short sound: "tap" | "move" | "good" | "bad" | "win" | "lose".
//                                             Silent unless you turned on Settings → Game sounds.
//   WhileAgent.look / .onLook((look) => ...)  { theme: "dark"|"light", text: "normal"|"large", sounds }
//
// Light theme: the SDK sets <html data-theme="light"> and swaps the usual colour variables (--bg, --panel,
// --panel2, --line, --line2, --text, --dim, --faint and the accents). Use those variables, not fixed colours,
// and your applet follows. Large text: WhileAgent draws the whole applet 15% bigger (nothing to do here).
//
// Esc inside an applet hands control back to WhileAgent (hides the window / goes home).
// Opened on its own (not inside WhileAgent), an applet just plays and uses localStorage.
(function () {
  const inHost = window.parent !== window;
  const id = (location.pathname.match(/\/applets\/([^/]+)/) || [, 'applet'])[1];
  const hooks = { ready: [], play: [], pause: [], status: [], look: [] };
  let data = {}, isReady = false, copyN = 0;
  const copies = new Map();
  const post = (msg) => window.parent.postMessage({ whileagent: 1, ...msg }, '*');
  const fire = (k, arg) => hooks[k].forEach((f) => { try { f(arg); } catch (e) { console.error(e); } });

  const local = {   // standalone: plain localStorage
    get(key, fallback) { try { const v = localStorage.getItem(`whileagent:${id}:${key}`); return v === null ? fallback : JSON.parse(v); } catch (e) { return fallback; } },
    set(key, value) { try { localStorage.setItem(`whileagent:${id}:${key}`, JSON.stringify(value)); } catch (e) { /* full or blocked */ } },
  };
  const hosted = {  // inside WhileAgent: a copy sent by the shell, writes go back to it
    get(key, fallback) { return Object.prototype.hasOwnProperty.call(data, key) ? data[key] : fallback; },
    set(key, value) { data[key] = value; post({ type: 'store:set', key, value }); },
  };

  // ---- look: the theme and text size you chose in WhileAgent's Settings
  const LIGHT = 'html[data-theme=light]{color-scheme:light;--bg:#f6f5fb;--bg2:#eeedf6;--panel:#ffffff;--panel2:#ecebf6;' +
    '--line:#dcdbe9;--line2:#c3c1d8;--text:#1d1c2e;--dim:#5c5a7a;--faint:#8c8aa8;--sand:#d27600;--sand2:#a86c00;' +
    '--work:#0b7fb5;--ok:#168a48;--warn:#a86c00;--bad:#c93434;--gold:#a86c00;--you:#d27600;--you2:#a86c00;' +
    '--cpu:#3563c9;--due:#b86a00;--calm:#1a7fae;--accent:#c45f00;--mine:#a65f00;--given:#1d1c2e;--code:#f1f0f8;' +
    '--kw:#8a3fc1;--str:#3d7a1c;--num:#b35a00;--com:#8a89a6;--fn:#2f5fc8;--board:#dcdff0;--cell:#eceef8}';
  let look = { theme: 'dark', text: 'normal', sounds: false };
  function applyLook(l) {
    look = { theme: l && l.theme === 'light' ? 'light' : 'dark', text: l && l.text === 'large' ? 'large' : 'normal', sounds: !!(l && l.sounds) };
    const root = document.documentElement;
    if (!document.getElementById('whileagent-look')) {
      const st = document.createElement('style');
      st.id = 'whileagent-look';
      st.textContent = LIGHT;
      (document.head || root).appendChild(st);
    }
    root.dataset.theme = look.theme;
    W.look = look;
    fire('look', look);
  }

  // ---- sounds: made on the spot (Web Audio), quiet, and only when Game sounds is on
  let ac = null;
  const TONES = {   // [frequency, start, length] in Hz and seconds
    tap: [[660, 0, 0.05]], move: [[440, 0, 0.07]],
    good: [[660, 0, 0.09], [990, 0.08, 0.14]], bad: [[196, 0, 0.16], [165, 0.1, 0.18]],
    win: [[523, 0, 0.12], [659, 0.1, 0.12], [784, 0.2, 0.12], [1047, 0.3, 0.3]],
    lose: [[392, 0, 0.16], [330, 0.15, 0.16], [262, 0.3, 0.3]],
  };
  function sound(kind) {
    if (!look.sounds || !TONES[kind]) return;
    try {
      ac = ac || new (window.AudioContext || window.webkitAudioContext)();
      if (ac.state === 'suspended') ac.resume();
      const t0 = ac.currentTime + 0.01;
      for (const [f, at, len] of TONES[kind]) {
        const o = ac.createOscillator(), g = ac.createGain(), t = t0 + at;
        o.type = kind === 'bad' || kind === 'lose' ? 'triangle' : 'sine';
        o.frequency.value = f;
        g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.07, t + 0.01);
        g.gain.exponentialRampToValueAtTime(0.0001, t + len);
        o.connect(g).connect(ac.destination); o.start(t); o.stop(t + len + 0.02);
      }
    } catch (e) { /* no audio */ }
  }

  const W = {
    version: 2,
    look,
    sound,
    onLook(fn) { hooks.look.push(fn); },
    playing: !inHost,
    context: {},
    store: inHost ? hosted : local,
    ready(fn) { hooks.ready.push(fn); if (isReady) fn(); },
    onPlay(fn) { hooks.play.push(fn); if (W.playing && isReady) fn(W.context); },
    onPause(fn) { hooks.pause.push(fn); },
    onAgentStatus(fn) { hooks.status.push(fn); },
    copy(text) {
      text = String(text ?? '');
      if (!inHost) return navigator.clipboard.writeText(text).then(() => true, () => false);
      return new Promise((resolve) => { const n = ++copyN; copies.set(n, resolve); post({ type: 'copy', text, n }); setTimeout(() => { if (copies.delete(n)) resolve(false); }, 3000); });
    },
    reportProgress(unit, count = 1) {
      if (inHost && typeof unit === 'string' && Number.isFinite(count)) post({ type: 'progress', unit: unit.slice(0, 24), count });
    },
  };
  W.onWake = W.onPlay;
  W.onSleep = W.onPause;

  function becomeReady() {
    if (isReady) return;
    isReady = true;
    fire('ready');
    if (W.playing) fire('play', W.context);
  }

  addEventListener('message', (e) => {
    const m = e.data;
    if (!inHost || e.source !== window.parent || !m || m.whileagent !== 1) return;
    if (m.type === 'init') { data = m.storage || {}; W.context = m.context || {}; if (m.look) applyLook(m.look); becomeReady(); }
    if (m.type === 'look') applyLook(m.look);
    if (m.type === 'play') { W.context = m.context || W.context; if (!W.playing) { W.playing = true; if (isReady) fire('play', W.context); } }
    if (m.type === 'pause' && W.playing) { W.playing = false; fire('pause', m.reason); }
    if (m.type === 'status') fire('status', m.status);
    if (m.type === 'copied' && copies.has(m.n)) { copies.get(m.n)(!!m.ok); copies.delete(m.n); }
  });
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && inHost) { e.preventDefault(); post({ type: 'escape' }); } });

  window.WhileAgent = W;
  if (inHost) post({ type: 'ready', id });
  else setTimeout(becomeReady, 0);
})();
