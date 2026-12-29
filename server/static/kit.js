/* What every front end shares apart from its looks: drawing, pages, buttons.
   A style (server/static/styles/*.html) is a set of functions that return HTML for the present state of
   `amo` (core.js). The kit redraws them on every change and touches only what differs, so fields keep
   their text and CSS transitions run. Buttons say what they do in the HTML itself:

     <button data-go="player">            another page
     <button data-sheet="voices">         a sheet over the page
     <button data-do="length" data-arg="10">
     <textarea data-bind="text" data-enter="start">   the text is ui.text, Enter does "start"
     <input type="range" data-slide="level">           calls the action while it is moved            */
import amo from 'amo';

const escape = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
class Html { constructor(s) { this.s = s; } toString() { return this.s; } }
const flat = v => v instanceof Html ? v.s : Array.isArray(v) ? v.map(flat).join('') : v == null || typeof v === 'boolean' ? '' : escape(v);
export const html = (words, ...values) => new Html(words.reduce((a, w, i) => a + flat(values[i - 1]) + w));
export const raw = s => new Html(s); // for drawings of your own, never for text that someone typed
export const on = (yes, more = '') => raw(`aria-pressed="${!!yes}"${yes ? ' data-on' : ''}${more}`);

/* ---- words for time ---- */
export const clock = s => { s = Math.max(0, Math.round(s || 0)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, x = String(s % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`; };
export const today = () => { const d = new Date(); return { hour: d.getHours(), minute: d.getMinutes(), time: `${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`, date: `${d.getMonth() + 1} 月 ${d.getDate()} 日`, day: '星期' + '日一二三四五六'[d.getDay()] }; };
export const when = ms => {
  const d = new Date(ms), t = `${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`, days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(ms).setHours(0, 0, 0, 0)) / 864e5);
  return (days === 0 ? '今天' : days === 1 ? '昨天' : `${d.getMonth() + 1} 月 ${d.getDate()} 日`) + ' ' + t;
};
export const nightOf = s => { const [, m, d] = s.split('-'); return `${+m} 月 ${+d} 日`; };

/* ---- state of the page ---- */
const kept = (() => { try { return JSON.parse(sessionStorage.getItem('amo-ui')) || {}; } catch { return {}; } })();
export const ui = { view: 'home', sheet: null, text: kept.text || '', say: kept.say || '', notice: '', idle: false };
const keep = () => { try { sessionStorage.setItem('amo-ui', JSON.stringify({ text: ui.text, say: ui.say })); } catch { /* private window */ } };

/* ---- drawing: make `old` look like `fresh` ---- */
function match(old, fresh) {
  const a = [...old.childNodes], b = [...fresh.childNodes];
  b.forEach((y, i) => {
    const x = a[i];
    if (!x) old.append(y);
    else if (x.nodeType !== y.nodeType || x.nodeName !== y.nodeName || x.id !== y.id || (x.dataset && x.dataset.key !== y.dataset.key)) x.replaceWith(y);
    else if (x.nodeType !== 1) { if (x.data !== y.data) x.data = y.data; }
    else {
      for (const { name, value } of [...y.attributes]) if (x.getAttribute(name) !== value) x.setAttribute(name, value);
      for (const { name } of [...x.attributes]) if (!y.hasAttribute(name) && name !== 'open' && !name.startsWith('data-my-')) x.removeAttribute(name);
      if (!x.hasAttribute('data-own')) match(x, y); // data-own: the style looks after what is inside
    }
  });
  a.slice(b.length).forEach(x => x.remove());
}
function show(el, content, anew) {
  const t = document.createElement('template');
  t.innerHTML = flat(content);
  if (anew) el.replaceChildren(t.content); else match(el, t.content);
  el.querySelectorAll('[data-bind]').forEach(f => { const v = ui[f.dataset.bind] || ''; if (f.value !== v) f.value = v; });
  el.querySelectorAll('input[data-slide]').forEach(f => { if (f !== document.activeElement || anew) f.value = f.getAttribute('value'); });
}

let style = null, view, sheet, bar, note;
const root = document.documentElement;
export function redraw() {
  if (!style) return;
  if (ui.view === 'player' && !amo.now && ui.sheet !== 'sounds') { go('home', true); return; } // stopped from the lock screen, or the last sound was taken away
  const fresh = view.dataset.view !== ui.view;
  root.dataset.view = ui.view;
  const state = amo.now ? amo.now.state : 'none';
  if (state === 'playing' && root.dataset.state !== state) wake(); // the quiet screen counts from here, however long the writing took
  root.dataset.state = state;
  show(view, (style.views[ui.view] || style.views.home)(), fresh);
  if (fresh) { const first = !view.dataset.view; view.dataset.view = ui.view; view.scrollTop = 0; scrollTo(0, 0); if (!first) view.focus({ preventScroll: true }); }
  if (style.bar) show(bar, style.bar() || '');
  const s = ui.sheet && (style.sheets[ui.sheet] || SHEETS[ui.sheet]);
  if (s) {
    const first = sheet.dataset.sheet !== ui.sheet || !sheet.open;
    show(sheet, s(), first); sheet.dataset.sheet = ui.sheet;
    if (!sheet.open) sheet.showModal();
    if (first) sheet.scrollTop = 0;
  } else if (sheet.open) sheet.close();
  inform();
  if (style.after) style.after(fresh);
  move();
}
let told = '';
function inform() { // a short message, above everything, also above an open sheet; its words stay while it fades out
  const now = ui.notice && ui.notice + '|' + (ui.sheet || '');
  if (now === told) return;
  told = now;
  if (ui.notice) {
    note.innerHTML = flat(html`${ui.notice}${offer ? html`<button data-do="${offer.do}">${offer.name}</button>` : ''}`);
    if (note.showPopover) { if (note.matches(':popover-open')) note.hidePopover(); note.showPopover(); note.getBoundingClientRect(); }
  } else setTimeout(() => { if (!ui.notice) { note.textContent = ''; if (note.showPopover && note.matches(':popover-open')) note.hidePopover(); } }, 500);
  note.toggleAttribute('data-on', !!ui.notice);
}
let due = false;
const soon = () => { if (due) return; due = true; queueMicrotask(() => { due = false; redraw(); }); };

/* ---- values that move all the time, for the style sheet ----
   --at (0..1 of the track), --voice, --music (loudness now), --me, --amo (loudness in a call or while dictating) */
let moving = false;
const smooth = { voice: 0, music: 0, me: 0, amo: 0 };
function move() {
  if (moving) return;
  moving = true;
  const frame = () => {
    const n = amo.now, active = (n && n.state === 'playing') || (n && n.state === 'writing') || amo.call || amo.mic;
    const l = { ...amo.loud(), ...amo.callLevel() };
    if (amo.mic) l.me = amo.mic.level;
    for (const k in smooth) { smooth[k] += (l[k] - smooth[k]) * (l[k] > smooth[k] ? .35 : .12); root.style.setProperty('--' + k, smooth[k].toFixed(3)); }
    root.style.setProperty('--at', n && n.total ? Math.min(1, n.time / n.total).toFixed(5) : 0);
    if (style.frame) style.frame(smooth);
    if (active || Object.values(smooth).some(v => v > .01)) requestAnimationFrame(frame); else moving = false;
  };
  requestAnimationFrame(frame);
}

/* ---- pages and sheets ---- */
/* An open sheet is a step of its own for the browser's "back". Closed by a button, its entry stays behind as a spare one:
   the next page or sheet takes its place, and "back" passes over it. */
let spare = false;
const step = url => { history[spare ? 'replaceState' : 'pushState'](url ? null : { sheet: true }, '', url); spare = false; };
const shut = () => { if (ui.sheet) { ui.sheet = null; spare = true; } };
function arrive(name) {
  if (!style.views[name] || (name === 'player' && !amo.now) || (name === 'call' && !amo.call)) name = 'home';
  const was = ui.view;
  ui.view = name; shut();
  if (was === 'call' && name !== 'call' && amo.call) amo.endCall();
  if (was !== name && amo.mic) amo.mic.cancel();
  if (name === 'diary' && (!amo.diary.list || amo.diary.failed)) amo.loadDiary();
  amo.hush(); wake(); redraw();
}
const place = () => location.hash.slice(2) || 'home';
export function go(name, instead) { // instead: "back" does not return to the present page
  arrive(name);
  if (place() === ui.view) return;
  if (instead) { history.replaceState(null, '', '#/' + ui.view); spare = false; } else step('#/' + ui.view);
}
export const openSheet = name => { if (!ui.sheet) step(); ui.sheet = name; redraw(); };
export const closeSheet = () => { shut(); amo.hush(); redraw(); };
let noteTimer = 0, offer = null; // offer: {do, name}, a button in the message
export function tellUser(text, ms = 3600, button = null) { ui.notice = text; offer = button; clearTimeout(noteTimer); noteTimer = setTimeout(() => { ui.notice = ''; soon(); }, ms + text.length * 60); soon(); }

const SHEETS = { // the words matter more than the looks here; a style may still bring its own
  care: () => html`<h2>${amo.care.title}</h2><p>${amo.care.text}</p>
    <ul class="phones">${amo.care.lines.map(l => html`<li><a href="tel:${l.tel}"><b>${l.tel}</b><span>${l.name}</span></a></li>`)}</ul>
    <button data-do="close">先回到 Amo</button>`,
  driving: () => html`<h2>${amo.driving.title}</h2><p>${amo.driving.text}</p><button data-do="close">好</button>`,
  clear: () => html`<h2>清除全部数据？</h2><p>听过的冥想、聊天记录和日记都会删除，不能恢复。${amo.online ? '同一个网址的其他人也会看不到它们。' : ''}</p>
    <button data-do="clear" class="danger">全部清除</button><button data-do="close" autofocus>先不清除</button>`, // Enter must not clear anything
};

/* ---- what buttons can do ---- */
const playing = () => ui.view === 'player' && amo.now;
const either = (kind, id) => {
  const n = playing(), v = { [kind]: id && (n ? n.track : amo.prefs)[kind] !== id ? id : null };
  if (n) { amo.mix(v); return; }
  amo.set(v);
  if (ui.view === 'player' && v[kind]) amo.listen(); // the last sound was taken away, and here is another
};
/* The voice chosen in the sheet, when somebody else is speaking in the player: offer [data-do=again][data-arg=voice], and [data-do=voice-back] to leave it */
export const otherVoice = () => { const n = playing(), v = amo.voice; return n && n.kind === 'meditation' && v && (v.id !== n.track.voice || v.engine !== n.track.engine) ? v : null; };
let hearing = null; // dictation: the words that are still on their way
const hear = async key => { const t = await amo.dictate(); if (t) { ui[key] = (ui[key] ? ui[key] + ' ' : '') + t; keep(); redraw(); } };
const heard = async () => { if (!hearing) return; amo.unlock(); if (amo.mic) amo.mic.done(); await hearing; };
export const actions = {
  start: async () => { await heard(); const t = ui.text; if (await amo.make({ text: t })) { ui.text = ''; keep(); go('player'); } }, // with what is in ui.text; an empty field is fine
  idea: i => { const t = amo.ideas[+i].text; ui.text = ui.text === t ? '' : t; keep(); redraw(); }, // the same one again takes it away
  now: async i => { if (await amo.make({ text: amo.ideas[+i].text })) go('player'); }, // an idea, at once
  length: n => amo.set({ length: +n }),
  music: id => either('music', id), nature: id => either('nature', id), // tapping the chosen one again takes it away
  level: v => playing() ? amo.mix({ level: +v }) : amo.set({ level: +v }),
  'try-sound': id => amo.trySound(id), 'try-voice': key => amo.tryVoice(...key.split('/')),
  voice: key => { const [engine, id] = key.split('/'), e = amo.engineOf(engine); if (e.problem) { tellUser(e.problem); return; } amo.set({ engine, voices: { ...amo.prefs.voices, [engine]: id } }); },
  engine: id => { const e = amo.engineOf(id); if (e.problem) tellUser(e.problem, 6000, id === 'xiaozhi' ? { do: 'xiaozhi', name: '去激活' } : null); else amo.set({ engine: id }); },
  lang: v => amo.set({ lang: v }), theme: v => amo.set({ theme: v }),
  listen: async () => { // the chosen sounds alone; in the player: what has been playing goes on without the voice
    const t = playing() && amo.now.track;
    if (await amo.listen(t ? { music: t.music, nature: t.nature } : {})) go('player');
  },
  only: async id => { const s = amo.soundOf(id), o = { music: null, nature: null, [s.kind]: id }; if (await amo.listen(o)) go('player'); }, // this one alone
  minutes: n => playing() ? amo.timer(n) : amo.set({ minutes: +n }),
  toggle: () => amo.toggle(), stop: () => { amo.stop(); go('home'); },
  back: () => amo.skip(-15), forward: () => amo.skip(15), restart: () => { amo.seek(0); if (amo.now.state !== 'playing') amo.play(); },
  'voice-back': () => { const t = playing() && amo.now.track; if (t) amo.set({ engine: t.engine, voices: { ...amo.prefs.voices, [t.engine]: t.voice } }); closeSheet(); },
  save: id => amo.save(id || undefined), remove: id => { amo.remove(id); tellUser('删除了', 7000, { do: 'undo', name: '放回去' }); }, undo: () => { amo.undo(); tellUser('放回去了', 1600); }, open: async id => { if (await amo.open(id)) go('player'); },
  again: how => { // once more: shorter, longer, slower (longer pauses), the chosen voice, or the same
    const t = amo.now.track, L = amo.lengths, i = L.indexOf(t.length), v = amo.voice;
    if (how === 'voice' && v.id === t.voice && v.engine === t.engine) { openSheet('voices'); return; } // first choose another one
    const o = { shorter: { length: L[Math.max(0, i - 1)] }, longer: { length: L[Math.min(L.length - 1, i + 1)] }, slower: { slow: true }, voice: { engine: v.engine, voice: v.id } }[how] || {};
    closeSheet(); amo.again(o);
  },
  call: async () => { amo.startCall(); go('call'); }, hangup: () => amo.endCall(), mute: () => amo.mute(),
  send: async () => { await heard(); const t = ui.say; ui.say = ''; keep(); soon(); if (!await amo.say(t)) { ui.say = ui.say || t; keep(); soon(); } },
  dictate: key => { if (amo.mic) amo.mic.done(); else hearing = hear(key || 'text').finally(() => { hearing = null; }); }, // tap again: finished
  'dictate-cancel': () => amo.mic && amo.mic.cancel(),
  'talk-to-meditation': async () => { if (await amo.make({ text: '' })) go('player'); }, // the server knows what was just said
  diary: () => amo.writeDiary(), clear: () => { closeSheet(); amo.clear(); },
  close: closeSheet,
  xiaozhi: () => { open('/xiaozhi', '_blank'); },
  styles: () => { (window.parent === window ? window : window.top).location.href = '/styles'; }, // also from inside that page
};

/* ---- a quiet screen: after 12 s without a touch while it plays, <html data-idle>; the first touch only wakes it ---- */
let idleTimer = 0;
function wake() {
  clearTimeout(idleTimer);
  if (ui.idle) { ui.idle = false; delete root.dataset.idle; }
  idleTimer = setTimeout(() => { if (ui.view === 'player' && amo.now && amo.now.state === 'playing' && !amo.now.still && !ui.sheet) { ui.idle = true; root.dataset.idle = ''; } }, 12000);
}
const plainCall = () => {
  const c = amo.call; if (!c) return '';
  const is = c.muted ? '已静音，Amo 听不到你' : { connecting: '正在接通…', listening: '在听，直接说', speaking: '随时可以打断' }[c.state] || '';
  return html`<div class="kit-call"><p class="who">${(amo.engineOf(amo.prefs.engine) || {}).name || 'Amo'}　${clock(c.seconds)}</p><i class="light"></i><p class="amo">${c.amo}</p><p class="you">${c.you}</p>
    <p class="is" role="status">${is}</p><div><button data-do="mute" ${on(c.muted)}>${c.muted ? '取消静音' : '静音'}</button><button data-do="hangup">挂断</button></div></div>`;
};
const CALL_CSS = `.kit-call{position:fixed;inset:0;z-index:40;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:calc(env(safe-area-inset-top) + 28px) 28px calc(env(safe-area-inset-bottom) + 28px);text-align:center;color:#efe8db;background:rgba(6,9,14,.8);font:17px/1.7 "PingFang SC",system-ui,sans-serif}
.kit-call p{margin:0;max-width:30em}.kit-call .who,.kit-call .is{color:#b8b1a4;font-size:15px}.kit-call .light{width:92px;height:92px;margin:14px;border-radius:50%;background:radial-gradient(circle,#ffdca4 0,#f0b56a88 38%,transparent 70%);transform:scale(calc(.8 + var(--amo)*.9 + var(--me)*.45));opacity:calc(.5 + var(--amo)*.5)}
.kit-call .amo{font:300 24px/1.7 "Songti SC","PingFang SC",serif;min-height:3.4em}.kit-call .you{color:#c9c2b5;min-height:1.7em}.kit-call div{display:flex;gap:16px;margin-top:auto}.kit-call button{min-height:52px;min-width:112px;padding:0 22px;border:1px solid #efe8db55;border-radius:4px;background:#0000;color:inherit;font:inherit;cursor:pointer}.kit-call button:last-child{background:#a33327;border-color:#a33327}`;
let swallow = -Infinity; // when a touch only woke the screen: its click must do nothing

export function app(own) {
  style = { sheets: {}, ...own };
  Object.assign(actions, own.actions);
  if (!style.views.call) { // a home page without pages of its own: the call lies over its picture
    style.views.call = plainCall;
    const later = actions.later;
    actions.later = (name, b) => /通话/.test(name) ? actions.call() : /日记/.test(name) && amo.diary.busy ? tellUser('正在写今晚的日记') : later && later(name, b);
  }
  const need = (id, tag) => document.getElementById(id) || document.body.appendChild(Object.assign(document.createElement(tag), { id }));
  view = need('view', 'main'); bar = need('bar', 'footer'); sheet = need('sheet', 'dialog'); note = need('note', 'p');
  note.setAttribute('role', 'status'); note.setAttribute('popover', 'manual');
  document.head.append(Object.assign(document.createElement('style'), { textContent: CALL_CSS }));
  document.head.prepend(Object.assign(document.createElement('style'), { textContent: ':where(#note){display:block;inset:auto;margin:0;border:0;padding:0;width:auto;height:auto;color:inherit;background:none;overflow:visible}:where(#note button){pointer-events:auto;min-height:44px;margin:-12px -10px -12px 4px;padding:0 10px;border:0;background:none;font:inherit;color:inherit;text-decoration:underline;text-underline-offset:4px;cursor:pointer}' })); // a popover's own looks away; every rule of a style is stronger
  view.tabIndex = -1; // a new page takes the focus, so that a screen reader starts at its top
  addEventListener('pointerdown', e => { if (ui.idle) { swallow = performance.now(); e.preventDefault(); } wake(); }, true);
  addEventListener('keydown', () => wake(), true);
  addEventListener('pointermove', e => { if (e.pointerType === 'mouse' && ui.idle) wake(); });
  document.addEventListener('click', e => {
    if (performance.now() - swallow < 600) { swallow = -Infinity; e.preventDefault(); e.stopImmediatePropagation(); return; }
    if (e.target === sheet) { closeSheet(); return; } // beside the sheet
    const b = e.target.closest('[data-do],[data-go],[data-sheet]');
    if (!b || b.disabled || b.matches('dialog')) return;
    if (b.dataset.do) { const f = actions[b.dataset.do]; if (f) f(b.dataset.arg, b); else console.error('no action ' + b.dataset.do); }
    if (b.dataset.sheet) openSheet(b.dataset.sheet);
    if (b.dataset.go) go(b.dataset.go);
  }, true);
  document.addEventListener('input', e => {
    const { bind, slide } = e.target.dataset;
    if (bind) { ui[bind] = e.target.value; keep(); if (style.typed) style.typed(bind); }
    if (slide) actions[slide](e.target.value, e.target);
  });
  document.addEventListener('keydown', e => {
    const f = e.target.dataset && e.target.dataset.enter;
    if (f && e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); actions[f](e.target.dataset.arg); }
    if (e.key === ' ' && ui.view === 'player' && !e.target.closest('button,input,textarea,a')) { e.preventDefault(); amo.toggle(); }
  });
  sheet.addEventListener('cancel', e => { e.preventDefault(); closeSheet(); });
  const follow = () => { if (place() === ui.view) return; arrive(place()); if (place() !== ui.view) history.replaceState(null, '', '#/' + ui.view); };
  const entry = () => !!(history.state && history.state.sheet); // left behind by a sheet
  spare = entry();
  addEventListener('hashchange', follow);
  addEventListener('popstate', () => {
    const was = spare, open = ui.sheet;
    ui.sheet = null; spare = entry();
    if (place() !== ui.view) follow();
    else if (open) { amo.hush(); redraw(); }
    else if (was && !spare) history.back();
  });
  amo.on('change', soon);
  amo.on('notice', t => tellUser(t));
  amo.on('care', () => { if (ui.view === 'player' && !amo.now) go('home'); openSheet('care'); });
  amo.on('go', name => go(style.views[name] ? name : 'home', true));
  amo.on('driving', () => { go('home'); openSheet('driving'); });
  amo.on('call-ended', said => { if (ui.view === 'call') go(said.length && style.views.chat ? 'chat' : 'home', true); });
  arrive(place());
  if (place() !== ui.view) history.replaceState(null, '', '#/' + ui.view);
}
export default app;
