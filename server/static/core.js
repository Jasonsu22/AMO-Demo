/* Amo's engine: voices, meditations, background sounds, calls, chat, diary.
   There are no looks in here. A front end (server/static/styles/*.html) asks for things and draws
   what `amo` reports; every change is announced with one 'change' event.

   Sound. Whatever plays is one finished WAV, mixed here in the browser: the paragraphs of the voice
   at their times, the background underneath, a little softer while the voice speaks. A plain <audio>
   file plays on with the phone locked. While a meditation is being written its music already plays;
   as soon as the voice is there, a new version with the voice takes over at the same moment. */

const SR = 24000; // the rate the voices come in; soft music needs no more
const LEAD = 4; // seconds of music before the first words

/* ================= small things ================= */
const sleep = ms => new Promise(r => setTimeout(r, ms));
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const gainOf = decibel => 10 ** (decibel / 20);
const ease = u => .5 - .5 * Math.cos(Math.PI * clamp(u, 0, 1));
const stored = (key, value) => {
  try {
    if (value === undefined) return JSON.parse(localStorage.getItem(key));
    localStorage.setItem(key, JSON.stringify(value));
  } catch { /* private window: nothing is kept */ }
  return null;
};
const breathe = (() => { // lets the page draw between two pieces of work, also in a hidden tab
  const { port1, port2 } = new MessageChannel(), waiting = [];
  port1.onmessage = () => waiting.shift()();
  return () => new Promise(r => { waiting.push(r); port2.postMessage(0); });
})();

const ears = new Map();
function on(name, fn) {
  if (!ears.has(name)) ears.set(name, new Set());
  ears.get(name).add(fn);
  return () => ears.get(name).delete(fn);
}
const tell = (name, data) => { for (const fn of ears.get(name) || []) try { fn(data); } catch (e) { console.error(e); } };
const notice = text => tell('notice', text);
let due = false;
function changed() { // at most one 'change' per frame
  if (due) return;
  due = true;
  const go = () => { due = false; tell('change'); };
  if (document.hidden) setTimeout(go, 60); else requestAnimationFrame(go);
}

const AWAY = '连不上 Amo 的服务';
async function api(path, body, more) {
  const r = await fetch('/api/' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}), ...more }).catch(() => { throw new Error(AWAY); });
  if (r.status === 401) location.href = '/'; // an online copy with a password
  if (!r.ok) {
    let why = '';
    try { const j = await r.json(); why = j.detail || j.error || ''; } catch { /* no reason given */ }
    throw new Error(why || 'HTTP ' + r.status);
  }
  return r;
}

/* ================= choices, day and night ================= */
const asked = new URLSearchParams(location.search);
const before = () => { // what was chosen in the earlier front end
  const get = k => { try { return localStorage.getItem(k); } catch { return null; } }, voices = {};
  for (const e of ['doubao', 'aliyun', 'local']) if (get('amo-voice-' + e)) voices[e] = get('amo-voice-' + e);
  return { voices, engine: get('amo-live') || 'doubao', lang: get('amo-script-lang') || 'auto' };
};
const prefs = { engine: 'doubao', voices: {}, lang: 'auto', length: 10, music: 'moonlight', nature: null, level: 50, minutes: 30, theme: 'auto', ...(stored('amo-prefs') || before()) };
const late = (h = new Date().getHours()) => h >= 20 || h < 6;
const looksLate = () => asked.has('hour') ? late(+asked.get('hour')) : late(); // the pictures in styles.html show another hour than the clock
const isDark = () => {
  const t = asked.get('theme') || prefs.theme;
  return t === 'dark' || (t !== 'light' && (looksLate() || matchMedia('(prefers-color-scheme: dark)').matches));
};
const paint = () => { document.documentElement.dataset.theme = isDark() ? 'dark' : 'light'; };
let warming = 0;
function set(change) {
  Object.assign(prefs, change);
  stored('amo-prefs', prefs);
  if ('music' in change || 'nature' in change) { clearTimeout(warming); warming = setTimeout(warm, 1200); }
  paint();
  changed();
}
paint();
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { paint(); changed(); });
setInterval(() => { paint(); changed(); }, 20000); // the clock on the page, and nightfall

/* ================= engines, voices, sounds ================= */
const ABOUT = { doubao: ['豆包', '云端，回应最快'], aliyun: ['阿里云', '云端，会轻声附和'], local: ['本地', '在这台电脑上运行，内容不上传'], xiaozhi: ['小智', '通话时能替你开始冥想、放声音；冥想由豆包写和念'] };
const engines = []; // {id, name, about, problem, voices: [{engine, id, name, about, preview}]}
const sounds = []; // {id, kind: 'music' | 'nature', name, en, about, scene, loop, pad, url}
const soundOf = id => sounds.find(s => s.id === id) || null;
const engineOf = id => engines.find(e => e.id === id) || engines[0] || null;
function voiceOf(engine = prefs.engine, id) {
  const e = engineOf(engine);
  return e ? e.voices.find(v => v.id === (id || prefs.voices[e.id])) || e.voices[0] : null;
}
async function load() {
  const [a, b] = await Promise.all([fetch('/api/engines'), fetch('/assets/bgm/catalog.json', { cache: 'no-cache' })]);
  if (a.status === 401) location.href = '/';
  if (!a.ok || !b.ok) throw new Error('offline');
  const have = await a.json();
  for (const [id, [name, about]] of Object.entries(ABOUT)) if (have[id]) {
    engines.push({ id, name, about, problem: have[id].problem || '', voices: have[id].voices.map(v => ({ engine: id, id: v.id, name: v.zh, about: v.note.split(' ')[0], preview: v.preview })) });
  }
  for (const s of await b.json()) sounds.push({ ...s, name: s.zh, about: s.note, url: `/assets/bgm/${s.id}.m4a?v=${s.v || 1}` });
  const usable = engines.find(e => e.id === prefs.engine && !e.problem) || engines.find(e => !e.problem);
  if (usable) prefs.engine = usable.id;
  if (!soundOf(prefs.music)) prefs.music = prefs.music && (sounds.find(s => s.kind === 'music') || {}).id || null;
  if (!soundOf(prefs.nature)) prefs.nature = null;
}
let offline = false;
const ready = (async () => { // keeps asking until the service answers
  for (let wait = 2500; ; wait = Math.min(wait * 1.5, 20000)) try { await load(); offline = false; changed(); if (diary.failed) loadDiary(); return; } catch (e) {
    engines.length = sounds.length = 0;
    if (!offline) { offline = true; notice(AWAY + '，正在重试'); changed(); }
    await sleep(wait);
  }
})();
async function reachable() { // a tap right after the page has opened waits a little
  await Promise.race([ready, sleep(offline ? 0 : 8000)]);
  if (engines.length) return true;
  notice(AWAY + '，正在重试');
  return false;
}

let talk = ''; // the conversation the server remembers: a meditation picks up what was said tonight
const session = async () => talk || (talk = (await (await api('session')).json()).session);

