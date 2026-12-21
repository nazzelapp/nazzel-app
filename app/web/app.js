'use strict';

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

const state = {
  tab: 'link',
  media: null,
  quality: null,
  prefOption: localStorage.getItem('nazzel-pref') || 'a:mp3',
  jobId: null,
  timer: null,
  autoSaved: false,
  jobMode: '',
  quranReady: false,
  reciters: [],
  surahs: [],
  clipUrl: '',
  settings: null,
};

/* ------------------------------------------------ helpers */
async function api(path, body, method) {
  const opts = { method: method || (body === undefined ? 'GET' : 'POST'), headers: {} };
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  let data = {};
  try { data = await res.json(); } catch (_) {}
  if (!res.ok || data.error) throw new Error(data.error || 'حصل خطأ في الاتصال');
  return data;
}

let toastTimer;
function toast(msg, isErr) {
  const el = $('#toast');
  el.textContent = (window.I18N ? I18N.t(msg) : msg);
  el.className = 'toast show' + (isErr ? ' err' : '');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = 'toast'; }, 3400);
}

function loadingHTML(text) {
  return `<div class="skel" aria-label="${esc(text)}">
    <div class="sk-img"></div>
    <div class="sk-lines"><div class="sk-l1"></div><div class="sk-l2"></div></div>
  </div>`;
}

function esc(s) {
  return String(s || '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

/* ------------------------------------------------ tabs */
const ICONS = {
  link: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v11m0 0 4.5-4.5M12 14 7.5 9.5M5 20h14"/></svg>',
  search: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="7" cy="18" r="3"/><circle cx="18" cy="15.5" r="3"/><path d="M10 18V6l11-2v11.5"/></svg>',
  quran: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H19v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 1 6.5 18H19v3H6.5"/><path d="M9 7.5h6"/></svg>',
  library: '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 3 7.5 12 12l9-4.5z"/><path d="m3 12.5 9 4.5 9-4.5"/><path d="m3 17 9 4.5 9-4.5"/></svg>',
};

const TAB_COPY = {
  link: ['حمّل اللي نفسك فيه', 'فيديو، أغنية، أو سورة — من أي لينك'],
  search: ['دوّر بالاسم', 'اكتب اسم الأغنية أو المقطع وهات النتيجة'],
  quran: ['القرآن الكريم', '١١٤ سورة و٢٤٦ قارئ'],
  library: ['مكتبتك', 'كل اللي نزّلته، في مكان واحد'],
};

function setTab(name) {
  state.tab = name;
  document.body.dataset.tab = name;
  $$('.tab').forEach(t => t.classList.toggle('active', t.dataset.tab === name));
  $$('.panel').forEach(p => p.classList.toggle('active', p.id === 'panel-' + name));
  $$('.photo').forEach(p => p.classList.toggle('on', p.dataset.photo === name));
  const hero = $('#heroPhoto');
  if (hero) hero.className = 'hero-photo hero-' + name;
  const badge = $('#heroBadge');
  if (badge) badge.innerHTML = ICONS[name] || ICONS.link;
  const copy = TAB_COPY[name] || TAB_COPY.link;
  $('#heroTitle').textContent = copy[0];
  $('#heroSub').textContent = copy[1];
  moveIndicator();
  if (name === 'quran' && !state.quranReady) loadQuran();
  if (name === 'library') loadLibrary();
}
function moveIndicator() {
  const active = $('.tab.active');
  const ind = $('.tab-ind');
  if (!active || !ind) return;
  ind.style.width = active.offsetWidth + 'px';
  ind.style.left = active.offsetLeft + 'px';
}
$$('.tab').forEach(t => t.addEventListener('click', () => setTab(t.dataset.tab)));
window.addEventListener('resize', moveIndicator);

/* ------------------------------------------------ clipboard */
(async function checkClipboard() {
  try {
    if (!navigator.clipboard || !navigator.clipboard.readText) return;
    const txt = (await navigator.clipboard.readText() || '').trim();
    if (/^https?:\/\/\S+$/i.test(txt) && txt.length > 12) {
      state.clipUrl = txt;
      $('#clipHint').hidden = false;
    }
  } catch (_) { /* needs a tap first; the paste button still works */ }
})();
$('#clipUse').addEventListener('click', () => {
  $('#urlInput').value = state.clipUrl;
  $('#clipHint').hidden = true;
  probeLink();
});

/* ------------------------------------------------ settings */
const SETTINGS_KEY = 'nazzel-settings';
const DEFAULTS = { lang: 'ar', theme: 'navy', quality: 'best', output: 'video', save: true };

function loadSettings() {
  try {
    const raw = JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}') || {};
    return Object.assign({}, DEFAULTS, raw);
  } catch (_) { return Object.assign({}, DEFAULTS); }
}
function saveSettings(patch) {
  state.settings = Object.assign({}, state.settings, patch);
  try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(state.settings)); } catch (_) {}
  applySettings();
}
function applySettings() {
  const s = state.settings || DEFAULTS;
  const el = document.documentElement;
  el.setAttribute('data-theme', s.theme === 'light' ? 'light' : 'navy');
  if (window.I18N) I18N.setLang(s.lang);
  const q = $('#setQuality'); if (q) q.value = s.quality;
  const o = $('#setOutput'); if (o) o.value = s.output;
  const sv = $('#setSave'); if (sv) sv.checked = !!s.save;
  $$('#langSeg .seg-btn').forEach(b => b.classList.toggle('on', b.dataset.lang === s.lang));
  $$('#themeSeg .seg-btn').forEach(b => b.classList.toggle('on', b.dataset.theme === s.theme));
  // the tab pill is placed from pixel offsets, so it has to be re-measured
  // after a language flip or a theme change reflows the labels
  requestAnimationFrame(() => { moveIndicator(); requestAnimationFrame(moveIndicator); });
}

