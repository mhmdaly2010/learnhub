/* ============================================================
   progress.js — الواجهة العامة: التقدّم، الوضع الليلي، شجرة المحتوى،
   والبحث السريع (Ctrl+K).
   ============================================================ */
(function () {
  'use strict';

  const KEY = 'ls-progress-v1';
  const THEME_KEY = 'ls-theme';

  function readStore() {
    try { return JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { return {}; }
  }

  function paintProgress() {
    const store = readStore();
    const doneKeys = Object.keys(store).filter((k) => store[k]);
    const total = doneKeys.length;

    ['done-total', 'done-total-2', 'done-total-3'].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(total);
    });

    document.querySelectorAll('[data-key]').forEach((el) => {
      if (store[el.getAttribute('data-key')]) {
        el.classList.add('done');
        const n = el.querySelector('.num');
        if (n) n.textContent = '✓';
      }
    });

    document.querySelectorAll('[data-keys]').forEach((el) => {
      const keys = (el.getAttribute('data-keys') || '').split(',').map((s) => s.trim()).filter(Boolean);
      const done = keys.filter((k) => store[k]).length;
      const pct = keys.length ? Math.round((done / keys.length) * 100) : 0;
      el.querySelectorAll('.done-n').forEach((n) => { n.textContent = String(done); });
      el.querySelectorAll('.pct').forEach((n) => { n.textContent = pct + '%'; });
      el.querySelectorAll('.bar > i').forEach((n) => { n.style.width = pct + '%'; });
    });
  }

  /* ---------- الوضع الليلي ---------- */
  function applyTheme(t) {
    document.documentElement.setAttribute('data-theme', t === 'dark' ? 'dark' : 'light');
    const m = document.querySelector('meta[name="theme-color"]');
    if (m) m.setAttribute('content', t === 'dark' ? '#1e1a16' : '#f4ebe0');
  }
  let theme = 'light';
  try { theme = localStorage.getItem(THEME_KEY) || 'light'; } catch (e) {}
  const qTheme = new URLSearchParams(location.search).get('theme');
  if (qTheme === 'dark' || qTheme === 'light') theme = qTheme;
  if (theme === 'dark') applyTheme('dark');

  document.addEventListener('click', (e) => {
    const t = e.target.closest('[data-theme-toggle]');
    if (!t) return;
    theme = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    applyTheme(theme);
    try { localStorage.setItem(THEME_KEY, theme); } catch (err) {}
  });

  /* ---------- شجرة المحتوى ---------- */
  const treeEl = document.querySelector('.tree');
  if (treeEl && window.matchMedia('(max-width: 820px)').matches) treeEl.classList.add('collapsed');
  document.addEventListener('click', (e) => {
    const h = e.target.closest('.tree-head');
    if (h && window.matchMedia('(max-width: 820px)').matches) treeEl && treeEl.classList.toggle('collapsed');
  });

  document.addEventListener('click', (e) => {
    const b = e.target.closest('.sec-btn');
    if (!b) return;
    const sec = b.closest('.sec');
    if (!sec) return;
    sec.classList.toggle('open');
    b.setAttribute('aria-expanded', sec.classList.contains('open') ? 'true' : 'false');
  });

  /* ---------- البحث ---------- */
  const modal = document.getElementById('search-modal');
  const input = document.getElementById('search-input');
  const results = document.getElementById('search-results');
  let sel = -1;
  let timer = null;

  function openSearch() {
    if (!modal) return;
    modal.classList.add('open');
    setTimeout(() => input && input.focus(), 20);
  }
  function closeSearch() {
    if (!modal) return;
    modal.classList.remove('open');
    sel = -1;
  }
  function paintSel() {
    if (!results) return;
    results.querySelectorAll('.result').forEach((el, k) => el.classList.toggle('sel', k === sel));
  }
  function runSearch(q) {
    if (!results) return;
    if (q.trim().length < 2) { results.innerHTML = '<div class="empty">اكتب حرفين على الأقل.</div>'; return; }
    results.innerHTML = '<div class="empty">بيدوّر…</div>';
    fetch('/api/search/?q=' + encodeURIComponent(q))
      .then((r) => r.json())
      .then((d) => {
        const list = (d.results || []);
        if (!list.length) { results.innerHTML = '<div class="empty">مفيش نتايج. جرّب كلمة تانية.</div>'; return; }
        results.innerHTML = list.map((r) => `<a class="result" href="${r.url}">
            <span>${escapeHtml(r.title)}</span>
            <span class="rs">${escapeHtml(r.section)}</span>
          </a>`).join('');
        sel = 0; paintSel();
      })
      .catch(() => { results.innerHTML = '<div class="empty">البحث مش شغال دلوقتي.</div>'; });
  }
  function escapeHtml(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  }

  document.addEventListener('click', (e) => {
    if (e.target.closest('[data-search-open]')) return openSearch();
    if (e.target.closest('[data-search-close]')) return closeSearch();
    if (modal && modal.classList.contains('open') && e.target === modal) return closeSearch();
  });
  document.addEventListener('input', (e) => {
    if (e.target !== input) return;
    clearTimeout(timer);
    const q = input.value;
    timer = setTimeout(() => runSearch(q), 220);
  });
  document.addEventListener('keydown', (e) => {
    const typing = /^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName);
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openSearch(); return; }
    if (e.key === 'Escape') return closeSearch();
    if (!modal || !modal.classList.contains('open')) return;
    const items = results ? Array.from(results.querySelectorAll('.result')) : [];
    if (e.key === 'ArrowDown') { e.preventDefault(); sel = Math.min(items.length - 1, sel + 1); paintSel(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(0, sel - 1); paintSel(); }
    else if (e.key === 'Enter' && items[sel]) { e.preventDefault(); window.location.href = items[sel].getAttribute('href'); }
    else if (typing && e.key === 'Enter' && items[0]) { window.location.href = items[0].getAttribute('href'); }
  });

  window.addEventListener('ls:progress', paintProgress);
  document.addEventListener('DOMContentLoaded', paintProgress);
  paintProgress();
})();