/* ================= danger ================= */
const DANGER = /自杀|自尽|轻生|寻死|(?<!热得|笑得|馋得|困得)想死(?!你|他|她|我了)|想去死|去死算了|死了算了|不如死|死掉算|不想活|活够了|活不下去|活着没意思|活着没意义|没有活下去|结束(我的|自己的?)?(生命|一切|这一切|自己)|了结(自己|一切)|跳楼|跳河|割腕|割自己|伤害自己|弄伤自己|自残|自伤|遗书|(我|自己)(是|就是)个?累赘|消失了?(大家|他们|所有人|别人).{0,6}(更好|轻松)|再也不想醒|不想再醒|suicid|kill(ing)? myself|end(ing)? my (own )?life|tak(e|ing) my (own )?life|want(ed)? to die|wanna die|(don'?t|do not) want to (live|be alive|be here anymore|wake up)|end(ing)? it all|thinking about ending it|wish i (was|were) dead|better off (dead|without me)|(hurt|harm|cut)(t?ing)? myself|self[- ]?harm|no reason to live/i; // keep in step with amo/safety.py
const atRisk = text => DANGER.test(String(text || '').replace(/’/g, "'"));
const care = {
  title: '先找个人说说',
  text: '你刚才说的，比任何一段冥想都重要。如果有伤害自己的念头，现在就给下面的电话打过去，或者告诉身边信任的人。',
  lines: [{ tel: '12356', name: '全国心理援助热线' }, { tel: '18111', name: '香港 情绪通' }, { tel: '120', name: '内地急救' }, { tel: '999', name: '香港紧急求助' }],
};
const driving = { title: '先安全到家', text: '开车的时候不能听冥想，会让人犯困。先安全到家，Amo 等你。' };

/* ================= background sounds ================= */
const decode = (data, channels) => new OfflineAudioContext(channels, 1, SR).decodeAudioData(data);
function wav(frames, channels) {
  const v = new DataView(new ArrayBuffer(44)), size = frames * channels * 2, word = (at, s) => [...s].forEach((c, i) => v.setUint8(at + i, c.charCodeAt(0)));
  word(0, 'RIFF'); v.setUint32(4, 36 + size, true); word(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, channels, true);
  v.setUint32(24, SR, true); v.setUint32(28, SR * channels * 2, true); v.setUint16(32, channels * 2, true); v.setUint16(34, 16, true); word(36, 'data'); v.setUint32(40, size, true);
  return v.buffer;
}
function recent(map, key, make, most) { // the last few results of slow work
  const p = map.get(key) || make();
  map.delete(key); map.set(key, p);
  p.catch(() => map.delete(key));
  while (map.size > most) map.delete(map.keys().next().value);
  return p;
}
const loops = new Map(), beds = new Map();
const loopOf = id => recent(loops, id, async () => { // exactly one round of a sound: the file has a little more on both ends
  const s = soundOf(id), r = await fetch(s.url);
  if (!r.ok) throw new Error('sound ' + r.status);
  const b = await decode(await r.arrayBuffer(), 2), from = s.pad * SR, n = s.loop * SR;
  const side = c => { const x = new Float32Array(n); x.set(b.getChannelData(Math.min(c, b.numberOfChannels - 1)).subarray(from, from + n)); return x; };
  return { n, L: side(0), R: side(1) };
}, 2);
const warm = () => { for (const id of [prefs.music, prefs.nature]) if (soundOf(id)) loopOf(id).catch(() => {}); };
ready.then(() => addEventListener('pointerdown', warm, { once: true, capture: true })); // the first touch fetches the chosen sounds: they can then start with the tap on "start"
/* What lies under the voice: one music, one sound of nature, or both. It repeats without a seam. */
const bedOf = (music, nature) => recent(beds, `${music}+${nature}`, async () => {
  const [a, b] = await Promise.all([music && loopOf(music), nature && loopOf(nature)]);
  let bed = null;
  if (a && b) { // nature fills one round of the music; its end is blended into its beginning
    const n = a.n, x = 4 * SR, L = new Float32Array(n), R = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const j = i % b.n, left = n - i;
      let l = b.L[j], r = b.R[j];
      if (left <= x) {
        const k = (i - n) % b.n + b.n, p = Math.cos((1 - left / x) * Math.PI / 2), q = Math.sin((1 - left / x) * Math.PI / 2);
        l = l * p + b.L[k % b.n] * q; r = r * p + b.R[k % b.n] * q;
      }
      L[i] = a.L[i] * .85 + l * .55; R[i] = a.R[i] * .85 + r * .55;
    }
    bed = { n, L, R };
  } else if (a || b) bed = { ...(a || b) };
  if (bed) { // how loud it is, 20 times a second, for anything that moves with the music
    const step = SR / 20, c = bed.curve = new Float32Array(bed.n / step);
    for (let k = 0; k < c.length; k++) { let e = 0; for (let i = k * step; i < (k + 1) * step; i += 4) e += bed.L[i] ** 2 + bed.R[i] ** 2; c[k] = Math.sqrt(e / step * 2); }
    const top = c.slice().sort()[Math.floor(c.length * .95)] || 1;
    for (let k = 0; k < c.length; k++) c[k] = Math.min(1, c[k] / top);
  }
  return bed;
}, 2);
function piece(bed, from, frames, gain) { // samples of the bed, gain is a number or a function of seconds
  const x = new Int16Array(frames * 2), moving = typeof gain === 'function';
  let p = from % bed.n, g = moving ? 0 : gain;
  for (let i = 0; i < frames; i++) {
    if (moving && i % 240 === 0) g = gain((from + i) / SR);
    x[2 * i] = clamp(bed.L[p] * g, -1, 1) * 32767; x[2 * i + 1] = clamp(bed.R[p] * g, -1, 1) * 32767;
    if (++p === bed.n) p = 0;
  }
  return x;
}
/* Only sound, for hours: one round is calculated once and the file refers to it again and again. */
function longSound(bed, seconds, gain, fadeOut) {
  const frames = Math.round(seconds * SR), intro = 5 * SR, end = frames - Math.round(fadeOut * SR);
  if (!bed.round || bed.gain !== gain) { bed.round = new Blob([piece(bed, 0, bed.n, gain)]); bed.gain = gain; }
  const parts = [wav(frames, 2), piece(bed, 0, intro, t => gain * ease(t / 4))];
  for (let at = intro; at < end;) {
    const p = at % bed.n, n = Math.min(bed.n - p, end - at);
    parts.push(n === bed.n ? bed.round : bed.round.slice(p * 4, (p + n) * 4)); // 4 bytes a frame
    at += n;
  }
  if (frames > end) parts.push(piece(bed, end, frames - end, t => gain * ease((seconds - t) / fadeOut)));
  return new Blob(parts, { type: 'audio/wav' });
}

/* ================= one file from voice and background ================= */
const QUIET = -11, SPEAKING = -15; // the background in dB below its own level, in the pauses and under the voice
const bedGain = level => level <= 0 ? 0 : gainOf(QUIET + (level - 50) * .24);
const aloneGain = level => level <= 0 ? 0 : gainOf(-1 + (level - 50) * (level > 50 ? .1 : .4)); // only sound: the middle is as loud as it was made
function loudness(total, parts, fadeOut) { // of the background over time, 20 values a second
  const n = Math.ceil(total * 20) + 2, e = new Float32Array(n).fill(1), low = gainOf(SPEAKING - QUIET);
  parts.forEach((p, i) => {
    const next = parts[i + 1], end = p.at + p.d, to = next && next.at - end < 3.5 ? next.at : end; // no pumping in short gaps
    e.fill(low, clamp(Math.floor((p.at - 1.2) * 20), 0, n), clamp(Math.ceil((to + .4) * 20), 0, n));
  });
  let g = 1;
  for (let i = 0; i < n; i++) {
    g += (e[i] - g) * (e[i] < g ? .07 : .025); // down within a second, up within two
    e[i] = g * ease(i / 20 / 3) * (fadeOut ? ease((total - i / 20) / fadeOut) : 1);
  }
  return e;
}
async function bake({ total, bed, level, parts, fadeOut }) { // parts: [{at, d, pcm}]
  const frames = Math.round(total * SR), step = SR / 20, block = SR * 8, gain = bedGain(level), env = loudness(total, parts, fadeOut), out = [wav(frames, 2)];
  for (let from = 0; from < frames; from += block) {
    const n = Math.min(block, frames - from), x = new Float32Array(n * 2);
    if (bed && gain) {
      let p = from % bed.n;
      for (let i = 0; i < n; i++) {
        const u = (from + i) / step, k = u | 0, g = (env[k] + (env[k + 1] - env[k]) * (u - k)) * gain;
        x[2 * i] = bed.L[p] * g; x[2 * i + 1] = bed.R[p] * g;
        if (++p === bed.n) p = 0;
      }
    }
    for (const v of parts) {
      const s = Math.round(v.at * SR) - from, b = Math.min(n, s + v.pcm.length);
      for (let i = Math.max(0, s); i < b; i++) { const y = v.pcm[i - s] / 32768; x[2 * i] += y; x[2 * i + 1] += y; }
    }
    const y = new Int16Array(n * 2);
    for (let i = 0; i < y.length; i++) y[i] = clamp(x[i], -1, 1) * 32767;
    out.push(new Blob([y])); // out of the page's memory at once: half an hour is 170 MB
    await breathe();
  }
  return new Blob(out, { type: 'audio/wav' });
}

