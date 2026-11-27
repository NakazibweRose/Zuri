/* Echo Trail — Progressive Web App (no build step, no dependencies).
 * Talks to the Django/engine API at /api/*. Works offline for anything
 * previously viewed (see sw.js) and queues booking requests while offline.
 */
'use strict';

const S = {
  lang: null,
  strings: {},
  config: null,
  chats: {},          // slug -> [{role, content}]
  online: navigator.onLine,
  credits: {},        // slug -> {author, license, source} for photos
};

const SUGGEST = {
  en: ['Is this place good for children?', 'How much money should I carry?', 'Is there accommodation within 5 km?',
       'Is it safe to visit alone?', 'What should I pack?', 'Can I get a local tour guide?'],
  sw: ['Je, panafaa kwa watoto?', 'Nibebe pesa ngapi?', 'Kuna malazi karibu?', 'Je, ni salama kwenda peke yangu?', 'Nibebe nini?'],
  de: ['Ist der Ort für Kinder geeignet?', 'Wie viel Geld sollte ich mitnehmen?', 'Gibt es Unterkünfte im Umkreis von 5 km?',
       'Ist es sicher, allein zu reisen?', 'Was sollte ich einpacken?'],
  zh: ['这里适合带孩子吗？', '我应该带多少钱？', '5公里内有住宿吗？', '一个人去安全吗？', '我应该带什么？'],
  lg: ['Kirungi eri abaana?', 'Nnetaaga ssente mmeka?', 'Waliwo aw\'okusula okumpi?'],
};

/* ------------------------------------------------------------------ utils */
const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
const main = () => $('#main');

function esc(v) {
  return String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function t(key, vars) {
  let s = S.strings[key] || key;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.split('{' + k + '}').join(v);
  return s;
}
const ls = {
  get(k, d) { try { const v = localStorage.getItem('et_' + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem('et_' + k, JSON.stringify(v)); } catch { /* private mode */ } },
};
function ugx(n) { return n || n === 0 ? 'UGX ' + Number(n).toLocaleString('en-US') : ''; }
function toast(msg, ms = 4200) {
  const el = $('#toast'); el.textContent = msg; el.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => { el.hidden = true; }, ms);
}
function spinner(label) { return `<p class="muted"><span class="spinner"></span> ${esc(label || t('ai.thinking'))}</p>`; }
function feature(name, lang) {
  const f = S.config?.features || {};
  if (lang) return !!(f[name] && f[name][lang]);
  return !!f[name];
}
function langInfo(code) { return (S.config?.languages || {})[code || S.lang] || {}; }

async function api(path, opts = {}) {
  const init = { headers: { 'X-Lang': S.lang || 'en' }, ...opts };
  if (opts.json !== undefined) {
    init.method = init.method || 'POST';
    init.body = JSON.stringify(opts.json);
    init.headers['Content-Type'] = 'application/json';
  }
  const res = await fetch(path, init);
  let data = null;
  try { data = await res.json(); } catch { data = null; }
  if (data && typeof data === 'object') data._offline = res.headers.get('X-Echo-Cache') === 'offline';
  if (!res.ok) { const e = new Error((data && (data.message || data.error)) || res.statusText); e.data = data; e.status = res.status; throw e; }
  return data;
}

/* --------------------------------------------------------------- language */
async function loadLanguage(lang) {
  S.lang = lang;
  ls.set('lang', lang);
  document.documentElement.lang = lang === 'zh' ? 'zh-CN' : lang;
  try {
    const b = await api('/api/i18n/' + lang);
    S.strings = b.strings; ls.set('strings_' + lang, b.strings);
  } catch {
    S.strings = ls.get('strings_' + lang, ls.get('strings_en', {}));
  }
  $$('[data-i18n]').forEach(el => { el.textContent = t(el.dataset.i18n); });
  const sel = $('#lang-select'); if (sel) sel.value = lang;
}

function fillLangSelect() {
  const sel = $('#lang-select');
  const langs = S.config?.languages || {};
  sel.innerHTML = Object.entries(langs).map(([code, l]) => `<option value="${code}">${esc(l.flag)} ${esc(l.native)}</option>`).join('');
  sel.value = S.lang || 'en';
  sel.onchange = async () => { await loadLanguage(sel.value); route(); };
}

/* ------------------------------------------------------------------- voice */
const Voice = {
  rec: null, media: null, chunks: [],
  canBrowser(lang) {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    return !!(SR && langInfo(lang).speech);
  },
  canServer(lang) { return feature('server_speech', lang) && !!window.MediaRecorder; },
  supported(lang) { return this.canBrowser(lang) || this.canServer(lang); },

  /** start(onText, onState) — toggles recording. */
  async toggle(onText, onState) {
    const lang = S.lang;
    if (this.rec || this.media) { this.stop(); return; }
    if (this.canServer(lang) && !this.canBrowser(lang)) return this.startServer(onText, onState);
    if (this.canBrowser(lang)) return this.startBrowser(onText, onState);
    if (this.canServer(lang)) return this.startServer(onText, onState);
    onState('unsupported');
  },
  startBrowser(onText, onState) {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    const rec = new SR();
    rec.lang = langInfo().speech; rec.interimResults = true; rec.maxAlternatives = 1;
    let finalText = '';
    rec.onresult = e => {
      let interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (e.results[i].isFinal) finalText += e.results[i][0].transcript; else interim += e.results[i][0].transcript;
      }
      onState('interim', finalText + interim);
    };
    rec.onerror = () => { this.rec = null; onState('error'); };
    rec.onend = () => { this.rec = null; onState('idle'); if (finalText.trim()) onText(finalText.trim()); };
    this.rec = rec; rec.start(); onState('recording');
  },
  async startServer(onText, onState) {
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch { onState('denied'); return; }
    const mime = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4'].find(m => MediaRecorder.isTypeSupported?.(m)) || '';
    const media = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    this.chunks = [];
    media.ondataavailable = e => { if (e.data.size) this.chunks.push(e.data); };
    media.onstop = async () => {
      stream.getTracks().forEach(tr => tr.stop());
      this.media = null; onState('processing');
      const blob = new Blob(this.chunks, { type: media.mimeType || 'audio/webm' });
      try {
        const res = await fetch('/api/speech/transcribe?lang=' + S.lang, { method: 'POST', body: blob, headers: { 'Content-Type': blob.type } });
        const data = await res.json();
        onState('idle');
        if (data.text) onText(data.text); else onState('error');
      } catch { onState('error'); }
    };
    this.media = media; media.start(); onState('recording');
    setTimeout(() => { if (this.media === media) this.stop(); }, 15000); // max 15 s
  },
  stop() {
    if (this.rec) this.rec.stop();
    if (this.media && this.media.state !== 'inactive') this.media.stop();
  },
};

