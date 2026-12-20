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
//   WhileAgent.playing                        current state
//   WhileAgent.store.get(key, fallback) / .set(key, value)    saved per applet ("storage" permission)
//   WhileAgent.reportProgress(unit, count=1)  e.g. ("cards", 1): feeds the daily "time reclaimed" summary
//   WhileAgent.copy(text) -> Promise<bool>     put text on the clipboard ("clipboard" permission)
//
// Esc inside an applet hands control back to WhileAgent (hides the window / goes home).
// Opened on its own (not inside WhileAgent), an applet just plays and uses localStorage.
(function () {
  const inHost = window.parent !== window;
  const id = (location.pathname.match(/\/applets\/([^/]+)/) || [, 'applet'])[1];
  const hooks = { ready: [], play: [], pause: [], status: [] };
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

  const W = {
    version: 2,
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
    if (m.type === 'init') { data = m.storage || {}; W.context = m.context || {}; becomeReady(); }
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