/* ================= the deck: two <audio> elements, so that a new version can take over ================= */
const HUSH = URL.createObjectURL(new Blob([wav(SR / 10, 1), new Int16Array(SR / 10)], { type: 'audio/wav' }));
const deck = {
  two: [new Audio(), new Audio()], k: 0, turn: 0, run: false,
  get el() { return this.two[this.k]; },
  get live() { return !!this.el.mine && !this.el.gone; }, // there is a file for the present wish
  get time() { return this.live ? this.el.currentTime : 0; },
  unlock() { // inside a tap: a phone then lets both start by themselves later
    for (const a of this.two) if (!a.src) { a.src = HUSH; a.play().catch(() => {}); }
  },
  calm(a) { clearInterval(a.fading); a.fading = 0; a.volume = 1; },
  leave(a, ms = 260) { // out within a moment (an iPhone ignores the volume and simply stops)
    clearInterval(a.fading);
    const v = a.volume, t = performance.now();
    a.fading = setInterval(() => {
      const u = (performance.now() - t) / ms;
      a.volume = Math.max(0, v * (1 - u));
      if (u >= 1) { a.pause(); this.calm(a); }
    }, 20);
  },
  async load(a, url, t) {
    a.src = url;
    await new Promise((ok, no) => {
      a.onloadedmetadata = ok; a.onerror = () => no(new Error('this browser cannot play the sound')); setTimeout(() => no(new Error('the sound did not load')), 9000);
    });
    a.currentTime = Math.min(t(), Math.max(0, a.duration - .05));
  },
  /* Another file. Without `at` it goes on where the old one is; a paused deck stays paused. */
  async put(blob, at) {
    const turn = ++this.turn, old = this.el, next = this.two[1 - this.k], url = URL.createObjectURL(blob), over = () => turn !== this.turn;
    const place = () => at === undefined ? this.time : at, drop = a => { if (a.mine) URL.revokeObjectURL(a.mine); };
    this.calm(next); next.pause(); drop(next); next.mine = url; next.gone = false;
    await this.load(next, url, place);
    if (over()) return;
    let started = true;
    if (this.run) started = await next.play().then(() => true, () => false);
    if (over()) return;
    if (!started && !old.paused && !old.fading) { // a locked phone may refuse a second player: the one that plays takes the file, with a short gap
      const t = place();
      drop(old); old.mine = url; old.gone = false; next.mine = ''; next.gone = true;
      await this.load(old, url, () => t);
      started = await old.play().then(() => true, () => false);
      if (over()) return;
    } else {
      if (started && at === undefined && this.live && !old.paused && Math.abs(old.currentTime - next.currentTime) > .04) next.currentTime = old.currentTime + .02;
      this.k = 1 - this.k;
      if (!old.paused) this.leave(old);
    }
    if (!started) { this.run = false; notice('点一下播放'); } // it is there, and waits for a tap
    else if (!this.run) this.el.pause();
    this.onstate();
  },
  play() {
    this.run = true;
    if (this.live) { this.calm(this.el); this.el.play().catch(e => { if (e.name === 'NotAllowedError') { this.run = false; this.onstate(); } }); }
    this.onstate();
  },
  pause() { this.run = false; if (!this.el.paused) this.leave(this.el, 180); this.onstate(); },
  stop() {
    this.turn++; this.run = false;
    for (const a of this.two) { a.gone = true; if (!a.paused) this.leave(a, 500); }
  },
  onstate() {}, ontime() {}, onend() {},
};
for (const a of deck.two) {
  const mine = fn => () => { if (a === deck.el && deck.live) fn(); };
  a.preload = 'auto';
  a.addEventListener('timeupdate', mine(() => deck.ontime()));
  a.addEventListener('ended', mine(() => { if (deck.run) { deck.run = false; deck.onend(); } }));
  // by the phone: a phone call, another app, headphones pulled out, the lock screen; and back again
  a.addEventListener('pause', mine(() => { if (deck.run && !a.ended && !a.fading) { deck.run = false; deck.onstate(); } }));
  a.addEventListener('playing', mine(() => { if (!deck.run && !a.fading && !a.paused) { deck.run = true; deck.onstate(); } }));
}
let lock = null;
function awake(yes) { // the screen may go dark once the finished file plays, not before
  awake.want = yes;
  if (yes && !lock && navigator.wakeLock) navigator.wakeLock.request('screen').then(l => { lock = l; l.addEventListener('release', () => { lock = null; }); if (!awake.want) l.release(); }).catch(() => {});
  if (!yes && lock) lock.release().catch(() => {});
}
document.addEventListener('visibilitychange', () => { if (!document.hidden && awake.want) awake(true); });
const route = type => { try { if (navigator.audioSession) navigator.audioSession.type = type; } catch { /* only on iPhones */ } };

/* ================= the player ================= */
/* now = null, or {kind: 'meditation' | 'sound', state: 'writing' | 'playing' | 'paused' | 'ended' | 'failed', since (when it was asked for),
   track, time, total (seconds; null = until it is stopped), line (index in track.segs, -1 before the first), speaking, done (0..1 of the voice)} */
let now = null, job = 0;
const inside = new WeakMap(); // what the front end need not see: {offset, placed, final, bed}
const my = () => inside.get(now);
deck.onstate = () => {
  if (!now) return;
  if (now.state !== 'failed') now.state = deck.run ? (now.kind === 'sound' || my().placed ? 'playing' : 'writing') : now.state === 'ended' ? 'ended' : 'paused';
  if (navigator.mediaSession) navigator.mediaSession.playbackState = deck.run ? 'playing' : 'paused';
  whereabouts();
  if (deck.run && (now.kind === 'sound' || my().final)) awake(false);
  changed();
};
deck.ontime = () => {
  if (!now) return;
  const t = deck.time, m = my();
  now.time = now.kind === 'meditation' && !m.placed ? 0 : clamp(t - m.offset, 0, now.total || Infinity);
  if (now.kind === 'meditation') {
    let k = -1;
    now.track.segs.forEach((s, i) => { if (i < m.placed && t >= s.at - .1) k = i; });
    now.line = k;
    now.speaking = k >= 0 && t < now.track.segs[k].at + now.track.segs[k].d;
  }
  changed();
};
deck.onend = () => { if (now && now.state !== 'failed') { now.state = 'ended'; now.time = now.total || 0; now.speaking = false; if (navigator.mediaSession) navigator.mediaSession.playbackState = 'paused'; changed(); tell('ended', now); } };

function whereabouts() { // the bar on the lock screen
  const s = navigator.mediaSession;
  if (s && s.setPositionState && now && now.total) try { s.setPositionState({ duration: now.total, position: clamp(now.time, 0, now.total), playbackRate: 1 }); } catch { /* not known here */ }
}
function label() { // on the lock screen
  if (!navigator.mediaSession || !now) return;
  navigator.mediaSession.metadata = new MediaMetadata({ title: now.track.title, artist: 'Amo' });
  const does = { play, pause, stop, seekbackward: () => skip(-15), seekforward: () => skip(15), seekto: e => seek(e.seekTime) };
  for (const [name, fn] of Object.entries(does)) try { navigator.mediaSession.setActionHandler(name, fn); } catch { /* not known here */ }
}

