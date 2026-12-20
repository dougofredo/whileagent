'use strict';
// Flashcards applet: Leitner-style spaced repetition, a few cards per wait.
// Each card sits in a box 0-5. "Got it" moves it up a box, "again" sends it back to 0.
// Higher boxes come back after more reviews, so you see what you don't know yet most often.

const $ = (id) => document.getElementById(id);
const GAP = [1, 3, 7, 15, 30, 60];     // reviews to wait before showing a card again, per box
const NEW_PER_ROUND = 5;               // new cards introduced before revisiting known ones

let deck = null, deckId = null, progress = {}, review = 0, current = null, revealed = false;
let reversed = false, seenThisWait = 0;

async function loadDecks() {
  const ids = await (await fetch('decks/index.json')).json();
  for (const id of ids) {
    const d = await (await fetch(`decks/${id}.json`)).json();
    $('deck').add(new Option(`${d.icon || ''} ${d.name}`, id));
  }
  $('deck').value = WhileAgent.store.get('deck', ids[0]);
  await openDeck($('deck').value);
}
async function openDeck(id) {
  deckId = id; WhileAgent.store.set('deck', id);
  deck = await (await fetch(`decks/${id}.json`)).json();
  const saved = WhileAgent.store.get(`deck:${id}`, { progress: {}, review: 0 });
  progress = saved.progress; review = saved.review;
  next();
}
function save() { WhileAgent.store.set(`deck:${deckId}`, { progress, review }); }

function pick() {
  const cards = deck.cards.map((c, i) => ({ c, i, p: progress[i] }));
  const due = cards.filter((x) => x.p && review - x.p.last >= GAP[x.p.box] && x.i !== current?.i);
  const learning = cards.filter((x) => x.p && x.p.box < 2).length;
  const fresh = cards.filter((x) => !x.p);
  if (due.length) {
    due.sort((a, b) => a.p.box - b.p.box || a.p.last - b.p.last);
    return due[0];
  }
  if (fresh.length && learning < NEW_PER_ROUND) return fresh[0];
  // nothing due: revisit the least recently seen card
  const seen = cards.filter((x) => x.p && x.i !== current?.i).sort((a, b) => a.p.last - b.p.last);
  return seen[0] || fresh[0] || cards[0];
}
function next() {
  current = pick(); revealed = false;
  const front = reversed ? current.c.a : current.c.q;
  $('side').textContent = reversed ? deck.back : deck.front;
  $('q').textContent = front;
  $('a').textContent = reversed ? current.c.q : current.c.a;
  $('a').classList.add('hidden');
  const p = current.p;
  $('tag').textContent = !p ? '✨ new card' : p.box >= 4 ? '⭐ well known' : `box ${p.box}`;
  stats();
}
function stats() {
  const total = deck.cards.length;
  const known = Object.values(progress).filter((p) => p.box >= 3).length;
  $('fill').style.width = `${(known / total) * 100}%`;
  $('stats').textContent = `${known}/${total} learned · ${seenThisWait} this wait`;
}
function reveal() { if (!WhileAgent.playing) return; revealed = true; $('a').classList.remove('hidden'); }
function answer(good) {
  if (!WhileAgent.playing) return;
  if (!revealed) { reveal(); return; }
  const p = progress[current.i] || { box: 0, last: 0 };
  p.box = good ? Math.min(5, p.box + (current.p ? 1 : 2)) : 0;   // knowing a brand-new card skips a box
  p.last = review; review++;
  progress[current.i] = p; seenThisWait++;
  WhileAgent.reportProgress('cards', 1);
  save(); next();
}

$('card').onclick = reveal;
$('again').onclick = () => answer(false);
$('good').onclick = () => answer(true);
$('deck').onchange = (e) => openDeck(e.target.value);
$('flip').onclick = () => { reversed = !reversed; WhileAgent.store.set('reversed', reversed); next(); };
addEventListener('keydown', (e) => {
  if (e.target.tagName === 'SELECT') return;
  if (e.code === 'Space' || e.code === 'Enter') { e.preventDefault(); revealed ? answer(true) : reveal(); }
  else if (e.code === 'Digit1' || e.code === 'ArrowLeft') answer(false);
  else if (e.code === 'Digit2' || e.code === 'ArrowRight') answer(true);
});
WhileAgent.onPlay(() => document.body.classList.remove('paused'));
WhileAgent.onPause(() => { document.body.classList.add('paused'); seenThisWait = 0; });
WhileAgent.ready(() => { reversed = WhileAgent.store.get('reversed', false); loadDecks(); });
