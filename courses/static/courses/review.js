/* ============================================================
   review.js — صفحة «راجع النهارده»: تقليب البطاقة، تقييمها،
   وبعت التقييم للسيرفر (SM-2 مبسّط في ReviewCard.schedule).
   ============================================================ */
(function () {
  'use strict';

  const box = document.getElementById('review-box');
  const dataEl = document.getElementById('review-queue');
  if (!box || !dataEl) return;

  let queue = [];
  try { queue = JSON.parse(dataEl.textContent || '[]') || []; } catch (e) { queue = []; }
  const total = queue.length;
  if (!total) return;

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const card = $('review-card');
  const actions = $('review-actions');
  const counterT = box.getAttribute('data-counter') || '{n} / {total}';
  let i = 0;
  let flipped = false;
  let busy = false;

  function getCookie(name) {
    const m = document.cookie.match(new RegExp('(?:^|;\\s*)' + name + '=([^;]+)'));
    return m ? decodeURIComponent(m[1]) : '';
  }

  function paint() {
    const c = queue[i];
    if (!c) { finish(); return; }
    flipped = false;
    card.classList.remove('is-flipped');
    actions.hidden = true;
    $('review-tag').textContent = c.is_new ? box.getAttribute('data-new') : box.getAttribute('data-due');
    $('review-front').textContent = c.front || '';
    $('review-hint').textContent = c.hint || '';
    $('review-back').textContent = c.back || '';
    $('review-course').textContent = [c.course, c.lesson].filter(Boolean).join(' · ');
    $('review-lesson').textContent = c.lesson || '';
    $('review-open').setAttribute('href', c.url || '#');
    $('review-count').textContent = counterT.replace('{n}', String(total - i)).replace('{total}', String(total));
    $('review-status').textContent = '';
  }

  function flip() {
    if (!queue[i]) return;
    flipped = !flipped;
    card.classList.toggle('is-flipped', flipped);
    actions.hidden = !flipped;
  }

  function finish() {
    const done = box.getAttribute('data-done') || '';
    const sub = (box.getAttribute('data-done-sub') || '').replace('{n}', String(total));
    box.innerHTML = '<b>' + esc(done) + '</b><p class="muted-copy" style="margin:6px 0 0">' + esc(sub) + '</p>';
  }

  function grade(g) {
    const c = queue[i];
    if (!c || busy) return;
    busy = true;
    $('review-status').textContent = '…';
    fetch('/api/review/', {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
      body: JSON.stringify({ id: c.id, grade: g }),
    })
      .then((r) => (r.ok ? r.json() : Promise.reject(r)))
      .then(() => { busy = false; i += 1; paint(); })
      .catch(() => {
        busy = false;
        $('review-status').textContent = '';
      });
  }

  card.addEventListener('click', flip);
  card.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); flip(); }
  });
  actions.addEventListener('click', (e) => {
    const b = e.target.closest('[data-grade]');
    if (b) grade(b.getAttribute('data-grade'));
  });
  document.addEventListener('keydown', (e) => {
    if (!flipped) {
      if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); flip(); }
      return;
    }
    const map = { 1: 'again', 2: 'hard', 3: 'good', 4: 'easy' };
    if (map[e.key]) { e.preventDefault(); grade(map[e.key]); }
  });

  paint();
})();