/* The file for the present state of things, and its place on the deck. One after the other. */
let queue = Promise.resolve(), wanted = 0;
function remix(at) {
  const mine = job, turn = ++wanted;
  return queue = queue.then(async () => {
    if (mine !== job || (turn !== wanted && at === undefined)) return;
    const t = now.track, m = my();
    let blob;
    m.bed = await bedOf(t.music, t.nature);
    if (mine !== job) return; // stopped meanwhile
    if (now.kind === 'sound') blob = longSound(m.bed, m.length, aloneGain(t.level), Math.min(60, m.length * .2));
    else if (!m.placed) { if (!m.bed || !bedGain(t.level)) return; blob = longSound(m.bed, 3600, bedGain(t.level), 5); }
    else {
      const parts = t.segs.slice(0, m.placed), last = parts[parts.length - 1], end = last.at + last.d;
      blob = await bake({ total: m.final ? m.offset + now.total : end + last.gap + 90, bed: m.bed, level: t.level, parts, fadeOut: m.final ? Math.max(6, Math.min(45, (m.offset + now.total - end) * .8)) : 0 });
    }
    if (mine === job) await deck.put(blob, at);
  }).catch(e => { console.error(e); if (mine === job) notice('声音没有放出来：' + e.message.slice(0, 60)); });
}

/* Time. Every paragraph asks for its own quiet afterwards (rest, from amo/session.py); breathing runs on
   a fixed clock (len). To reach the chosen length only the quiet is stretched or shortened, never the voice.
   What is left over at the end belongs to the background alone. The opening comes before the rest is
   written: what has its place already (at) keeps its quiet, the others share the time that is left. */
const english = line => !/[\u4e00-\u9fa5]/.test(line);
const spoken = text => { // seconds, before the sound is there
  const lines = text.split('\n');
  return lines.reduce((a, l) => a + (english(l) ? l.split(/\s+/).length * .41 : l.replace(/[^\u4e00-\u9fa5]/g, '').length * .26), 0) + 2.5 * (lines.length - 1);
};
function pace(t) {
  const T = t.length * 60, sleepy = t.purpose === 'sleep', d = s => s.d || spoken(s.t), open = t.segs.filter(s => s.at === undefined);
  t.tail = sleepy ? clamp(T * .08, 30, 90) : 9;
  const fixed = LEAD + t.segs.reduce((a, s) => a + (s.at !== undefined ? s.d + s.gap : s.len ? Math.max(s.len, d(s) + .3) : d(s)), 0), rest = open.reduce((a, s) => a + (s.len ? 0 : s.rest || 6), 0);
  const k = t.whole ? clamp((T - t.tail - fixed) / Math.max(1, rest), .55, t.length > 10 ? 2.6 : 1.9) : 1;
  for (const s of open) s.gap = s.len ? Math.max(.3, s.len - d(s)) : Math.max(1, (s.rest || 6) * k);
}
const lengthFrom = (t, i, at) => t.segs.slice(i).reduce((a, s) => a + (s.d || spoken(s.t)) + s.gap, at);
function setTotal(t, end) { // `end` is on the deck's clock, like offset
  const m = my(), least = end - m.offset + t.tail;
  now.total = t.purpose === 'sleep' ? Math.max(t.length * 60, least) : least;
}

async function speak(t, s) { // one paragraph as int16
  for (let n = 0; ; n++) try {
    const r = await api('tts', { engine: t.engine, voice: t.voice, text: s.t, part: s.part, slow: !!t.slow, awake: t.purpose === 'awake' });
    const x = (await decode(await r.arrayBuffer(), 1)).getChannelData(0), y = new Int16Array(x.length);
    for (let i = 0; i < x.length; i++) y[i] = clamp(x[i], -1, 1) * 32767;
    return y;
  } catch (e) { if (n > 1) throw e; await sleep(1200 * (n + 1)); } // one lost request must not cost the track
}
const hour = () => { const h = new Date().getHours(); return h < 5 ? '深夜' : h < 11 ? '早上' : h < 13 ? '中午' : h < 18 ? '下午' : h < 22 ? '晚上' : '深夜'; };
function readBetween(text) { // what a sentence says about where they are and what they want; the server picks the method
  const has = r => r.test(text), bed = late(), sleepy = /睡不着|失眠|想睡|入睡|睡觉|睡个|睡前|好好睡|can'?t sleep|fall asleep|insomnia|sleep better|help me sleep/i;
  if (has(/午休|午睡|眯一|小憩|\bnap\b/i)) return { goals: ['放松解压'], where: '午休小憩' };
  if (!has(sleepy) && has(/(地铁|公交|高铁|火车|飞机|车)(上|里)|挤地铁|路上|下班路|上班路|通勤|\bcommut|\bon (the|a|my) (train|bus|subway|metro|plane|way)\b/i) && !has(/明天|明早|昨天|刚才|今天.{0,8}(了|过)|怕|tomorrow|yesterday|this morning/i)) return { goals: ['平静下来'], where: '在路上' };
  if (!has(sleepy) && has(/专注|专心|集中|学习|写作业|focus|concentrat|study/i) && !has(/好累|压力|难过|烦/)) return { goals: ['集中注意力'], where: '刚忙完，坐一会儿' };
  const goals = has(/抱抱|难过|委屈|想哭|\bsad\b|lonely/i) ? ['抱抱自己'] : has(/自信|没信心|confiden/i) ? ['找回自信'] : [];
  if (has(sleepy) && (bed || !has(/昨晚|昨天|last night/i))) return { goals: goals.length ? goals : ['睡个好觉'], where: '躺在床上' };
  if (!bed && has(/躺(下|着|在|好)|床上|被窝|\bin bed\b|\blying\b/i) && !has(/躺平|昨晚|昨天|刚才|last night/i)) return { goals: goals.length ? goals : ['放松解压'], where: '午休小憩' }; // lying down in the daytime: no chair, no floor, but no good night either
  return bed ? { goals: goals.length ? goals : ['睡个好觉'], where: '躺在床上' } : { goals, where: '刚忙完，坐一会儿' };
}
const under = t => { const n = soundOf(t.nature), m = soundOf(t.music); return n && n.scene || m && m.scene || (n || m ? '' : 'none'); };
const short = text => { const s = text.replace(/\s+/g, ' ').trim(); return s.length > 18 ? s.slice(0, 17) + '…' : s; };

const TITLES = { scene: '去一个安静的地方', shuffle: '随机的小画面', outside: '先听听外面的声音', release: '收紧一点，再松开', heavy: '沉沉的，暖暖的', bodyscan: '慢慢走过身体', kind: '对自己好一点', allow: '让它待一会儿', steady: '你做到过的事', count: '从一数到十', eyesopen: '睁着眼睛歇一会儿' };