// which chip the link screen preselects, from the saved defaults
function defaultOption(opts) {
  const s = state.settings || DEFAULTS;
  const has = id => opts.some(o => o.id === id);
  if (s.output === 'audio' && has('a:mp3')) return 'a:mp3';
  const vids = opts.filter(o => o.kind === 'video');
  if (vids.length) {
    if (s.quality === 'best') {
      const nums = vids.map(o => parseInt(String(o.id).split(':')[1], 10)).filter(n => !isNaN(n));
      if (nums.length) return 'v:' + Math.max(...nums);
      return vids[0].id;
    }
    if (has('v:' + s.quality)) return 'v:' + s.quality;
    const lower = vids.filter(o => parseInt(String(o.id).split(':')[1], 10) <= parseInt(s.quality, 10));
    if (lower.length) return lower[0].id;
  }
  if (has('a:mp3')) return 'a:mp3';
  return opts.length ? opts[0].id : 'a:mp3';
}

/* ------------------------------------------------ link flow */
const urlInput = $('#urlInput');

async function probeLink() {
  const url = urlInput.value.trim();
  if (!url) { toast('الصق اللينك الأول', true); return; }
  const box = $('#linkResult');
  box.innerHTML = loadingHTML('بيفحص اللينك…');
  try {
    const m = await api('/api/probe', { url });
    state.media = m;
    renderMedia(box, m);
  } catch (e) {
    box.innerHTML = '';
    toast(e.message, true);
  }
}

// رقم واتساب المطور بالصيغة الدولية (من غير +). زر «ابعت للمطور» بيفتح الشات بالنص مكتوب.
const DEV_WHATSAPP = '201015841735';

async function sendToAssistant(url) {
  const note = 'عايز أنزّل اللينك ده ومش عارف، ممكن تساعدني؟';
  const text = note + ' ' + url;
  let copied = false;
  try {
    await navigator.clipboard.writeText(url);
    copied = true;
  } catch (_) {}
  const waUrl = 'https://wa.me/' + DEV_WHATSAPP + '?text=' + encodeURIComponent(text);
  let w = null;
  try { w = window.open(waUrl, '_blank'); } catch (_) {}
  if (!w) window.location.href = waUrl;
  toast(copied
    ? 'فتحنا واتساب على شات المطور واللينك مكتوب. اضغط إرسال، واللينك كمان اتنسخ.'
    : 'فتحنا واتساب على شات المطور واللينك مكتوب. اضغط إرسال.');
}