function bindMic(button, input, hintEl, onText) {
  if (!button) return;
  button.addEventListener('click', () => {
    Voice.toggle(text => { input.value = text; onText(text); }, (state, extra) => {
      button.classList.toggle('recording', state === 'recording' || state === 'interim');
      button.setAttribute('aria-pressed', String(state === 'recording' || state === 'interim'));
      if (!hintEl) return;
      if (state === 'recording') hintEl.textContent = t('voice.listening');
      else if (state === 'interim') { hintEl.textContent = extra; input.value = extra; }
      else if (state === 'processing') hintEl.innerHTML = spinner(t('voice.processing'));
      else if (state === 'unsupported' || state === 'denied' || state === 'error') hintEl.textContent = t('voice.unsupported');
      else hintEl.textContent = '';
    });
  });
}

async function speak(text, btn) {
  const lang = S.lang;
  const info = langInfo(lang);
  if (window.speechSynthesis && info.browser_tts) {
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text.slice(0, 900));
    u.lang = info.speech;
    speechSynthesis.speak(u);
    return;
  }
  if (feature('server_speech', lang)) {
    if (btn) btn.disabled = true;
    try {
      const d = await api('/api/speech/tts', { json: { text: text.slice(0, 900), lang } });
      if (d.audio_url) await new Audio(d.audio_url).play();
    } catch { toast(t('voice.unsupported')); }
    if (btn) btn.disabled = false;
    return;
  }
  toast(t('voice.unsupported'));
}
function canSpeak() { return (window.speechSynthesis && langInfo().browser_tts) || feature('server_speech', S.lang); }

/* -------------------------------------------------------------- templates */
function photoUrl(d) { return d.image_url || (d.slug ? `/images/${d.slug}.jpg` : ''); }
function photoCredit(slug) {
  const c = S.credits[slug];
  return c ? `Photo: ${c.author} · ${c.license}` : '';
}
function art(d) {
  const src = photoUrl(d);
  const credit = photoCredit(d.slug);
  // If the photo is missing (or offline and never cached) the image removes itself and the icon shows.
  const img = src ? `<img src="${esc(src)}" alt="" loading="lazy" onerror="this.parentNode.classList.add('nophoto');this.remove()">` : '';
  return `<div class="art${src ? '' : ' nophoto'}" aria-hidden="true">${img}<span class="icon">${esc(d.icon || '📍')}</span>
    <span class="region">${esc(d.region || '')}</span>${credit ? `<span class="credit" title="${esc(credit)}">©</span>` : ''}</div>`;
}
function mtBadge(on) { return on ? ` <span class="badge mt" title="${esc(t('mt.notice'))}">MT</span>` : ''; }

function destCard(d) {
  const tags = (d.tag_labels || []).slice(0, 3).map(x => `<span class="tag green">${esc(x)}</span>`).join('');
  return `<article class="card">${art(d)}<div class="body">
      <h3>${esc(d.name)}</h3><p>${esc(d.summary)}${mtBadge(d.machine_translated)}</p><div>${tags}</div>
      <div class="actions"><a class="btn small" href="#/d/${esc(d.slug)}">${esc(t('results.view'))}</a></div>
    </div></article>`;
}

