/* ============================================================
   progress.js — الواجهة العامة: التقدّم، الوضع الليلي (بانتقال دائري)،
   شجرة المحتوى، القائمة الجانبية على الموبايل، قايمة اللغة،
   رسائل "قريباً"، والبحث السريع (Ctrl+K) بنتايج مجمّعة.
   ============================================================ */
(function () {
  'use strict';

  const uid = (document.body && document.body.getAttribute('data-uid')) || '';
  const KEY = uid ? 'ls-progress-v1:' + uid : 'ls-progress-v1';
  const THEME_KEY = 'ls-theme';
  const root = document.documentElement;
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const i18nEl = $('ui-i18n');
  const T = Object.assign({
    soonSuffix: ' قريباً',
    searchEmpty: 'مفيش نتايج لـ «{q}»',
    searchTry: 'جرّب كلمة تانية، أو اختار من الأفكار دي:',
    lessonsUnit: 'درس',
    conceptsUnit: 'فكرة',
    conceptChip: 'فكرة',
    stepUnit: 'خطوة',
  }, i18nEl ? JSON.parse(i18nEl.textContent || '{}') : {});
  const readStore = () => { try { return JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { return {}; } };
  const writeStore = (s) => { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) {} };
  const isDone = (rec) => !!(rec && rec.done);
  const isSkip = (rec) => !!rec && !rec.done && !!rec.skip;
  (function seedServerProgress() {
    const el = $('user-progress');
    if (!el || !uid) return;
    try {
      const serverKeys = JSON.parse(el.textContent || '[]');
      if (!Array.isArray(serverKeys) || !serverKeys.length) return;
      const store = readStore();
      let changed = false;
      serverKeys.forEach((k) => {
        if (k && !isDone(store[k])) { store[k] = { done: 1, at: Date.now() }; changed = true; }
      });
      if (changed) writeStore(store);
    } catch (e) {}
  })();
  function getCookie(name) {
    const m = document.cookie.match(new RegExp('(?:^|;\\s*)' + name + '=([^;]+)'));
    return m ? decodeURIComponent(m[1]) : '';
  }
  function postProgress(payload) {
    if (!uid) return;
    fetch('/api/progress/', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
      body: JSON.stringify(payload),
    }).catch(() => {});
  }
  function syncProgress(key, misses) {
    if (!key) return;
    postProgress({ key: key, misses: Array.isArray(misses) ? misses : [] });
  }
  /* تسجيل التمارين اللي اتجاوبت غلط من غير ما الدرس يتحسب مكتمل */
  function syncMisses(key, misses) {
    if (!key || !Array.isArray(misses) || !misses.length) return;
    postProgress({ key: key, misses: misses, partial: true });
  }

  /* ---------- التقدّم ---------- */
  function paintProgress() {
    const store = readStore();
    const scope = new Set();
    document.querySelectorAll('.lesson[data-key]').forEach((el) => scope.add(el.getAttribute('data-key')));
    document.querySelectorAll('[data-keys]').forEach((el) => (el.getAttribute('data-keys') || '').split(',').forEach((k) => { if (k.trim()) scope.add(k.trim()); }));
    const total = scope.size;
    const doneAll = Array.from(scope).filter((k) => isDone(store[k])).length;
    const dt = $('done-total'); if (dt) dt.textContent = String(doneAll);
    const dth = $('done-total-home'); if (dth) dth.textContent = String(doneAll);
    const bar = $('progress-bar'); if (bar) bar.style.width = (total ? Math.round((doneAll / total) * 100) : 0) + '%';
    document.querySelectorAll('[data-key]').forEach((el) => {
      const rec = store[el.getAttribute('data-key')];
      const on = isDone(rec);
      const skip = isSkip(rec);
      el.classList.toggle('is-done', on);
      el.classList.toggle('done', on);
      el.classList.toggle('is-skip', skip);
      const mk = el.querySelector('.lesson__mark use');
      if (mk) mk.setAttribute('href', on ? '#i-check' : skip ? '#i-clock' : '#i-file');
      const n = el.querySelector('.num'); if (n && on) n.textContent = '✓';
    });
    document.querySelectorAll('[data-keys]').forEach((el) => {
      const keys = (el.getAttribute('data-keys') || '').split(',').map((s) => s.trim()).filter(Boolean);
      const done = keys.filter((k) => isDone(store[k])).length;
      const pct = keys.length ? Math.round((done / keys.length) * 100) : 0;
      el.querySelectorAll('.done-n').forEach((n) => { n.textContent = String(done); });
      el.querySelectorAll('.pct').forEach((n) => { n.textContent = pct + '%'; });
      el.querySelectorAll('.bar > i').forEach((n) => { n.style.width = pct + '%'; });
      if (el.tagName === 'LI') {
        el.classList.toggle('is-on', keys.length > 0 && done === keys.length);
        el.classList.toggle('is-part', done > 0 && done < keys.length);
      }
    });
  }
  /* كارت "كمّل من هنا" في الرئيسية: آخر درس فتحه من المتصفح ده */
  function paintResume() {
    const card = $('resume-card');
    if (!card) return;
    let last = null;
    try { last = JSON.parse(localStorage.getItem('ls-last:' + (uid || 'anon')) || 'null'); } catch (e) { last = null; }
    if (!last || !last.url || last.url.charAt(0) !== '/' || !last.title) return;
    if (isDone(readStore()[last.key])) return; // الدرس ده خلص: كارت السيرفر بيوجّه للي بعده
    const title = $('resume-title'); if (title) title.textContent = last.title;
    const meta = $('resume-meta');
    if (meta) {
      const step = last.step ? String(T.resumeStep || '').replace('{n}', last.step) : '';
      meta.textContent = [last.course, step].filter(Boolean).join(' · ');
    }
    const cta = $('resume-cta');
    if (cta) {
      cta.setAttribute('href', last.url);
      const lbl = card.getAttribute('data-cta');
      if (lbl) cta.textContent = lbl;
    }
  }
  window.addEventListener('ls:progress', paintProgress);
  document.addEventListener('DOMContentLoaded', paintProgress);
  paintProgress();
  paintResume();

  /* ---------- التخطيط (desktop / tablet / stack) ---------- */
  function layout() {
    const w = window.innerWidth;
    const l = w >= 1180 ? 'desktop' : w >= 800 ? 'tablet' : 'stack';
    if (root.getAttribute('data-layout') !== l) {
      root.setAttribute('data-layout', l);
      if (l === 'desktop') root.classList.remove('is-drawer');
    }
  }
  window.addEventListener('resize', layout);
  layout();

  /* ---------- رسالة "قريباً" ---------- */
  let toastTimer = null;
  function toast(msg) {
    const t = $('toast'), tx = $('toast-text');
    if (!t || !tx) return;
    tx.textContent = msg;
    t.classList.add('is-on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove('is-on'), 1800);
  }
  window.LS = { toast, progressKey: KEY, syncProgress, syncMisses };

  /* ---------- الوضع الليلي: انتقال دائري من الزرار ---------- */
  function applyTheme(t) {
    root.setAttribute('data-theme', t === 'dark' ? 'dark' : 'light');
    const m = document.querySelector('meta[name="theme-color"]');
    if (m) m.setAttribute('content', t === 'dark' ? '#211e1a' : '#f4ebe0');
  }
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-theme-toggle]');
    if (!btn) return;
    const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem(THEME_KEY, next); } catch (err) {}
    if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) { applyTheme(next); return; }
    const r = btn.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    const rad = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    const vt = document.startViewTransition(() => applyTheme(next));
    vt.ready.then(() => {
      root.animate({ clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${rad}px at ${x}px ${y}px)`] },
        { duration: 520, easing: 'cubic-bezier(.2,.7,.2,1)', pseudoElement: '::view-transition-new(root)' });
    }).catch(() => {});
  });

  /* ---------- الشجرة وبطاقة التقدّم ---------- */
  document.addEventListener('click', (e) => {
    const h = e.target.closest('.mod__head');
    if (h) {
      const mod = h.closest('.mod');
      mod.classList.toggle('is-open');
      h.setAttribute('aria-expanded', mod.classList.contains('is-open') ? 'true' : 'false');
      return;
    }
    const p = e.target.closest('.progress__head');
    if (p) {
      const box = p.closest('.progress');
      box.classList.toggle('is-open');
      p.setAttribute('aria-expanded', box.classList.contains('is-open') ? 'true' : 'false');
    }
  });

  /* ---------- القايمة الجانبية (موبايل/لوح) ---------- */
  document.addEventListener('click', (e) => {
    if (e.target.closest('[data-drawer-open]')) { root.classList.add('is-drawer'); return; }
    if (e.target.closest('[data-drawer-close]')) { root.classList.remove('is-drawer'); return; }
    if (root.classList.contains('is-drawer') && e.target.closest('.lesson a')) root.classList.remove('is-drawer');
  });

  /* ---------- قايمة اللغة + قايمة الحساب + "قريباً" ---------- */
  const langBtn = $('lang-btn'), langMenu = $('lang-menu');
  const acctBtn = $('acct-btn'), acctMenu = $('acct-menu');
  function setLang(open) {
    if (!langBtn || !langMenu) return;
    langBtn.classList.toggle('is-open', open);
    langBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    langMenu.classList.toggle('is-open', open);
    langMenu.setAttribute('aria-hidden', open ? 'false' : 'true');
  }
  function setAcct(open) {
    if (!acctBtn || !acctMenu) return;
    acctBtn.classList.toggle('is-open', open);
    acctBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    acctMenu.classList.toggle('is-open', open);
    acctMenu.setAttribute('aria-hidden', open ? 'false' : 'true');
  }
  document.addEventListener('click', (e) => {
    const soon = e.target.closest('[data-soon]');
    if (soon) { setLang(false); setAcct(false); toast(soon.getAttribute('data-soon') + T.soonSuffix); return; }
    if (e.target.closest('#lang-btn')) { setAcct(false); setLang(!langMenu.classList.contains('is-open')); return; }
    if (e.target.closest('#acct-btn')) { setLang(false); setAcct(!acctMenu.classList.contains('is-open')); return; }
    if (langMenu && langMenu.classList.contains('is-open') && !e.target.closest('#lang-menu')) setLang(false);
    if (acctMenu && acctMenu.classList.contains('is-open') && !e.target.closest('#acct-menu')) setAcct(false);
  });

  /* ---------- البحث السريع ---------- */
  const sx = $('sx'), input = $('sx-input'), list = $('sx-list'), clearBtn = $('sx-clear'), countEl = $('sx-count');
  let index = null, items = [], sel = 0, opened = false;
  const FOLDERS = ['sand', 'violet', 'green', 'orange', 'blue', 'teal', 'rose', 'slate', 'olive'];
  const norm = (s) => String(s || '').toLowerCase().replace(/[\u064B-\u0652\u0640]/g, '').replace(/[أإآ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه');

  function loadIndex() {
    if (index) return Promise.resolve(index);
    return fetch('/api/search-index/').then((r) => r.json()).then((d) => { index = d.lessons || []; return index; }).catch(() => { index = []; return index; });
  }
  function mark(text, q) {
    const t = String(text || '');
    if (!q) return esc(t);
    const i = norm(t).indexOf(q);
    if (i < 0) return esc(t);
    return esc(t.slice(0, i)) + '<mark>' + esc(t.slice(i, i + q.length)) + '</mark>' + esc(t.slice(i + q.length));
  }
  function openSearch() {
    if (!sx) return;
    sx.hidden = false; opened = true;
    requestAnimationFrame(() => sx.classList.add('is-open'));
    loadIndex().then(() => run(input.value));
    setTimeout(() => input.focus(), 30);
  }
  function closeSearch() {
    if (!sx || !opened) return;
    opened = false; sx.classList.remove('is-open');
    setTimeout(() => { if (!opened) sx.hidden = true; }, 200);
  }
  function run(raw) {
    if (!index) return;
    const store = readStore();
    const q = norm(raw.trim());
    clearBtn.hidden = !raw;
    const secOrder = [], groups = {};
    let n = 0, lessonsN = 0, conceptsN = 0;
    index.forEach((l) => {
      const hit = !q || norm(l.title).includes(q) || norm(l.desc).includes(q) || norm(l.section).includes(q) || (l.alt && norm(l.alt).includes(q));
      const rows = [];
      if (hit) rows.push({ kind: 'lesson', l });
      if (q) l.concepts.forEach((c) => { if (norm(c.t).includes(q) || norm(c.x).includes(q) || (c.alt && norm(c.alt).includes(q))) rows.push({ kind: 'concept', l, c }); });
      rows.forEach((r) => {
        if (!groups[l.section]) { groups[l.section] = []; secOrder.push(l.section); }
        groups[l.section].push(r); n++;
        if (r.kind === 'lesson') lessonsN++; else conceptsN++;
      });
    });
    items = [];
    if (!n) {
      list.innerHTML = `<div class="sx__empty"><div class="sx__empty-title">${T.searchEmpty.replace('{q}', esc(raw))}</div><p>${esc(T.searchTry)}</p>
        <div class="sx__chips">${['Load Balancer', 'Cache', 'HTTP', 'Python', 'Agent'].map((s) => `<button type="button" data-q="${esc(s)}">${esc(s)}</button>`).join('')}</div></div>`;
      countEl.textContent = '';
      return;
    }
    let html = '';
    secOrder.forEach((sec, si) => {
      html += `<div class="sx__group"><span>${String(si + 1).padStart(2, '0')} · ${esc(sec)}</span><span>${groups[sec].length}</span></div>`;
      groups[sec].forEach((r) => {
        const k = items.length; items.push(r);
        const l = r.l;
        const f = FOLDERS[si % FOLDERS.length];
        const url = r.kind === 'concept' ? l.url + '#/' + r.c.n : l.url;
        const done = isDone(store[l.key]);
        if (r.kind === 'lesson') {
          html += `<a class="sx__item${k === sel ? ' is-sel' : ''}" href="${esc(url)}" data-i="${k}">
            <span class="sx__icon"><svg class="folder folder--${f}" width="18" height="18" viewBox="0 0 24 24"><use href="#i-folder"/></svg></span>
            <span class="sx__main"><span class="sx__title">${mark(l.title, q)}<span class="sx__meta">${esc(l.course)}</span></span><span class="sx__text">${mark(l.desc, q)}</span></span>
            <span class="sx__side">${done ? '<span class="sx__done">✓</span>' : ''}<span class="sx__steps">${l.steps} ${esc(T.stepUnit)}</span><kbd class="sx__enter" dir="ltr">↵</kbd></span></a>`;
        } else {
          html += `<a class="sx__item${k === sel ? ' is-sel' : ''}" href="${esc(url)}" data-i="${k}">
            <span class="sx__icon sx__icon--concept"><svg class="i" width="16" height="16"><use href="#i-bulb"/></svg></span>
            <span class="sx__main"><span class="sx__title">${mark(r.c.t, q)}<span class="sx__meta">${esc(l.title)}</span></span><span class="sx__text">${mark(r.c.x, q)}</span></span>
            <span class="sx__side"><span class="sx__chip">${esc(T.conceptChip)}</span><kbd class="sx__enter" dir="ltr">↵</kbd></span></a>`;
        }
      });
    });
    list.innerHTML = html;
    if (sel >= items.length) sel = 0;
    countEl.textContent = `${lessonsN} ${T.lessonsUnit}${conceptsN ? ' · ' + conceptsN + ' ' + T.conceptsUnit : ''}`;
    paintSel(false);
  }
  function paintSel(scroll) {
    list.querySelectorAll('.sx__item').forEach((el, k) => el.classList.toggle('is-sel', k === sel));
    if (scroll !== false) { const el = list.querySelector('.sx__item.is-sel'); if (el) el.scrollIntoView({ block: 'nearest' }); }
  }
  document.addEventListener('click', (e) => {
    if (e.target.closest('[data-search-open]')) { openSearch(); return; }
    if (e.target.closest('[data-search-close]')) { closeSearch(); return; }
    const c = e.target.closest('.sx__chips button');
    if (c) { input.value = c.getAttribute('data-q'); sel = 0; run(input.value); input.focus(); return; }
    if (e.target.closest('#sx-clear')) { input.value = ''; sel = 0; run(''); input.focus(); }
  });
  if (input) input.addEventListener('input', () => { sel = 0; run(input.value); });
  if (list) list.addEventListener('mousemove', (e) => {
    const it = e.target.closest('.sx__item'); if (!it) return;
    const k = +it.getAttribute('data-i'); if (k !== sel) { sel = k; paintSel(false); }
  });
  document.addEventListener('keydown', (e) => {
    const typing = /^(INPUT|TEXTAREA)$/.test((document.activeElement || {}).tagName || '');
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); opened ? closeSearch() : openSearch(); return; }
    if (e.key === '/' && !typing && !opened) { e.preventDefault(); openSearch(); return; }
    if (e.key === 'Escape') {
      if (opened) { closeSearch(); return; }
      setLang(false); setAcct(false); root.classList.remove('is-drawer'); return;
    }
    if (!opened) return;
    if (e.key === 'ArrowDown') { e.preventDefault(); sel = Math.min(items.length - 1, sel + 1); paintSel(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(0, sel - 1); paintSel(); }
    else if (e.key === 'Enter') {
      const el = list.querySelectorAll('.sx__item')[sel];
      if (el) { e.preventDefault(); window.location.href = el.getAttribute('href'); }
    }
  });
})();