function renderMedia(box, m) {
  if (m.kind === 'locked') {
    box.innerHTML = `
      <div class="empty locked">
        <span class="lock-ico"><svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="4" y="10" width="16" height="11" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg></span>
        <strong>${esc(m.title || 'مش قادر أوصل للملف من هنا')}</strong>
        <span>${esc(m.message || '')}</span>
        <button class="primary" id="sendAssist" style="margin-top:6px">ابعت للمطور</button>
      </div>`;
    $('#sendAssist').addEventListener('click', () => sendToAssistant(m.url));
    return;
  }

  const opts = m.options || [];
  const chip = o => `<button class="q" data-opt="${esc(o.id)}"><span>${esc(o.label)}</span><small>${esc(o.sub)}</small></button>`;
  const vids = opts.filter(o => o.kind === 'video');
  const auds = opts.filter(o => o.kind === 'audio');
  let chipsHTML = '';
  if (opts.length > 1) {
    if (vids.length) chipsHTML += `<div class="q-label">فيديو · MP4</div><div class="qualities">${vids.map(chip).join('')}</div>`;
    if (auds.length) chipsHTML += `<div class="q-label">صوت · MP3</div><div class="qualities">${auds.map(chip).join('')}</div>`;
  }
  const def = defaultOption(opts);
  state.quality = def;

  const pl = m.playlist && m.playlist.count > 1 ? m.playlist : null;
  const trim = (m.kind === 'video' || m.kind === 'audio') && !opts.some(o => /:direct$/.test(o.id));

  box.innerHTML = `
    <div class="media">
      ${m.kind === 'document'
        ? `<div class="thumb doc">${esc((opts[0] && opts[0].sub) || 'ملف')}</div>`
        : (m.thumbnail ? `<img class="thumb" src="${esc(m.thumbnail)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : '<div class="thumb"></div>')}
      <div class="media-info">
        <p class="media-title">${esc(m.title)}</p>
        <div class="media-meta">
          ${m.duration ? `<span>${esc(m.duration)}</span><span class="dot">·</span>` : ''}
          <span>${esc(m.uploader || m.extractor || '')}</span>
        </div>
      </div>
    </div>
    ${chipsHTML}
    ${pl ? `<div class="bulk">
      <span>${window.I18N ? I18N.t('القائمة فيها {n} عنصر', { n: pl.count }) : ('القائمة فيها ' + pl.count + ' عنصر')}</span>
      <label>أقصى عدد <input id="bulkCount" type="number" min="1" max="50" value="10" inputmode="numeric"></label>
    </div>` : ''}
    ${trim ? `<button class="ghost trim-toggle" id="trimToggle">قص جزء من الفيديو</button>
    <div class="trim" id="trimBox" hidden>
      <label>من <input id="trimStart" inputmode="numeric" placeholder="0:00"></label>
      <label>إلى <input id="trimEnd" inputmode="numeric" placeholder="النهاية"></label>
      <span class="trim-hint">سيبها فاضية تنزّل الملف كله</span>
    </div>` : ''}
    <button class="primary" id="dlBtn" style="margin-top:12px">${pl ? 'نزّل القائمة' : 'نزّل'}</button>`;

  $$('.q', box).forEach(b => b.addEventListener('click', () => {
    $$('.q', box).forEach(x => x.classList.remove('on'));
    b.classList.add('on');
    state.quality = b.dataset.opt;
    state.prefOption = b.dataset.opt;
    try { localStorage.setItem('nazzel-pref', state.prefOption); } catch (_) {}
  }));
  const defBtn = $(`.q[data-opt="${def}"]`, box);
  if (defBtn) defBtn.classList.add('on');
  const tt = $('#trimToggle', box);
  if (tt) tt.addEventListener('click', () => {
    const b = $('#trimBox', box);
    b.hidden = !b.hidden;
    tt.textContent = b.hidden ? 'قص جزء من الفيديو' : 'إلغاء القص';
    if (!b.hidden) $('#trimStart', box).focus();
  });

  $('#dlBtn', box).addEventListener('click', () => {
    const extra = { start: null, end: null, playlist_limit: null };
    if (trim && !$('#trimBox', box).hidden) {
      extra.start = ($('#trimStart') || {}).value || null;
      extra.end = ($('#trimEnd') || {}).value || null;
      for (const v of [extra.start, extra.end]) {
        if (v && !/^\d{1,2}(:\d{1,2}){0,2}$/.test(v.trim())) {
          toast('الوقت بالشكل 1:30 أو 0:45', true);
          return;
        }
      }
    }
    if (pl) {
      const n = parseInt(($('#bulkCount') || {}).value || '10', 10);
      extra.playlist_limit = Math.max(1, Math.min(50, isNaN(n) ? 10 : n));
    }
    startDownload(m.url, state.quality, m.title, extra);
  });
}

$('#probeBtn').addEventListener('click', probeLink);
urlInput.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); urlInput.blur(); probeLink(); } });
urlInput.addEventListener('paste', () => setTimeout(probeLink, 60));
$('#pasteBtn').addEventListener('click', async () => {
  try {
    const txt = await navigator.clipboard.readText();
    if (txt) { urlInput.value = txt.trim(); probeLink(); }
    else toast('الحافظة فاضية', true);
  } catch (_) {
    urlInput.focus();
    toast('الصق اللينك بالضغط المطوّل في الخانة');
  }
});

/* ------------------------------------------------ search flow */
const sstate = { q: '', offset: 0, items: [] };

$('#searchBtn').addEventListener('click', () => runSearch(true));
$('#searchInput').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); runSearch(true); } });

async function runSearch(fresh) {
  const q = $('#searchInput').value.trim();
  if (!q) { toast('اكتب اسم الأغنية أو المقطع الأول', true); return; }
  if (fresh) { sstate.q = q; sstate.offset = 0; sstate.items = []; }
  const box = $('#searchResult');
  if (fresh) box.innerHTML = loadingHTML(window.I18N ? I18N.t('بيدور على «{q}»…', { q }) : ('بيدور على «' + q + '»…'));
  else { const b = box.querySelector('.more-btn'); if (b) b.textContent = 'بيجيب…'; }
  try {
    const { results } = await api('/api/search', { q: sstate.q, n: 10, offset: sstate.offset });
    sstate.items = sstate.items.concat(results);
    sstate.offset = sstate.items.length;
    renderResults(box, sstate.items, sstate.q);
  } catch (e) {
    if (fresh) box.innerHTML = '';
    toast(e.message, true);
    const b = box.querySelector('.more-btn');
    if (b) b.textContent = 'نتايج أكتر';
  }
}

function renderResults(box, items, q) {
  if (!items.length) {
    box.innerHTML = `
      <div class="empty">
        <strong>مفيش نتايج لـ «${esc(q)}»</strong>
        <span>جرّب تكتب اسم المطرب مع اسم الأغنية، أو كلمة واحدة من الكلمات المميزة، أو شيل علامات الترقيم.</span>
        <button class="ghost" id="retryBtn">جرّب كلمة تانية</button>
      </div>`;
    $('#retryBtn').addEventListener('click', () => { $('#searchInput').focus(); $('#searchInput').select(); });
    return;
  }

  box.innerHTML =
    `<div class="list-head">نتايج البحث عن «${esc(q)}» · ${items.length}</div>` +
    items.map((r, i) => `
      <div class="row" data-i="${i}">
        <span class="num">${i + 1}</span>
        ${r.thumbnail ? `<img class="thumb" src="${esc(r.thumbnail)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : '<div class="thumb"></div>'}
        <div class="media-info">
          <p class="media-title">${esc(r.title)}</p>
          <div class="media-meta"><span>${esc(r.duration || '—')}</span><span class="dot">·</span><span>${esc(r.uploader || '')}</span></div>
        </div>
        <button class="row-dl" data-dl="${i}" aria-label="نزّل بسرعة">⤓</button>
      </div>`).join('') +
    `<button class="ghost more-btn">نتايج أكتر</button>`;

  $$('.row', box).forEach(row => row.addEventListener('click', async ev => {
    if (ev.target.closest('.row-dl')) return;
    $$('.row', box).forEach(r => r.classList.remove('on'));
    row.classList.add('on');
    const r = items[+row.dataset.i];
    const old = $('#searchPick');
    if (old) old.remove();
    const extra = document.createElement('div');
    extra.id = 'searchPick';
    extra.innerHTML = loadingHTML('بيجهّز الخيارات…');
    row.insertAdjacentElement('afterend', extra);
    extra.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    try {
      const m = await api('/api/probe', { url: r.url });
      renderMedia(extra, m);
    } catch (e) {
      extra.remove();
      toast(e.message, true);
    }
  }));

  $$('.row-dl', box).forEach(b => b.addEventListener('click', ev => {
    ev.stopPropagation();
    const r = items[+b.dataset.dl];
    startDownload(r.url, state.prefOption, r.title, {});
  }));

  box.querySelector('.more-btn').addEventListener('click', () => runSearch(false));
}