function resultCard(r) {
  const why = r.why?.length ? `<div class="why"><strong>${esc(t('results.why'))}:</strong> ${r.why.map(esc).join(' · ')}</div>` : '';
  const stays = (r.stays || []).slice(0, 2).map(s => `${esc(s.name)} · ${s.distance_km} ${esc(t('stay.km'))}${s.price_from_ugx ? ' · ' + ugx(s.price_from_ugx) : ''}`).join('<br>');
  return `<article class="card">${art(r)}<div class="body">
      <h3>${esc(r.name)}</h3><p>${esc(r.summary)}${mtBadge(r.machine_translated)}</p>${why}
      ${stays ? `<div class="stays-mini">🛏️ ${stays}</div>` : ''}
      <div class="actions"><a class="btn small" href="#/d/${esc(r.slug)}">${esc(t('results.view'))}</a>
        ${canSpeak() ? `<button class="btn small ghost" data-speak="${esc(r.name + '. ' + r.summary)}">🔊 ${esc(t('voice.listen'))}</button>` : ''}</div>
    </div></article>`;
}

function bindSpeakButtons(root) {
  $$('[data-speak]', root).forEach(b => b.addEventListener('click', () => speak(b.dataset.speak, b)));
}

function searchBox(value = '') {
  return `<form class="search" id="search-form" role="search">
      <label class="sr-only" for="q">${esc(t('search.button'))}</label>
      <input id="q" name="q" autocomplete="off" value="${esc(value)}" placeholder="${esc(t('search.placeholder'))}">
      <button type="button" class="btn mic" id="mic" aria-label="${esc(t('voice.tap'))}" aria-pressed="false" title="${esc(t('voice.tap'))}">🎙️</button>
      <button class="btn" type="submit">${esc(t('search.button'))}</button>
    </form>
    <div class="voice-hint" id="voice-hint" aria-live="polite"></div>`;
}

function bindSearch() {
  const form = $('#search-form'); if (!form) return;
  const input = $('#q');
  form.addEventListener('submit', e => { e.preventDefault(); if (input.value.trim()) location.hash = '#/search?q=' + encodeURIComponent(input.value.trim()); });
  bindMic($('#mic'), input, $('#voice-hint'), text => { location.hash = '#/search?q=' + encodeURIComponent(text); });
}

/* ------------------------------------------------------------------ views */
function viewOnboarding() {
  const langs = S.config?.languages || {};
  const guess = (navigator.language || 'en').slice(0, 2).toLowerCase();
  let chosen = langs[guess] ? guess : 'en';
  main().innerHTML = `<div class="onboard">
      <img src="/icons/icon.svg" alt="" width="72" height="72">
      <h1>Echo Trail</h1>
      <p class="muted">Welcome · Karibu · Tukwaniriza · Wajoli · 欢迎 · Willkommen</p>
      <h2>Choose your language</h2>
      <div class="lang-grid" role="group" aria-label="Languages">
        ${Object.entries(langs).map(([code, l]) => `<button class="lang-card" data-lang="${code}" aria-pressed="${code === chosen}">
            <span class="flag" aria-hidden="true">${esc(l.flag)}</span><span><strong>${esc(l.native)}</strong><small>${esc(l.name)}</small></span></button>`).join('')}
      </div>
      <button class="btn gold" id="lang-go">Continue →</button>
    </div>`;
  $$('.lang-card').forEach(b => b.addEventListener('click', () => {
    chosen = b.dataset.lang; $$('.lang-card').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
  }));
  $('#lang-go').addEventListener('click', async () => { await loadLanguage(chosen); location.hash = '#/'; route(); });
}

async function viewHome() {
  const popular = (S.config?.popular_tags || []);
  main().innerHTML = `
    <section class="hero"><div class="wrap">
      <span class="eyebrow">${esc(t('app.tagline'))}</span>
      <h1>${esc(t('home.headline'))}</h1>
      <p class="sub">${esc(t('home.sub'))}</p>
      ${searchBox()}
      <div class="chips" aria-label="${esc(t('popular'))}">
        ${popular.map(p => { const l = (p.labels || {})[S.lang] || p.label; return `<button class="chip" data-q="${esc(l)}">${esc(l)}</button>`; }).join('')}
      </div>
    </div></section>
    <section class="block"><div class="wrap">
      <h2>${esc(t('featured'))}</h2>
      <div class="grid" id="featured">${spinner()}</div>
    </div></section>
    <section class="block"><div class="wrap">
      <div class="panel"><h2>🆘 ${esc(t('safety.title'))}</h2>
        ${emergencyBlock()}
        <p class="muted">${esc(t('safety.disclaimer'))}</p></div>
    </div></section>`;
  bindSearch();
  $$('.chip[data-q]').forEach(c => c.addEventListener('click', () => { location.hash = '#/search?q=' + encodeURIComponent(c.dataset.q); }));
  try {
    const d = await api('/api/destinations?lang=' + S.lang);
    $('#featured').innerHTML = d.results.map(destCard).join('') + (d._offline ? `<p><span class="badge offline">${esc(t('offline.saved'))}</span></p>` : '');
  } catch {
    const saved = ls.get('saved', []);
    $('#featured').innerHTML = saved.length
      ? saved.map(destCard).join('')
      : `<p class="muted">${esc(t('offline.banner'))}</p>`;
  }
}

function emergencyBlock() {
  const contacts = S.config?.emergency_contacts || ls.get('emergency', [{ label: 'Police / emergency', number: '999' }, { label: 'Emergency', number: '112' }]);
  return `<div class="emergency">${contacts.map(c => `<a href="tel:${esc(c.number)}">${esc(c.number)}<small>${esc(c.label)}</small></a>`).join('')}</div>`;
}