/* A new meditation. Call it from a tap: the sound starts later by itself. False = not made (danger). */
async function make(o = {}) {
  const text = String(o.text || '').trim().slice(0, 500);
  if (atRisk(text)) { tell('care'); return false; }
  endCall(); hush(); if (mic) mic.cancel(); deck.unlock(); route('playback');
  if (!await reachable()) return false;
  awake(true);
  const mine = ++job, v = voiceOf(o.engine, o.voice);
  if (o.length) set({ length: +o.length });
  const t = {
    id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6), created: Date.now(), saved: false, text, title: text ? short(text) : late() ? '今晚的冥想' : '一段冥想',
    length: prefs.length, slow: !!o.slow, engine: v.engine, voice: v.id, voiceName: v.engine === 'xiaozhi' ? voiceOf('doubao', engineOf('doubao').voices[0].id).name : v.name, music: prefs.music, nature: prefs.nature, level: prefs.level, segs: [] };
  now = { kind: 'meditation', state: 'writing', since: Date.now(), track: t, time: 0, total: t.length * 60, line: -1, speaking: false, done: 0 };
  inside.set(now, { offset: 0, placed: 0, final: false });
  deck.stop(); deck.run = true;
  label(); changed(); remix(0);
  (async () => {
    if (o.script) { Object.assign(t, JSON.parse(JSON.stringify(o.script))); t.whole = true; pace(t); await voice(t, mine); return; }
    const answers = { ...readBetween(text), note: text, len: t.length, slow: t.slow, when: hour(), bg: under(t) };
    const w = o.written || write({ engine: t.engine, answers, lang: prefs.lang, session: talk, stream: true });
    writers.set(t, w);
    let speaking = null;
    for await (const p of partsOf(w, mine)) { // the opening, then the rest
      if (mine !== job) return;
      const first = !t.segs.length;
      t.segs.push(...p.segs.map(s => ({ ...s }))); t.whole = !first;
      if (first) {
        Object.assign(t, { lang: p.lang, purpose: p.purpose, technique: p.technique, about: p.about, scene: p.scene });
        if (!text) { t.title = TITLES[p.technique] || t.title; label(); }
        if (p.bg === 'none' && t.nature) { t.nature = null; remix(); } // not the sea for someone who fears water
      }
      pace(t); changed();
      if (!speaking) { speaking = voice(t, mine); speaking.catch(() => {}); }
    }
    if (mine !== job) return;
    if (!t.segs.length) throw new Error('no script');
    if (!t.whole) { t.whole = true; pace(t); changed(); } // it came in one piece
    await speaking;
  })().catch(e => {
    if (mine !== job) return;
    if (e.message === 'crisis' || e.message === 'driving') { stop(); tell(e.message === 'crisis' ? 'care' : 'driving'); return; }
    console.error(e); awake(false); now.state = 'failed'; now.why = e.message.slice(0, 120); if (/^[\u4e00-\u9fa5]/.test(now.why)) notice(now.why); changed();
  });
  return true;
}
/* What the server writes: for the track that asked, and for the same words in another voice that is chosen meanwhile */
const writers = new WeakMap(); // track → {parts, done, error}
function write(ask) {
  const w = { parts: [], done: false, error: null };
  (async () => {
    for await (const p of jsonLines(await api('script', ask))) { if (p.error) throw new Error(p.error); w.parts.push(p); }
  })().catch(e => { w.error = e; }).finally(() => { w.done = true; });
  return w;
}
async function* partsOf(w, mine) {
  for (let i = 0; mine === job; await sleep(60)) {
    while (i < w.parts.length) yield w.parts[i++];
    if (w.error) throw w.error;
    if (w.done) return;
  }
}
async function* jsonLines(r) {
  const reader = r.body.getReader(), words = new TextDecoder();
  let rest = '';
  for (;;) {
    const { done, value } = await reader.read(), lines = (rest += words.decode(value, { stream: !done })).split('\n');
    rest = done ? '' : lines.pop();
    for (const l of lines) if (l.trim()) yield JSON.parse(l);
    if (done) return;
  }
}
/* The paragraphs are voiced side by side. The first two begin, the rest joins in a pause. */
async function voice(t, mine) {
  const m = my(), on = () => mine === job && now.state !== 'failed';
  let next = 0, lost = 0;
  const have = () => { let k = 0; while (k < t.segs.length && t.segs[k].pcm) k++; return k; };
  const work = async () => {
    while (on()) {
      if (next >= t.segs.length) { if (t.whole) return; await sleep(120); continue; } // still being written
      const s = t.segs[next++];
      try { s.pcm = await speak(t, s); } catch (e) { s.pcm = new Int16Array(0); lost++; console.error(e); }
      if (mine !== job) return;
      s.d = s.pcm.length / SR; now.done = t.segs.filter(x => x.pcm).length / t.segs.length * (t.whole ? 1 : .4); changed();
    }
  };
  const all = Promise.all(Array.from({ length: t.engine === 'local' ? 1 : 5 }, work));
  while (!m.final) {
    if (!on()) return;
    const N = t.segs.length, k = have(), last = t.segs[m.placed - 1], all = t.whole && k === N;
    if (lost > 2 && lost > N / 3) throw new Error('voice');
    const enough = all || k >= Math.min(2, N) && (!last || last.at + last.d + last.gap - deck.time < 9);
    if (k <= m.placed || !enough || (last && now.speaking)) { await sleep(200); continue; }
    let at = Math.max(last ? last.at + last.d + last.gap : 0, deck.time + 2.2);
    if (!last) m.offset = at - LEAD;
    for (let i = m.placed; i < k; i++) { t.segs[i].at = at; at += t.segs[i].d + t.segs[i].gap; }
    const end = t.segs[k - 1];
    if (t.whole) setTotal(t, all ? end.at + end.d : lengthFrom(t, k, at) - t.segs[N - 1].gap);
    m.placed = k; m.final = all;
    await remix();
  }
  await all;
  if (mine !== job) return;
  t.lost = lost; await keepTrack(t);
}

/* A finished one again: its voice is on this device, only the mix is made anew. */
async function open(id) {
  const t = library.find(x => x.id === id);
  if (!t) return false;
  endCall(); hush(); if (mic) mic.cancel(); deck.unlock(); route('playback');
  const mine = ++job;
  deck.stop(); deck.run = true;
  now = { kind: 'meditation', state: 'writing', since: Date.now(), track: t, time: 0, total: t.total || t.length * 60, line: -1, speaking: false, done: 1 };
  inside.set(now, { offset: 0, placed: 0, final: true });
  label(); changed();
  try {
    if (!t.segs[0].pcm) {
      const all = new Int16Array(await (await store('voices', 'readonly', o => o.get(t.id))).arrayBuffer());
      let at = 0;
      for (const s of t.segs) { s.pcm = all.slice(at, at + s.n); at += s.n; }
    }
    if (mine !== job) return true;
    pace(t);
    let at = LEAD;
    for (const s of t.segs) { s.at = at; at += s.d + s.gap; }
    setTotal(t, at - t.segs[t.segs.length - 1].gap);
    my().placed = t.segs.length;
    remix(0);
  } catch (e) { console.error(e); if (mine === job) { stop(); notice('这一段的声音不在这台设备上了'); } }
  return true;
}
/* Only sound. minutes 0 = until it is stopped */
async function listen(o = {}) {
  endCall(); hush(); if (mic) mic.cancel(); deck.unlock(); route('playback');
  if (!await reachable()) return false;
  const music = 'music' in o ? o.music : prefs.music, nature = 'nature' in o ? o.nature : prefs.nature, minutes = 'minutes' in o ? +o.minutes : prefs.minutes;
  if (!music && !nature) { notice('先选一种声音'); return false; }
  set({ music, nature, minutes });
  job++; deck.stop(); deck.run = true;
  const t = { id: 'sound', music, nature, level: prefs.level, title: [music, nature].filter(Boolean).map(id => soundOf(id).name).join(' · ') };
  now = { kind: 'sound', state: 'playing', since: Date.now(), track: t, time: 0, total: minutes ? minutes * 60 : null, line: -1, speaking: false, done: 1 };
  inside.set(now, { offset: 0, placed: 0, final: true, length: minutes ? minutes * 60 : 8 * 3600 });
  label(); changed(); remix(0);
  return true;
}