/* ------------------------------------------------ quran flow */
async function loadQuran() {
  try {
    const [s, r] = await Promise.all([api('/api/quran/surahs'), api('/api/quran/reciters')]);
    state.surahs = s.surahs;
    state.reciters = r.reciters;
    state.quranReady = true;
    $('#surahList').innerHTML = state.surahs.map(s2 => `<option value="${esc(s2.name)}"></option>`).join('');
    $('#reciterSelect').innerHTML = state.reciters.map((rc, i) =>
      `<option value="${i}">${esc(rc.name)} — ${esc(rc.moshaf_name)}</option>`).join('');
    renderReciterRow();
    renderSurahList('');
  } catch (e) {
    toast('مش قادر يجيب قائمة القراء، اتأكد من النت', true);
  }
}

$('#quranBtn').addEventListener('click', async () => {
  const surah = $('#surahInput').value.trim();
  if (!surah) { toast('اكتب اسم السورة أو رقمها', true); return; }
  if (!state.quranReady) { await loadQuran(); if (!state.quranReady) return; }
  const rec = state.reciters[+$('#reciterSelect').value];
  if (!rec) { toast('اختار القارئ', true); return; }
  const box = $('#quranResult');
  box.innerHTML = `<div class="media"><div class="thumb square"></div>
    <div class="media-info"><p class="media-title">${esc(surah)}</p>
    <div class="media-meta"><span>${esc(rec.name)}</span></div></div></div>`;
  try {
    const { job_id, title } = await api('/api/download', {
      kind: 'quran', surah,
      reciter: { reciter_id: rec.reciter_id, moshaf_id: rec.moshaf_id, name: rec.name },
    });
    openJob(job_id, title || surah);
  } catch (e) {
    toast(e.message, true);
  }
});