async function viewSearch(q) {
  main().innerHTML = `<section class="hero" style="padding:28px 0"><div class="wrap">${searchBox(q)}</div></section>
    <section class="block"><div class="wrap" id="results">${spinner()}</div></section>`;
  bindSearch();
  try {
    const d = await api('/api/search?lang=' + S.lang + '&q=' + encodeURIComponent(q));
    const tags = (d.tag_labels || []).map(x => `<span class="tag">${esc(x)}</span>`).join('');
    const intro = d.intro ? `<div class="result-intro">${esc(d.intro)} ${canSpeak() ? `<button class="btn small ghost" data-speak="${esc(d.intro)}">🔊</button>` : ''}</div>` : '';
    $('#results').innerHTML = `
      <h2>${esc(d.fallback ? t('results.none') : t('results.title'))}</h2>
      ${tags ? `<div style="margin-bottom:12px">${tags}</div>` : ''}
      ${d._offline ? `<p><span class="badge offline">${esc(t('offline.saved'))}</span></p>` : ''}
      ${intro}
      <div class="grid">${d.results.map(resultCard).join('')}</div>
      ${d.machine_translated ? `<p class="muted">${esc(t('mt.notice'))}</p>` : ''}`;
    bindSpeakButtons($('#results'));
  } catch (e) {
    $('#results').innerHTML = `<div class="notice warn">${esc(t('offline.banner'))}</div>`;
  }
}