function play() {
  if (!now) return;
  hush(); deck.unlock(); route('playback');
  if (now.state === 'failed') { again(); return; }
  if (now.state === 'ended') {
    if (now.kind === 'sound') { listen(now.track); return; }
    now.state = 'paused'; deck.el.currentTime = my().offset;
  }
  deck.play();
}
const pause = () => { if (now) deck.pause(); };
const toggle = () => { if (now) deck.run && now.state !== 'failed' ? pause() : play(); };
function stop() { job++; deck.stop(); now = null; awake(false); if (navigator.mediaSession) navigator.mediaSession.playbackState = 'none'; changed(); }
function seek(seconds) {
  if (!now || !deck.live) return;
  const m = my(), last = now.kind === 'meditation' && now.track.segs[m.placed - 1];
  if (now.kind === 'meditation' && !m.placed) return;
  const there = (deck.el.duration || 0) - m.offset - 1; // the file with the rest may still be on its way
  const end = Math.max(0, Math.min(there, m.final ? (now.total || m.length) - 1 : last.at + last.d - m.offset)); // not into what is still being voiced
  if (now.state === 'ended') now.state = 'paused';
  deck.el.currentTime = m.offset + clamp(seconds, 0, end);
  deck.ontime(); whereabouts();
}
const skip = seconds => now && seek(now.time + seconds);
/* Another background or another level, while it plays. Also remembered for next time. */
let later = 0;
function mix(change) {
  set(change);
  if (!now) return;
  Object.assign(now.track, change);
  if (now.kind === 'sound') {
    if (!now.track.music && !now.track.nature) { stop(); return; }
    now.track.title = [now.track.music, now.track.nature].filter(Boolean).map(id => soundOf(id).name).join(' · ');
    label();
  } else if (library.includes(now.track)) saveMeta(now.track);
  clearTimeout(later); later = setTimeout(() => remix(), 'level' in change ? 250 : 0);
  changed();
}
/* Only sound: how much longer, from now */
function timer(minutes) {
  set({ minutes: +minutes });
  if (!now || now.kind !== 'sound') return;
  now.total = +minutes ? now.time + minutes * 60 : null;
  my().length = now.total || 8 * 3600;
  remix();
}
/* The same wish once more: {length}, {slow: true}, {text}, or another {engine, voice} for the same words */
function again(o = {}) {
  const t = now && now.kind === 'meditation' && now.track;
  if (!t) return false;
  const w = writers.get(t);
  const script = o.voice && (t.whole || !w) && t.segs.length ? { segs: t.segs.map(({ t: words, part, kind, rest, len, breath }) => ({ t: words, part, kind, rest, len, breath })), lang: t.lang, purpose: t.purpose, technique: t.technique, about: t.about, scene: t.scene } : null;
  const written = o.voice && !script && w && !w.error ? w : null; // the rest of the words is still on its way
  return make({ text: t.text, length: t.length, slow: t.slow, engine: t.engine, voice: t.voice, script, written, ...o });
}

/* How loud the voice and the music are at this moment, 0 to 1, and the outline of the whole voice */
function loud() {
  if (now && now.still) return now.still;
  if (!now || !deck.run) return { voice: 0, music: 0 };
  const m = my(), t = deck.time, s = now.track.segs && now.track.segs[now.line];
  let voice = 0;
  if (s && s.pcm && now.speaking) { const a = Math.max(0, Math.round((t - s.at) * SR)), b = Math.min(s.pcm.length, a + 1200); for (let i = a; i < b; i += 4) voice += (s.pcm[i] / 32768) ** 2; voice = Math.min(1, Math.sqrt(voice / 300) * 5); }
  return { voice, music: m.bed ? m.bed.curve[Math.floor(t * 20) % m.bed.curve.length] : 0 };
}
function outline(n) { // n values 0..1 over the whole length; pauses are 0
  const o = new Float32Array(n);
  if (!now || !now.track.segs || !now.total) return o;
  for (const s of now.track.segs) if (s.pcm && s.at !== undefined) {
    const from = s.at - my().offset, step = now.total / n;
    for (let k = Math.max(0, Math.floor(from / step)); k < n && k * step < from + s.d; k++) {
      const a = Math.max(0, Math.round((k * step - from) * SR)), b = Math.min(s.pcm.length, Math.round(((k + 1) * step - from) * SR));
      let e = 0, c = 0;
      for (let i = a; i < b; i += 16) { e += (s.pcm[i] / 32768) ** 2; c++; }
      if (c) o[k] = Math.max(o[k], Math.min(1, Math.sqrt(e / c) * 6));
    }
  }
  return o;
}

/* ================= the library: on this device ================= */
const base = new Promise((res, rej) => {
  try {
    const r = indexedDB.open('amo', 1);
    r.onupgradeneeded = () => { r.result.createObjectStore('tracks', { keyPath: 'id' }); r.result.createObjectStore('voices'); };
    r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error);
  } catch (e) { rej(e); }
});
base.catch(() => {});
const store = (name, mode, fn) => base.then(d => new Promise((res, rej) => { const r = fn(d.transaction(name, mode).objectStore(name)); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); }));
const library = []; // newest first; the last 12 are kept, and everything saved
const plain = t => ({ ...t, segs: t.segs.map(({ pcm, ...s }) => ({ ...s, n: pcm ? pcm.length : s.n })) });
const saveMeta = t => store('tracks', 'readwrite', o => o.put(plain(t))).catch(() => {});
const erase = t => Promise.all([store('voices', 'readwrite', o => o.delete(t.id)), store('tracks', 'readwrite', o => o.delete(t.id))]).catch(() => {});
const libraryReady = store('tracks', 'readonly', o => o.getAll()).then(all => {
  all.filter(t => t.gone).forEach(erase); // deleted shortly before the page was closed
  library.push(...all.filter(t => !t.gone).sort((a, b) => b.created - a.created)); changed();
}).catch(() => {});
async function keepTrack(t) {
  await libraryReady;
  for (const s of t.segs) s.n = s.pcm.length;
  const start = t.segs[0].at, last = t.segs[t.segs.length - 1];
  t.total = Math.max(now && now.track === t ? now.total : 0, last.at + last.d - start + LEAD);
  library.unshift(t);
  try {
    await store('voices', 'readwrite', o => o.put(new Blob(t.segs.map(s => s.pcm)), t.id));
    await saveMeta(t);
  } catch { /* full or private: it still plays until the page is closed */ }
  for (const old of library.filter(x => !x.saved).slice(12)) { library.splice(library.indexOf(old), 1); erase(old); }
  changed();
}
function save(id = now && now.track.id, yes) {
  const t = library.find(x => x.id === id) || (now && now.track.id === id && now.track);
  if (!t) return;
  t.saved = yes === undefined ? !t.saved : yes;
  if (library.includes(t)) saveMeta(t);
  changed();
}
function rename(id, title) { const t = library.find(x => x.id === id); if (t && title.trim()) { t.title = title.trim().slice(0, 40); saveMeta(t); changed(); } }
let gone = null; // the one deleted last: undo() brings it back for a few seconds
const forget = () => { if (gone) { clearTimeout(gone.timer); erase(gone.t); gone = null; } };
function remove(id) {
  const at = library.findIndex(x => x.id === id);
  if (at < 0) return;
  const [t] = library.splice(at, 1);
  if (now && now.track.id === id) stop();
  forget();
  gone = { t, at, timer: setTimeout(forget, 9000) };
  store('tracks', 'readwrite', o => o.put({ ...plain(t), gone: true })).catch(() => {});
  changed();
}
function undo() {
  if (!gone) return;
  clearTimeout(gone.timer); library.splice(gone.at, 0, gone.t); saveMeta(gone.t); gone = null;
  changed();
}

/* ================= a taste of a voice or a sound ================= */
const sampler = new Audio();
let trying = null, wasOn = false, cut = 0;
function hush() { clearTimeout(cut); if (!trying) return; trying = null; sampler.pause(); if (wasOn) { wasOn = false; deck.play(); } changed(); }
function taste(key, url, at, seconds) {
  if (trying === key) { hush(); return; }
  const on = wasOn || deck.run; trying = null; hush();
  if (deck.run) deck.pause();
  wasOn = on; trying = key; route('playback');
  sampler.src = url; sampler.volume = 1;
  sampler.onloadedmetadata = () => { if (at) sampler.currentTime = at; };
  sampler.onended = sampler.onerror = () => { if (trying === key) hush(); };
  sampler.play().catch(() => { if (trying === key) hush(); });
  if (seconds) cut = setTimeout(() => { if (trying === key) hush(); }, seconds * 1000);
  changed();
}
const tryVoice = (engine, id) => { if (engine === 'xiaozhi') { notice('小智的声音在 xiaozhi.me 的控制台里选'); return; } const v = voiceOf(engine, id); taste(engine + '/' + id, v.preview); };
const trySound = id => { const s = soundOf(id); taste(id, s.url, s.pad, 20); };

/* ================= microphone: 16 kHz int16, 20 ms blocks ================= */
let context = null;
const audio = () => { context ||= new (window.AudioContext || window.webkitAudioContext)(); if (context.state !== 'running') context.resume(); return context; };
const WORKLET = `registerProcessor("mic16k",class extends AudioWorkletProcessor{
  constructor(){super();this.r=sampleRate/16000;this.p=0;this.a=0;this.n=0;this.o=new Int16Array(320);this.k=0}
  process(i){const x=i[0][0];if(!x)return true;for(const v of x){this.a+=v;this.n++;this.p++;
    if(this.p>=this.r){this.p-=this.r;this.o[this.k++]=Math.max(-1,Math.min(1,this.a/this.n))*32767;this.a=0;this.n=0;
      if(this.k===320){this.port.postMessage(this.o.slice().buffer);this.k=0}}}return true}})`;