/* ------------------------------------------------ quran extras */
function renderReciterRow() {
  const row = $('#reciterRow');
  const seen = new Set();
  const famous = [];
  state.reciters.forEach((rc, i) => {
    if (famous.length >= 8 || seen.has(rc.name)) return;
    seen.add(rc.name);
    famous.push(Object.assign({ idx: i }, rc));
  });
  row.innerHTML = famous.map((rc) => `
    <button class="reciter ${famous[0] === rc ? 'on' : ''}" data-i="${rc.idx}">
      <span class="ava"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><path d="M12 15a3 3 0 0 0 3-3V6a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3z"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg></span>
      <span>${esc(rc.name)}</span>
    </button>`).join('');
  $$('.reciter', row).forEach(b => b.addEventListener('click', () => {
    $$('.reciter', row).forEach(x => x.classList.remove('on'));
    b.classList.add('on');
    $('#reciterSelect').value = b.dataset.i;
  }));
}

function renderSurahList(q) {
  const box = $('#surahList2');
  const norm = s => (s || '').replace(/[أإآ]/g, 'ا').replace(/ة/g, 'ه').replace(/ى/g, 'ي').trim();
  const items = state.surahs.filter(s => !q || norm(s.name).includes(norm(q)) || String(s.id) === String(q));
  if (!items.length) {
    box.innerHTML = `<div class="empty"><span class="empty-ico" aria-hidden="true"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/></svg></span><strong>مفيش سورة بالاسم ده</strong></div>`;
    return;
  }
  box.innerHTML = items.map(s => `
    <div class="surah-row" data-id="${s.id}" data-name="${esc(s.name)}">
      <span class="surah-num">${s.id}</span>
      <span class="surah-name">${esc(s.name)}</span>
    </div>`).join('');
  $$('.surah-row', box).forEach(r => r.addEventListener('click', () => {
    $('#surahInput').value = r.dataset.name;
    closeSurahSheet();
    toast(window.I18N ? I18N.t('اخترت سورة {name}', { name: r.dataset.name }) : ('اخترت سورة ' + r.dataset.name));
  }));
}