async function viewDestination(slug) {
  main().innerHTML = `<div class="wrap">${spinner()}</div>`;
  const wantTranslate = S.lang !== 'en' && feature('translation', S.lang);
  let d;
  try {
    d = await api(`/api/destinations/${encodeURIComponent(slug)}?lang=${S.lang}${wantTranslate ? '&translate=1' : ''}`);
  } catch {
    main().innerHTML = `<div class="wrap block"><div class="notice warn">${esc(t('offline.banner'))}</div><a class="btn" href="#/">${esc(t('back'))}</a></div>`;
    return;
  }
  const mt = f => (d.machine_translated_fields || []).includes(f) ? mtBadge(true) : '';
  const list = arr => arr?.length ? `<ul class="clean">${arr.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : '<p class="muted">–</p>';
  const fact = (key, val, field) => val ? `<div class="fact"><h3>${esc(t(key))}</h3><p>${esc(val)}${mt(field)}</p></div>` : '';
  const stays = (d.stays || []).map(s => `<div class="stay"><div>
        <strong>${esc(s.name)}</strong> ${s.is_demo ? `<span class="badge">${esc(t('demo.badge'))}</span>` : ''}
        <div class="meta">${esc(s.kind)} · ${s.distance_km} ${esc(t('stay.km'))}${s.price_from_ugx ? ` · ${esc(t('stay.from'))} ${ugx(s.price_from_ugx)} ${esc(t('stay.per_night'))}` : ''}</div></div>
        ${s.bookable ? `<a class="btn small gold" href="#/book/${s.id}?d=${esc(d.slug)}">${esc(t('stay.book'))}</a>` : `<span class="muted" style="font-size:13px">${esc(t('stay.info_only'))}</span>`}
      </div>`).join('') || '<p class="muted">–</p>';
  const guides = (d.guides || []).map(g => `<div class="stay"><div><strong>${esc(g.name)}</strong>
        <div class="meta">${esc((g.languages || []).join(', '))}${g.price_per_day_ugx ? ' · ' + ugx(g.price_per_day_ugx) + '/day' : ''}</div></div></div>`).join('') || '<p class="muted">–</p>';
  const alerts = (d.alerts || []).map(a => `<div class="alert ${esc(a.level)} ${a.verified ? 'verified' : ''}">
        <strong>${esc(a.title)}</strong> ${a.verified ? `<span class="badge verified">${esc(t('safety.verified'))}</span>` : `<span class="badge">${esc(a.is_demo ? t('demo.badge') : t('safety.general'))}</span>`}
        <div>${esc(a.message)}</div>${a.source ? `<small class="muted">${esc(a.source)}</small>` : ''}</div>`).join('') || `<p class="muted">${esc(t('safety.no_alerts'))}</p>`;
  const bbox = [d.lng - 0.15, d.lat - 0.1, d.lng + 0.15, d.lat + 0.1].join(',');
  const suggestions = SUGGEST[S.lang] || SUGGEST.en;

  main().innerHTML = `
    <section class="d-hero" id="d-hero"><div class="wrap">
      <a href="javascript:history.back()" style="color:var(--gold)">← ${esc(t('back'))}</a>
      <div class="icon" aria-hidden="true">${esc(d.icon)}</div>
      <h1>${esc(d.name)}</h1>
      <p>${esc(d.summary)}${mtBadge(d.summary_machine_translated)}</p>
      <div>${(d.tag_labels || []).slice(0, 6).map(x => `<span class="tag">${esc(x)}</span>`).join('')}</div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px">
        <button class="btn small gold" id="save-offline">⬇️ ${esc(t('dest.save_offline'))}</button>
        ${canSpeak() ? `<button class="btn small ghost" style="color:#fff;border-color:#fff" data-speak="${esc(d.name + '. ' + d.summary)}">🔊 ${esc(t('voice.listen'))}</button>` : ''}
        ${d._offline ? `<span class="badge offline">${esc(t('offline.saved'))}</span>` : ''}
      </div>
    </div></section>
    <div class="wrap d-layout">
      <div>
        <div class="panel" id="ask-panel">
          <h2>💬 ${esc(t('dest.ask'))}</h2>
          <div class="chat" id="chat" aria-live="polite"></div>
          <div class="suggest">${suggestions.map(s => `<button class="chip light" data-ask="${esc(s)}">${esc(s)}</button>`).join('')}</div>
          <form class="ask-row" id="ask-form">
            <label class="sr-only" for="ask">${esc(t('dest.ask'))}</label>
            <input id="ask" placeholder="${esc(t('dest.ask_placeholder'))}" autocomplete="off">
            <button type="button" class="btn mic" id="ask-mic" aria-label="${esc(t('voice.tap'))}">🎙️</button>
            <button class="btn" type="submit">${esc(t('dest.ask_button'))}</button>
          </form>
          <div class="voice-hint" id="ask-hint" style="color:var(--muted)"></div>
        </div>
        <div class="panel"><h2>${esc(t('dest.overview'))}</h2>
          <p>${esc(d.description)}${mt('description')}</p>
          <div class="facts">
            <div class="fact"><h3>${esc(t('dest.activities'))}</h3>${list(d.activities)}</div>
            ${d.wildlife?.length ? `<div class="fact"><h3>${esc(t('dest.wildlife'))}</h3><p>${esc(d.wildlife.join(', '))}</p></div>` : ''}
            ${fact('dest.best_time', d.best_time, 'best_time')}
            ${fact('dest.hours', d.hours, 'hours')}
            ${fact('dest.fees', d.fees, 'fees')}
            ${fact('dest.getting_there', d.how_to_get_there, 'how_to_get_there')}
            ${fact('dest.accessibility', d.accessibility, 'accessibility')}
            <div class="fact"><h3>${esc(t('dest.protocols'))}</h3>${list(d.protocols)}</div>
            <div class="fact"><h3>${esc(t('dest.sources'))}</h3><p class="muted">${esc((d.sources || []).join(' · '))}</p></div>
          </div>
        </div>
      </div>
      <aside>
        <div class="panel"><h2>🛏️ ${esc(t('dest.stays'))}</h2>${stays}</div>
        <div class="panel"><h2>🧭 ${esc(t('dest.guides'))}</h2>${guides}</div>
        <div class="panel"><h2>🆘 ${esc(t('dest.safety'))}</h2>
          <h3 style="font-size:14px">${esc(t('safety.emergency'))}</h3>${emergencyBlock()}
          <h3 style="font-size:14px;margin-top:14px">${esc(t('safety.alerts'))}</h3>${alerts}
          <p class="muted" style="font-size:13px">${esc(t('safety.disclaimer'))}</p></div>
        <div class="panel"><h2>🗺️ ${esc(t('dest.map'))}</h2>
          ${S.online ? `<iframe class="map" title="${esc(d.name)} map" loading="lazy" src="https://www.openstreetmap.org/export/embed.html?bbox=${bbox}&layer=mapnik&marker=${d.lat},${d.lng}"></iframe>` : ''}
          <p><a href="https://www.openstreetmap.org/?mlat=${d.lat}&mlon=${d.lng}#map=11/${d.lat}/${d.lng}" target="_blank" rel="noopener">${esc(t('dest.map'))} ↗</a></p></div>
      </aside>
    </div>`;

  // Photo as hero background (only if it actually loads).
  const heroImg = new Image();
  heroImg.onload = () => {
    const hero = $('#d-hero'); if (!hero) return;
    hero.classList.add('has-photo');
    hero.style.setProperty('--photo', `url("${heroImg.src}")`);
    const c = S.credits[d.slug];
    if (c) hero.insertAdjacentHTML('beforeend', `<a class="photo-credit" href="${esc(c.source)}" target="_blank" rel="noopener">${esc(photoCredit(d.slug))}</a>`);
  };
  heroImg.src = photoUrl(d);

  bindSpeakButtons(main());
  $('#save-offline').addEventListener('click', () => {
    const saved = ls.get('saved', []).filter(x => x.slug !== d.slug);
    saved.unshift({ slug: d.slug, name: d.name, icon: d.icon, region: d.region, summary: d.summary, tag_labels: d.tag_labels });
    ls.set('saved', saved.slice(0, 20));
    toast('✓ ' + t('offline.saved'));
  });

  const chat = $('#chat');
  const history = S.chats[slug] = S.chats[slug] || [];
  const renderChat = () => {
    chat.innerHTML = history.map((m, i) => `<div class="msg ${m.role === 'user' ? 'user' : 'bot'}">${esc(m.content)}
        ${m.role !== 'user' ? `<div class="tools">${m.mt ? mtBadge(true) : ''}${(m.sections || []).filter(s => s.kind === 'safety' && s.verified).length ? `<span class="badge verified">${esc(t('safety.verified'))}</span>` : ''}
        ${canSpeak() ? `<button class="btn small ghost" data-speak-idx="${i}">🔊</button>` : ''}</div>` : ''}</div>`).join('');
    $$('[data-speak-idx]', chat).forEach(b => b.addEventListener('click', () => speak(history[+b.dataset.speakIdx].content, b)));
    chat.scrollTop = chat.scrollHeight;
  };
  renderChat();
  const ask = async question => {
    if (!question.trim()) return;
    history.push({ role: 'user', content: question });
    renderChat();
    chat.insertAdjacentHTML('beforeend', `<div class="msg bot" id="typing">${spinner()}</div>`);
    try {
      const res = await api(`/api/destinations/${encodeURIComponent(slug)}/ask`, {
        json: { question, lang: S.lang, history: history.slice(0, -1).map(({ role, content }) => ({ role, content })) } });
      let text = res.answer;
      if (res.llm_used && res.sections?.length) text += '\n\n' + res.sections.map(s => `${s.title}: ${s.text}`).join('\n');
      if (!res.translation_available && S.lang !== 'en') text += '\n\n(' + t('mt.notice') + ')';
      history.push({ role: 'assistant', content: text, mt: res.machine_translated, sections: res.sections });
    } catch {
      history.push({ role: 'assistant', content: t('offline.banner') });
    }
    renderChat();
  };
  $('#ask-form').addEventListener('submit', e => { e.preventDefault(); const v = $('#ask').value; $('#ask').value = ''; ask(v); });
  $$('[data-ask]').forEach(b => b.addEventListener('click', () => ask(b.dataset.ask)));
  bindMic($('#ask-mic'), $('#ask'), $('#ask-hint'), text => { $('#ask').value = ''; ask(text); });
}

function viewBook(accId, slug) {
  const tomorrow = new Date(Date.now() + 86400000).toISOString().slice(0, 10);
  const profile = ls.get('profile', {});
  main().innerHTML = `<div class="wrap block">
      <a href="#/d/${esc(slug || '')}">← ${esc(t('back'))}</a>
      <h1>${esc(t('book.title'))}</h1>
      <form class="stack" id="book-form">
        <label class="field">${esc(t('book.name'))}<input name="name" required autocomplete="name" value="${esc(profile.name || '')}"></label>
        <label class="field">${esc(t('book.phone'))}<input name="phone" required inputmode="tel" autocomplete="tel" placeholder="07XX XXX XXX" value="${esc(profile.phone || '')}"></label>
        <label class="field">${esc(t('book.date'))}<input name="check_in" type="date" required min="${tomorrow}" value="${tomorrow}"></label>
        <div class="row2">
          <label class="field">${esc(t('book.nights'))}<input name="nights" type="number" min="1" max="30" value="1" required></label>
          <label class="field">${esc(t('book.guests'))}<input name="guests" type="number" min="1" max="20" value="2" required></label>
        </div>
        <button class="btn gold" type="submit">${esc(t('book.submit'))}</button>
        <div id="book-result" aria-live="polite"></div>
      </form></div>`;
  $('#book-form').addEventListener('submit', async e => {
    e.preventDefault();
    const f = new FormData(e.target);
    const payload = { accommodation_id: Number(accId), name: f.get('name'), phone: f.get('phone'), check_in: f.get('check_in'),
                      nights: Number(f.get('nights')), guests: Number(f.get('guests')), lang: S.lang };
    ls.set('profile', { name: payload.name, phone: payload.phone });
    const out = $('#book-result');
    const queue = () => {
      const q = ls.get('queue', []); q.push({ ...payload, queued_at: Date.now() }); ls.set('queue', q);
      out.innerHTML = `<div class="notice warn">${esc(t('book.queued'))}</div>`;
    };
    if (!navigator.onLine) return queue();
    e.target.querySelector('button[type=submit]').disabled = true;
    try {
      const b = await api('/api/bookings', { json: payload });
      rememberBooking(b, payload.phone);
      out.innerHTML = `<div class="notice">#${esc(b.ref)} — ${esc(t('book.pending'))}</div>
        <p><a class="btn small" href="#/bookings">${esc(t('nav.bookings'))}</a></p>`;
    } catch (err) {
      if (!err.status) return queue(); // network failure
      e.target.querySelector('button[type=submit]').disabled = false;
      const msg = { fully_booked: t('ussd.full'), invalid_phone: t('book.phone') + ' ?', invalid_date: t('ussd.bad_date') }[err.data?.error] || err.message;
      out.innerHTML = `<div class="notice err">${esc(msg)}</div>`;
    }
  });
}

function rememberBooking(b, phone) {
  const list = ls.get('bookings', []).filter(x => x.ref !== b.ref);
  list.unshift({ ...b, phone });
  ls.set('bookings', list.slice(0, 30));
}

async function flushQueue() {
  const sos = ls.get('sos_queue', []);
  if (sos.length && navigator.onLine) {
    const left = [];
    for (const item of sos) { try { await api('/api/sos', { json: item }); } catch { left.push(item); } }
    ls.set('sos_queue', left);
    if (left.length < sos.length) toast('🆘 ' + t('safety.sos_sent'), 8000);
  }
  const q = ls.get('queue', []);
  if (!q.length || !navigator.onLine) return;
  const remaining = [];
  for (const item of q) {
    try { const b = await api('/api/bookings', { json: item }); rememberBooking(b, item.phone); }
    catch (err) { if (!err.status) remaining.push(item); }
  }
  ls.set('queue', remaining);
  if (remaining.length < q.length) toast('✓ ' + t('book.pending'));
}

async function viewBookings() {
  const list = ls.get('bookings', []);
  const queued = ls.get('queue', []);
  main().innerHTML = `<div class="wrap block"><h1>${esc(t('nav.bookings'))}</h1><div id="blist">${spinner()}</div></div>`;
  const byPhone = {};
  list.forEach(b => { (byPhone[b.phone] = byPhone[b.phone] || []).push(b.ref); });
  const fresh = {};
  for (const [phone, refs] of Object.entries(byPhone)) {
    try {
      const d = await api(`/api/bookings/status?phone=${encodeURIComponent(phone)}&refs=${refs.join(',')}`);
      d.bookings.forEach(b => { fresh[b.ref] = b; });
    } catch { /* offline: show last known */ }
  }
  const merged = list.map(b => ({ ...b, ...(fresh[b.ref] || {}) }));
  ls.set('bookings', merged);
  const statusPill = s => `<span class="tag ${s === 'confirmed' ? 'green' : ''}">${esc(t('book.status.' + s))}</span>`;
  const rows = [
    ...queued.map(q => `<div class="panel"><strong>${esc(t('book.status.queued'))}</strong><div class="muted">${esc(q.check_in)} · ${q.guests} · ${esc(q.phone)}</div></div>`),
    ...merged.map(b => `<div class="panel"><div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap">
        <strong>#${esc(b.ref)} · ${esc(b.accommodation_name)}</strong>${statusPill(b.status)}</div>
        <div class="muted">${esc(b.check_in)} · ${esc(t('book.nights'))}: ${b.nights} · ${esc(t('book.guests'))}: ${b.guests} · ${esc((b.channel || 'web').toUpperCase())}</div></div>`),
  ];
  $('#blist').innerHTML = rows.join('') || `<p class="muted">${esc(t('book.none'))}</p>`;
}

function viewPlan() {
  main().innerHTML = `<div class="wrap block"><h1>🗺️ ${esc(t('plan.title'))}</h1>
      <form class="stack" id="plan-form">
        <label class="field">${esc(t('plan.interests'))}
          <div class="ask-row" style="margin:0"><input name="interests" id="plan-int" required>
          <button type="button" class="btn mic" id="plan-mic" aria-label="${esc(t('voice.tap'))}">🎙️</button></div></label>
        <div class="voice-hint" id="plan-hint" style="color:var(--muted)"></div>
        <div class="row2">
          <label class="field">${esc(t('plan.days'))}<input name="days" type="number" min="1" max="14" value="5"></label>
          <label class="field">${esc(t('plan.budget'))}<input name="budget" inputmode="numeric" placeholder="1,500,000"></label>
        </div>
        <button class="btn gold" type="submit">${esc(t('plan.create'))}</button>
      </form><div id="plan-out" style="margin-top:24px"></div></div>`;
  bindMic($('#plan-mic'), $('#plan-int'), $('#plan-hint'), () => {});
  $('#plan-form').addEventListener('submit', async e => {
    e.preventDefault();
    const f = new FormData(e.target);
    $('#plan-out').innerHTML = spinner();
    try {
      const p = await api('/api/plan', { json: { interests: f.get('interests'), days: Number(f.get('days')), budget_ugx: f.get('budget'), lang: S.lang } });
      $('#plan-out').innerHTML = `<div class="panel">
          ${p.summary ? `<p class="result-intro">${esc(p.summary)}</p>` : ''}
          <div>${p.tag_labels.map(x => `<span class="tag">${esc(x)}</span>`).join('')}</div>
          ${p.itinerary.map(d => `<div class="day"><div class="num">${esc(t('plan.day'))} ${d.day}</div><div>
              <strong>${esc(d.icon || '')} <a href="#/d/${esc(d.slug)}">${esc(d.destination)}</a></strong><div>${esc(d.plan)}</div>
              ${d.stay ? `<div class="muted">🛏️ ${esc(d.stay)}</div>` : ''}</div></div>`).join('')}
          <h3 style="margin-top:16px">${esc(t('plan.estimate'))}: ${ugx(p.estimated_total_ugx)}</h3>
          ${p.notes.map(n => `<p class="muted">${esc(n)}</p>`).join('')}
          <h3>${esc(t('dest.protocols'))}</h3><ul class="clean">${p.protocols.map(x => `<li>${esc(x)}</li>`).join('')}</ul>
          <h3>${esc(t('safety.emergency'))}</h3>${emergencyBlock()}</div>`;
    } catch { $('#plan-out').innerHTML = `<div class="notice warn">${esc(t('offline.banner'))}</div>`; }
  });
}

async function viewSafety() {
  const profile = ls.get('profile', {});
  main().innerHTML = `<div class="wrap block"><h1>🆘 ${esc(t('safety.title'))}</h1>
      <div class="panel"><h2>${esc(t('safety.emergency'))}</h2>${emergencyBlock()}<p class="muted">${esc(t('safety.disclaimer'))}</p></div>
      <div class="panel"><h2>${esc(t('safety.alerts'))}</h2><div id="alerts">${spinner()}</div></div>
      <div class="panel"><h2>${esc(t('safety.sos'))}</h2>
        <form class="stack" id="sos-form">
          <label class="field">${esc(t('safety.sos_phone'))}<input name="phone" inputmode="tel" value="${esc(profile.phone || '')}" required></label>
          <label class="field">💬<textarea name="message" rows="2"></textarea></label>
          <label><input type="checkbox" name="loc" checked> 📍 GPS</label>
          <button class="btn danger" type="submit">${esc(t('safety.sos'))}</button>
          <div id="sos-out" aria-live="assertive"></div>
        </form></div></div>`;
  try {
    const d = await api('/api/alerts');
    $('#alerts').innerHTML = d.alerts.map(a => `<div class="alert ${esc(a.level)} ${a.verified ? 'verified' : ''}"><strong>${esc(a.title)}</strong>
        ${a.verified ? `<span class="badge verified">${esc(t('safety.verified'))}</span>` : `<span class="badge">${esc(a.is_demo ? t('demo.badge') : t('safety.general'))}</span>`}
        <div>${esc(a.message)}</div></div>`).join('') || `<p class="muted">${esc(t('safety.no_alerts'))}</p>`;
  } catch { $('#alerts').innerHTML = `<p class="muted">${esc(t('offline.banner'))}</p>`; }
  $('#sos-form').addEventListener('submit', async e => {
    e.preventDefault();
    const f = new FormData(e.target);
    const payload = { phone: f.get('phone'), message: f.get('message'), lang: S.lang };
    const send = async () => {
      let sent = false;
      if (navigator.onLine) {
        try { await api('/api/sos', { json: payload }); sent = true; } catch { sent = false; }
      }
      if (!sent) { // never claim it was sent: queue it and push the traveller to call / SMS
        const q = ls.get('sos_queue', []); q.push({ ...payload, at: Date.now() }); ls.set('sos_queue', q);
      }
      const smsNo = S.config?.sos_sms_number;
      $('#sos-out').innerHTML = sent
        ? `<div class="notice warn"><strong>${esc(t('safety.sos_sent'))}</strong></div>${emergencyBlock()}`
        : `<div class="notice err"><strong>${esc(t('safety.sos_offline'))}</strong></div>${emergencyBlock()}
           ${smsNo ? `<p><a class="btn danger" href="sms:${esc(smsNo)}?body=${encodeURIComponent('HELP ' + (payload.message || '') + (payload.lat ? ' @' + payload.lat.toFixed(5) + ',' + payload.lng.toFixed(5) : ''))}">✉️ ${esc(t('safety.sos_sms'))}</a></p>` : ''}`;
    };
    if (f.get('loc') && navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(p => { payload.lat = p.coords.latitude; payload.lng = p.coords.longitude; send(); }, send, { timeout: 6000 });
    } else send();
  });
}

/* ------------------------------------------------------------------ router */
function route() {
  const hash = location.hash.replace(/^#/, '') || '/';
  const [path, qs] = hash.split('?');
  const params = new URLSearchParams(qs || '');
  $$('.nav a, .tabbar a').forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + path));
  window.scrollTo(0, 0);
  if (!S.lang) return viewOnboarding();
  let m;
  if (path === '/' || path === '') return viewHome();
  if (path === '/search') return viewSearch(params.get('q') || '');
  if ((m = path.match(/^\/d\/([\w-]+)$/))) return viewDestination(m[1]);
  if ((m = path.match(/^\/book\/(\d+)$/))) return viewBook(m[1], params.get('d'));
  if (path === '/bookings') return viewBookings();
  if (path === '/plan') return viewPlan();
  if (path === '/safety') return viewSafety();
  if (path === '/language') { S.lang = null; return viewOnboarding(); }
  return viewHome();
}

function setOnline(on) {
  S.online = on;
  const b = $('#offline-banner');
  b.hidden = on; b.textContent = t('offline.banner');
  if (on) flushQueue();
}

async function init() {
  try { S.config = await api('/api/config'); ls.set('config', S.config); }
  catch { S.config = ls.get('config', { languages: { en: { name: 'English', native: 'English', flag: '🇬🇧' } }, features: {} }); }
  if (S.config.emergency_contacts) ls.set('emergency', S.config.emergency_contacts);
  const name = S.config.app_name || 'Echo Trail';
  $('#brand-name').textContent = name; $('#footer-name').textContent = name;
  try { const r = await fetch('/images/credits.json'); if (r.ok) S.credits = await r.json(); } catch { /* no photos yet */ }
  const saved = ls.get('lang', null);
  if (saved) await loadLanguage(saved); else S.strings = ls.get('strings_en', {});
  if (!saved) { try { const b = await api('/api/i18n/en'); S.strings = b.strings; ls.set('strings_en', b.strings); } catch { /* offline */ } }
  fillLangSelect();
  window.addEventListener('hashchange', route);
  window.addEventListener('online', () => setOnline(true));
  window.addEventListener('offline', () => setOnline(false));
  setOnline(navigator.onLine);
  route();
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
}

document.addEventListener('DOMContentLoaded', init);