let worklet = null;
async function openMic(onBlock) {
  const ctx = audio();
  if (!navigator.mediaDevices) throw new Error('这个网址不能用麦克风，请用 https 或 localhost 打开');
  route('play-and-record');
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  const off = () => stream.getTracks().forEach(t => t.stop());
  try {
    if (!worklet) { const u = URL.createObjectURL(new Blob([WORKLET], { type: 'text/javascript' })); worklet = ctx.audioWorklet.addModule(u).finally(() => URL.revokeObjectURL(u)); worklet.catch(() => { worklet = null; }); }
    await worklet;
  } catch (e) { off(); throw e; }
  const src = ctx.createMediaStreamSource(stream), node = new AudioWorkletNode(ctx, 'mic16k', { numberOfOutputs: 1 });
  node.port.onmessage = e => onBlock(e.data); src.connect(node); node.connect(ctx.destination);
  return () => { node.port.onmessage = null; src.disconnect(); node.disconnect(); off(); route('playback'); };
}
const volumeOf = block => { const a = new Int16Array(block); let s = 0; for (const v of a) s += v * v; return Math.min(1, Math.sqrt(s / a.length) / 32768 * 6); };
const micProblem = e => e && e.name === 'NotAllowedError' ? '没有麦克风权限，请在浏览器里允许' : e && e.name === 'NotFoundError' ? '没有找到麦克风' : e && e.message || '麦克风打不开';

/* Dictation. mic = null, or {state: 'opening' | 'listening' | 'thinking', level, done(), cancel()}. Resolves with the words, '' when there are none. */
let mic = null;
function dictate() {
  if (mic) { mic.done(); return Promise.resolve(''); }
  if (deck.run) deck.pause();
  hush();
  return new Promise(resolve => {
    const blocks = [];
    let close = null, over = false, heard = 0, quiet = 0;
    const finish = async send => {
      if (over) return;
      over = true;
      if (close) close();
      let text = '';
      if (send && heard) {
        me.state = 'thinking'; me.level = 0; changed();
        const pcm = new Int16Array(blocks.length * 320);
        blocks.forEach((b, i) => pcm.set(new Int16Array(b), i * 320));
        try { text = (await (await api('asr?engine=' + prefs.engine, null, { headers: { 'Content-Type': 'application/octet-stream' }, body: pcm.buffer })).json()).text.trim(); } catch (e) { notice('没能转成文字：' + e.message.slice(0, 60)); }
        if (mic !== me) text = '';
      }
      if (mic === me) { if (send && !text) notice('没听清，再试一次'); mic = null; }
      changed(); resolve(text);
    };
    const me = mic = { state: 'opening', level: 0, done: () => finish(true), cancel: () => { finish(false); if (mic === me) mic = null; changed(); } };
    changed();
    openMic(b => {
      if (over) return;
      blocks.push(b); me.level = volumeOf(b);
      if (me.level > .06) { heard++; quiet = 0; } else quiet++;
      if ((heard > 8 && quiet > 90) || blocks.length >= 2900) finish(true); // 1.8 s of quiet after speech, or 58 s
    }).then(c => { if (over) c(); else { close = c; me.state = 'listening'; changed(); } }, e => { over = true; mic = null; changed(); notice(micProblem(e)); resolve(''); });
  });
}

/* ================= live call ================= */
/* call = null, or {state: 'connecting' | 'listening' | 'speaking' | 'muted', seconds, muted, you, amo (latest words), log: [{me, t}]} */
let call = null;
async function startCall() {
  if (call) return;
  const c = call = { state: 'connecting', seconds: 0, muted: false, you: '', amo: '', log: [], mine: null, bots: {}, playing: new Set(), next: 0, t0: 0, me: 0 };
  hush(); if (mic) mic.cancel(); if (deck.run) deck.pause();
  deck.unlock(); // XiaoZhi may start a meditation later, when there is no tap
  const ctx = audio();
  c.gain = ctx.createGain(); c.ear = ctx.createAnalyser(); c.ear.fftSize = 512; c.gain.connect(c.ear); c.ear.connect(ctx.destination);
  changed();
  try {
    if (!await reachable()) { if (call === c) endCall(); return; }
    const e = engineOf(prefs.engine);
    if (e.problem) throw new Error(e.problem);
    const close = await openMic(b => { if (call !== c) return; c.me = c.muted ? 0 : volumeOf(b); if (c.ws && c.ws.readyState === 1 && c.ws.bufferedAmount < 64000) c.ws.send(c.muted ? new ArrayBuffer(640) : b); });
    if (call !== c) { close(); return; }
    c.close = close; awake(true);
    const sid = await session();
    if (call !== c) return;
    const ws = c.ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws/live?' + new URLSearchParams({ engine: e.id, voice: voiceOf().id, session: sid }));
    ws.binaryType = 'arraybuffer';
    ws.onmessage = m => { if (call === c) typeof m.data === 'string' ? heard(c, JSON.parse(m.data)) : sounding(c, m.data); };
    ws.onclose = () => { if (call === c) { const on = c.t0; endCall(); notice(on ? '通话已结束' : '没能接通，请再试一次'); } };
  } catch (e) { if (call === c) { endCall(); notice(micProblem(e)); } }
}
function sounding(c, data) {
  const ctx = context, rate = new DataView(data).getUint32(0, true), pcm = new Int16Array(data, 4);
  if (!pcm.length) return;
  const b = ctx.createBuffer(1, pcm.length, rate), d = b.getChannelData(0), s = ctx.createBufferSource();
  for (let i = 0; i < pcm.length; i++) d[i] = pcm[i] / 32768;
  s.buffer = b; s.connect(c.gain);
  if (!c.next) c.next = ctx.currentTime + .15; else if (c.next < ctx.currentTime + .02) c.next = ctx.currentTime + .3; // ran dry: one pause to refill, not many stutters
  s.start(c.next); c.next += b.duration; c.playing.add(s); s.onended = () => c.playing.delete(s);
}
function silence(c) { c.playing.forEach(s => { try { s.stop(); } catch { /* not started */ } }); c.playing.clear(); c.next = 0; }
function duck(c, yes) {
  clearTimeout(c.duck);
  const t = context.currentTime;
  c.gain.gain.cancelScheduledValues(t); c.gain.gain.setTargetAtTime(yes ? .15 : 1, t, yes ? .04 : .02);
  if (yes) c.duck = setTimeout(() => duck(c, false), 2500);
}
function heard(c, ev) {
  const id = ev.id == null ? 'reply' : ev.id, add = (me, t) => { const m = { me, t }; c.log.push(m); return m; };
  const userStarts = () => { if (!c.mine) c.mine = add(true, ''); delete c.bots.reply; };
  switch (ev.type) {
    case 'ready': c.t0 = Date.now(); if (ev.greeting) { add(false, ev.greeting); c.amo = ev.greeting; } break;
    case 'interrupt': silence(c); userStarts(); break;
    case 'user_start': userStarts(); duck(c, true); break; // this engine goes quiet by itself, but late: turn it down meanwhile
    case 'user_partial': if (c.mine) c.mine.t = ev.text; c.you = ev.text; break;
    case 'user_final': {
      const m = c.mine || (ev.text ? add(true, '') : null);
      if (m) m.t = ev.text;
      c.mine = null;
      if (ev.text) { c.you = ev.text; if (atRisk(ev.text)) tell('care'); }
      break;
    }
    case 'bot_partial': if (!c.bots[id]) { c.bots[id] = add(false, ''); duck(c, false); } c.bots[id].t = c.amo = ev.text; break;
    case 'bot_aside': if (c.bots[id]) c.bots[id].t = ''; delete c.bots[id]; break; // only murmured along
    case 'bot_final': if (c.bots[id]) c.bots[id].t = ev.text; delete c.bots[id]; break;
    case 'error': notice(ev.text.slice(0, 80)); break;
    case 'action': act(ev); break; // XiaoZhi was asked to do something
    case 'ended': endCall(); if (ev.reason === 'idle') notice('很安静，已经轻轻挂断，晚安'); break;
  }
  changed();
}
async function act({ do: what, text, minutes, id }) { // the end of a call with XiaoZhi: amo/xiaozhi.py, use_tool
  endCall();
  if (what === 'meditation') { set({ length: [3, 5, 10, 15, 20, 30].reduce((a, b) => Math.abs(b - minutes) < Math.abs(a - minutes) ? b : a) }); if (await make({ text })) tell('go', 'player'); }
  if (what === 'sound') { const s = soundOf(id); set({ minutes: [15, 30, 60].includes(minutes) || !minutes ? minutes : minutes < 23 ? 15 : minutes < 45 ? 30 : 60 }); if (s && await listen({ music: null, nature: null, [s.kind]: id })) tell('go', 'player'); }
  if (what === 'diary') { const had = (diary.list || []).length; tell('go', 'diary'); notice('正在写今晚的日记…'); await writeDiary(); if ((diary.list || []).length > had) notice('今晚的日记写好了'); }
}
function endCall() {
  const c = call;
  if (!c) return;
  if (c.still) { call = null; changed(); return; } // only a picture
  call = null; clearTimeout(c.duck); silence(c);
  if (c.close) c.close();
  if (c.ws && c.ws.readyState < 2) c.ws.readyState === 1 ? c.ws.send('{"type":"stop"}') : c.ws.close();
  setTimeout(() => { try { c.gain.disconnect(); c.ear.disconnect(); } catch { /* gone already */ } }, 300);
  awake(false); route('playback');
  const said = c.log.filter(m => m.t && m.t.trim());
  if (said.length) { chat.push(...said); keepChat(); }
  changed(); tell('call-ended', said);
}
const mute = yes => { if (call) { call.muted = yes === undefined ? !call.muted : yes; changed(); } };
const wave = new Uint8Array(512);
function callLevel() { // {me, amo} 0..1
  if (call && call.still) return call.still;
  if (!call || !context) return { me: 0, amo: 0 };
  let out = 0;
  if (context.currentTime < call.next) { call.ear.getByteTimeDomainData(wave); for (const v of wave) out += ((v - 128) / 128) ** 2; out = Math.min(1, Math.sqrt(out / 512) * 4); }
  return { me: call.me, amo: out };
}
setInterval(() => {
  if (!call || call.still) return;
  const s = !call.t0 ? 'connecting' : context.currentTime < call.next ? 'speaking' : call.muted ? 'muted' : 'listening', sec = call.t0 ? Math.floor((Date.now() - call.t0) / 1000) : 0;
  if (s !== call.state || sec !== call.seconds) { call.state = s; call.seconds = sec; changed(); }
}, 100);
addEventListener('pagehide', endCall);