function openSurahSheet() {
  $('#surahWrap').classList.add('open');
  $('#surahWrap').setAttribute('aria-hidden', 'false');
  $('#surahFilter').value = '';
  renderSurahList('');
}
function closeSurahSheet() {
  $('#surahWrap').classList.remove('open');
  $('#surahWrap').setAttribute('aria-hidden', 'true');
}
$('#allSurahsBtn').addEventListener('click', async () => {
  if (!state.quranReady) { await loadQuran(); if (!state.quranReady) return; }
  openSurahSheet();
});
$('#surahClose').addEventListener('click', closeSurahSheet);
$('#surahWrap').addEventListener('click', e => { if (e.target.id === 'surahWrap') closeSurahSheet(); });
let surahTimer;
$('#surahFilter').addEventListener('input', () => {
  clearTimeout(surahTimer);
  surahTimer = setTimeout(() => renderSurahList($('#surahFilter').value), 200);
});
$('#reciterSelect').addEventListener('change', () => {
  $$('.reciter').forEach(x => x.classList.toggle('on', x.dataset.i === $('#reciterSelect').value));
});

/* ------------------------------------------------ library */
async function loadLibrary() {
  const box = $('#libResult');
  const q = ($('#libSearch').value || '').trim();
  box.innerHTML = loadingHTML('بيقرا مكتبتك…');
  try {
    const { items } = await api('/api/library' + (q ? '?q=' + encodeURIComponent(q) : ''));
    if (!items.length) {
      box.innerHTML = `<div class="empty"><span class="empty-ico" aria-hidden="true"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/></svg></span>
        <strong>${q ? 'مفيش حاجة بالاسم ده' : 'مكتبتك فاضية لسه'}</strong>
        <span>كل حاجة تنزّلها بتتسجل هنا، وتقدر تحفظها أو تحذفها في أي وقت.</span>
      </div>`;
      return;
    }
    box.innerHTML = `<div class="list-head">${window.I18N ? I18N.t('{n} ملف', { n: items.length }) : (items.length + ' ملف')}</div>` + items.map((it, i) => `
      <div class="lib-row">
        <div class="lib-ico ${it.mode === 'audio' ? 'audio' : ''}">${it.mode === 'audio' ? '♪' : '▶'}</div>
        <div class="media-info">
          <p class="media-title">${esc(it.title)}</p>
          <div class="media-meta"><span>${esc(it.size_text)}</span><span class="dot">·</span><span>${esc(it.date)}</span></div>
        </div>
        <a class="row-dl" href="/api/file/${esc(it.id)}" download>⤓</a>
        <button class="row-del" data-del="${esc(it.id)}" aria-label="حذف">✕</button>
      </div>`).join('');
    $$('.row-del', box).forEach(b => b.addEventListener('click', async () => {
      try {
        await api('/api/library/' + b.dataset.del, undefined, 'DELETE');
        loadLibrary();
        toast('اتحذف');
      } catch (e) { toast(e.message, true); }
    }));
  } catch (e) {
    box.innerHTML = '';
    toast(e.message, true);
  }
}
let libTimer;
$('#libSearch').addEventListener('input', () => {
  clearTimeout(libTimer);
  libTimer = setTimeout(loadLibrary, 350);
});

/* ------------------------------------------------ download + job sheet */
async function startDownload(url, option, title, extra) {
  try {
    const payload = Object.assign({ kind: 'url', url, option, title,
      save: !(state.settings && state.settings.save === false) }, extra || {});
    const { job_id } = await api('/api/download', payload);
    openJob(job_id, title);
  } catch (e) {
    toast(e.message, true);
  }
}

function resetPlayer() {
  const wrap = $('#playerWrap'), au = $('#jobAudio'), vi = $('#jobVideo');
  if (!wrap) return;
  wrap.hidden = true;
  [au, vi].forEach((el) => {
    if (!el) return;
    try { el.pause(); } catch (_) {}
    el.removeAttribute('src');
    el.hidden = true;
    try { el.load(); } catch (_) {}
  });
}

// Play the finished file in place, so listening or watching never needs a save.
function showPlayer(job) {
  const wrap = $('#playerWrap'), au = $('#jobAudio'), vi = $('#jobVideo'), label = $('#playerLabel');
  if (!wrap || !au || !vi || !label) return;
  const name = (job.filename || '').toLowerCase();
  const isAudio = job.mode === 'audio' || /\.(mp3|m4a|aac|ogg|opus|wav|flac)$/.test(name);
  const isVideo = !isAudio && (job.mode === 'video' || /\.(mp4|webm|mkv|mov)$/.test(name));
  if (!isAudio && !isVideo) { wrap.hidden = true; return; }
  const src = '/api/file/' + state.jobId;
  wrap.hidden = false;
  au.hidden = !isAudio;
  vi.hidden = !isVideo;
  const el = isAudio ? au : vi;
  label.textContent = isAudio ? 'استمع من غير تنزيل' : 'شاهد من غير تنزيل';
  if (el.getAttribute('src') !== src) el.src = src;
}

function openJob(jobId, title) {
  state.jobId = jobId;
  state.autoSaved = false;
  state.jobMode = '';
  $('#jobTitle').textContent = title || 'جاري التنزيل…';
  $('#progBar').style.width = '0%';
  $('#progPct').textContent = '0%';
  $('#progSpeed').textContent = '';
  $('#progEta').textContent = '';
  $('#jobNote').textContent = '';
  $('#jobDone').hidden = true;
  $('#convertRow').hidden = true;
  resetPlayer();
  $('#sheetWrap').classList.add('open');
  $('#sheetWrap').setAttribute('aria-hidden', 'false');
  clearInterval(state.timer);
  state.timer = setInterval(pollJob, 900);
  pollJob();
}

async function pollJob() {
  if (!state.jobId) return;
  try {
    const j = await api('/api/job/' + state.jobId);
    $('#progBar').style.width = (j.pct || 0) + '%';
    $('#progPct').textContent = (j.pct || 0).toFixed(0) + '%';
    $('#progSpeed').textContent = j.speed || '';
    $('#progEta').textContent = j.eta ? 'باقي ' + j.eta : '';
    if (j.status === 'done') {
      clearInterval(state.timer);
      state.jobMode = j.mode || '';
      $('#progBar').style.width = '100%';
      $('#progPct').textContent = '100%';
      $('#progSpeed').textContent = '';
      $('#progEta').textContent = '';
      $('#jobTitle').textContent = j.title || 'تم التنزيل';
      $('#jobNote').textContent = (j.note ? j.note + ' · ' : '') + (j.size_text || '');
      const link = $('#saveLink');
      link.href = '/api/file/' + state.jobId;
      link.setAttribute('download', j.filename || '');
      $('#jobDone').hidden = false;
      $('#convertRow').hidden = !(state.jobMode === 'video');
      showPlayer(j);
      if (!state.autoSaved) {
        state.autoSaved = true;
        setTimeout(() => { try { link.click(); } catch (_) {} }, 300);
      }
      if (state.tab === 'library') loadLibrary();
    } else if (j.status === 'error') {
      clearInterval(state.timer);
      $('#jobTitle').textContent = 'مش قادر ينزّل';
      $('#jobNote').textContent = j.error || '';
      toast(j.error || 'حصل خطأ', true);
    }
  } catch (e) {
    clearInterval(state.timer);
    toast(e.message, true);
  }
}