/* ================= typed chat ================= */
const chat = stored('amo-chat') || []; // [{me, t}]
let thinking = false;
const keepChat = () => { chat.splice(0, Math.max(0, chat.length - 200)); stored('amo-chat', chat); };
async function say(text) { // true when it arrived
  text = String(text || '').trim().slice(0, 500);
  if (!text || thinking) return false;
  if (atRisk(text)) { tell('care'); return false; }
  const mine = { me: true, t: text };
  chat.push(mine); thinking = true; changed();
  try {
    const r = await (await api('reply', { session: await session(), engine: prefs.engine, text })).json();
    talk = r.session; chat.push({ me: false, t: r.text }); keepChat();
    return true;
  } catch (e) {
    chat.splice(chat.indexOf(mine), 1);
    if (e.message === 'crisis') tell('care'); else notice('没有发出去，再试一次：' + e.message.slice(0, 60));
    return false;
  } finally { thinking = false; changed(); }
}

/* ================= diary ================= */
const diary = { list: null, busy: false, failed: false }; // [{night, title, mood, score (1..5), summary, highlights, worries, note}]
async function loadDiary() {
  try {
    const r = await fetch('/api/diaries');
    if (!r.ok) throw new Error('offline');
    const all = await r.json();
    diary.list = all.map(({ night, entry: e }) => ({ night, title: e.title || '日记', mood: e.mood || '', score: +e.mood_score || 0, summary: e.summary || '', highlights: e.highlights || [], worries: e.worries || [], note: e.gentle_note || '' }));
    diary.failed = false;
  } catch { diary.list ||= []; if (!offline) notice('日记暂时打不开'); diary.failed = true; } // asked for again at the next visit, or when the service is back
  changed();
}
async function writeDiary() { // from what was said tonight
  if (diary.busy) return;
  diary.busy = true; changed();
  try { await api('diary', { engine: prefs.engine }); await loadDiary(); } catch (e) { notice(/no conversation/.test(e.message) ? '今晚还没有聊过，先和 Amo 说几句' : '没写成，再试一次'); }
  diary.busy = false; changed();
}

/* ================= everything away ================= */
async function clear() {
  stop(); endCall(); forget(); talk = ''; chat.length = 0; keepChat(); library.length = 0; diary.list = [];
  await Promise.all([store('voices', 'readwrite', o => o.clear()), store('tracks', 'readwrite', o => o.clear())]).catch(() => {});
  changed();
  try { await api('data', null, { method: 'DELETE', body: undefined }); notice('都清除了'); } catch { notice('服务器上的聊天和日记没有删掉，请再试一次'); }
}

const IDEAS = {
  night: [['脑子停不下来', '躺下了，脑子还在转，停不下来'], ['明天有事，紧张', '明天有重要的事，有点紧张，睡不着'], ['今天太累了', '今天很累，想好好睡一觉'], ['心里难过', '今天有点难过，想被安慰一下'], ['半夜醒了', '半夜醒了，再也睡不着']],
  day: [['有点焦虑', '现在有点焦虑，静不下来'], ['午休一会儿', '中午想眯一会儿'], ['刚忙完', '刚忙完，想歇一歇'], ['想专心做事', '想集中注意力，准备开始做事'], ['在路上', '在地铁上，想歇一会儿']],
};

/* For pictures of the app (styles.html): a state without any sound, kept nowhere */
function pose({ theme, now: n, call: c, chat: said, library: tracks, diary: days }) {
  if (theme) { asked.set('theme', theme); paint(); }
  if (n !== undefined) { now = n; if (n) inside.set(n, { offset: 0, placed: (n.track.segs || []).length, final: true }); }
  if (c !== undefined) call = c;
  if (said) chat.splice(0, chat.length, ...said);
  if (tracks) library.splice(0, library.length, ...tracks);
  if (days) diary.list = days;
  changed();
}

const amo = {
  pose, on, ready, prefs, set, engines, sounds, soundOf, engineOf, voiceOf, library, chat, diary, care, driving, lengths: [3, 5, 10, 15, 20, 30], timers: [15, 30, 60, 0],
  unlock: () => deck.unlock(), make, again, listen, open, play, pause, toggle, stop, seek, skip, mix, timer, loud, outline, save, rename, remove, undo, tryVoice, trySound, hush,
  dictate, startCall, endCall, mute, callLevel, say, loadDiary, writeDiary, clear, atRisk,
  get now() { return now; }, get call() { return call; }, get mic() { return mic; }, get trying() { return trying; }, get thinking() { return thinking; },
  get offline() { return offline; }, get late() { return looksLate(); }, get dark() { return isDark(); }, get voice() { return voiceOf(); }, get online() { return engines.length > 0 && !engines.some(e => e.id === 'local'); },
  get ideas() { return IDEAS[looksLate() ? 'night' : 'day'].map(([name, text]) => ({ name, text })); },
  get place() { return deck.time; },
};
window.amo = amo; // for the console and the tests
export default amo;