async function convertCurrent(target) {
  if (!state.jobId) return;
  try {
    const { job_id } = await api('/api/convert', { job_id: state.jobId, target });
    openJob(job_id, target === 'mp3' ? 'بيحوّل لـ MP3…' : 'بيضغط الحجم…');
  } catch (e) { toast(e.message, true); }
}
$('#toMp3').addEventListener('click', () => convertCurrent('mp3'));
$('#compress').addEventListener('click', () => convertCurrent('compress'));

function closeSheet() {
  $('#sheetWrap').classList.remove('open');
  $('#sheetWrap').setAttribute('aria-hidden', 'true');
  clearInterval(state.timer);
}
$('#sheetClose').addEventListener('click', closeSheet);
$('#againBtn').addEventListener('click', () => {
  closeSheet();
  window.scrollTo({ top: 0, behavior: 'smooth' });
});
$('#sheetWrap').addEventListener('click', e => { if (e.target.id === 'sheetWrap') closeSheet(); });

/* ------------------------------------------------ settings sheet */
function openSettings() {
  applySettings();
  $('#settingsWrap').classList.add('open');
  $('#settingsWrap').setAttribute('aria-hidden', 'false');
  if (window.I18N) I18N.localize($('#settingsWrap'));
}
function closeSettings() {
  $('#settingsWrap').classList.remove('open');
  $('#settingsWrap').setAttribute('aria-hidden', 'true');
}
$('#settingsBtn').addEventListener('click', openSettings);
$('#settingsClose').addEventListener('click', closeSettings);
$('#settingsWrap').addEventListener('click', e => {
  if (e.target.id === 'settingsWrap') closeSettings();
});
$$('#langSeg .seg-btn').forEach(b => b.addEventListener('click', () => {
  saveSettings({ lang: b.dataset.lang });
  rerenderCurrent();
}));
$$('#themeSeg .seg-btn').forEach(b => b.addEventListener('click', () => {
  saveSettings({ theme: b.dataset.theme });
}));
$('#setQuality').addEventListener('change', e => saveSettings({ quality: e.target.value }));
$('#setOutput').addEventListener('change', e => saveSettings({ output: e.target.value }));
$('#setSave').addEventListener('change', e => saveSettings({ save: e.target.checked }));

// after a language change the rendered cards have to be rebuilt in the new language
function rerenderCurrent() {
  moveIndicator();
  if (state.media && $('#linkResult').children.length) renderMedia($('#linkResult'), state.media);
  if (state.tab === 'library') loadLibrary();
  if (state.tab === 'quran' && state.quranReady) renderReciterRow();
  if (window.I18N) I18N.localize(document.body);
}

/* ------------------------------------------------ boot */
state.settings = loadSettings();
applySettings();
// anything rendered later (cards, lists, toasts) gets translated as it appears
if (window.I18N && window.MutationObserver) {
  new MutationObserver(muts => {
    if (I18N.lang !== 'en') return;
    for (const m of muts) {
      m.addedNodes.forEach(n => {
        if (n.nodeType === 1) I18N.localize(n);
        else if (n.nodeType === 3 && n.parentElement) I18N.localize(n.parentElement);
      });
    }
  }).observe(document.body, { childList: true, subtree: true });
}
$('#heroBadge').innerHTML = ICONS.link;
moveIndicator();
setTimeout(moveIndicator, 120);
if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch(() => {});
}
