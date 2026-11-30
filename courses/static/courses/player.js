/* ============================================================
   player.js — مشغّل الدرس: خطوة بخطوة، مع مسرح الرسم، لوحة الشرح،
   شريط الخطوات، والتقدّم المحفوظ في المتصفح.
   ============================================================ */
(function () {
  'use strict';

  const dataEl = document.getElementById('lesson-data');
  if (!dataEl) return;
  const D = JSON.parse(dataEl.textContent);
  const root = document.documentElement;

  const $ = (id) => document.getElementById(id);
  const canvas = $('stage-canvas');
  const guide = $('guide');
  const rail = $('rail-track');
  const metrics = $('stage-metrics');
  const legend = $('stage-legend');

  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const KEY = 'ls-progress-v1';
  let store = {};
  try { store = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { store = {}; }
  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(store)); } catch (e) {} };

  const steps = D.steps.concat([{ type: 'summary' }]);
  const N = steps.length;
  const exercises = D.steps.filter((s) => s.type === 'quiz' || s.type === 'build').length;

  const CHAPTER = {
    note: ['شرح', 'chapter--idea'],
    phrase: ['عبارة', 'chapter--green'],
    dialog: ['حوار', 'chapter--green'],
    diagram: ['رسم', ''],
    code: ['كود', 'chapter--code'],
    quiz: ['تمرين', 'chapter--quiz'],
    build: ['تركيب', 'chapter--quiz'],
    summary: ['ملخص', 'chapter--recap'],
  };
  const SHORT = { note: 'شرح', phrase: 'عبارة', dialog: 'حوار', diagram: 'رسم', code: 'كود', quiz: 'سؤال', build: 'تركيب', summary: 'ملخص' };

  const L = { i: 0, sub: 0, score: 0, total: 0, picked: {}, answered: {}, built: {}, tried: {}, scene: null, sceneFor: -1, paused: false };

  const subMax = (st) => (st.type === 'dialog' ? (st.lines || []).length : st.type === 'diagram' ? (st.frames || []).length : 1);
  const sub = () => Math.max(1, Math.min(L.sub || 1, subMax(steps[L.i])));
  const isMulti = (st) => st.type === 'dialog' || st.type === 'diagram';

  function stepDone(st, i) {
    if (st.type === 'dialog' || st.type === 'diagram') return (L.sub || 1) >= subMax(st);
    if (st.type === 'quiz' || st.type === 'build') return L.answered[i] === 'ok';
    return true;
  }

  /* ---------- شريط الخطوات ---------- */
  function buildRail() {
    if (!rail) return;
    rail.innerHTML = steps.map((st, k) => {
      const label = st.type === 'summary' ? 'ملخص' : (st.title || st.q || st.prompt || st.t || SHORT[st.type] || '').toString();
      const short = label.length > 14 ? label.slice(0, 13) + '…' : label;
      return `<button class="rail-item" data-step="${k}" type="button" title="${esc(label)}">
        <span class="b">${k + 1}</span><span class="l">${esc(short)}</span></button>`;
    }).join('');
  }

  function paintRail() {
    if (!rail) return;
    const cur = L.i;
    const cnt = document.getElementById('rail-count');
    if (cnt) cnt.textContent = `خطوة ${L.i + 1} من ${N}`;
    rail.querySelectorAll('.rail-item').forEach((el, k) => {
      el.classList.toggle('cur', k === cur);
      el.classList.toggle('done', k < cur || (k === cur && stepDone(steps[k], k)));
    });
  }

  /* ---------- المقاييس ---------- */
  function paintMetrics(flash) {
    if (!metrics) return;
    const done = steps.slice(0, L.i).filter((s, k) => stepDone(s, k)).length;
    const pct = Math.round((L.i / (N - 1)) * 100);
    const doneEx = Object.keys(L.answered).filter((k) => L.answered[k] === 'ok').length;
    const finished = L.i === N - 1;
    const cells = [
      ['الخطوة', `${L.i + 1} / ${N}`, '▤'],
      ['مكتمل', `${pct}%`, '◔'],
      ['تمارين', `${doneEx} / ${exercises}`, '✎'],
      ['الوقت', `${D.lesson.minutes || Math.max(3, Math.round(N * 1.2))} د`, '⏱'],
      ['الحالة', finished ? 'خلصت' : L.paused ? 'موقوف' : 'جاري', finished ? '✓' : '●'],
    ];
    metrics.innerHTML = cells.map((c, k) => `<div class="metric${flash && flash.indexOf(k) >= 0 ? ' flash' : ''}${k === 4 && finished ? ' ok' : ''}">
      <span class="k"><span aria-hidden="true">${c[2]}</span>${esc(c[0])}</span>
      <span class="v" dir="ltr">${esc(c[1])}</span></div>`).join('');
    if (flash) setTimeout(() => metrics.querySelectorAll('.flash').forEach((e) => e.classList.remove('flash')), 900);
  }

  /* ---------- خلفية المسرح: رسم الدرس باهت ورا بطاقات الشرح ---------- */
  let bgScene = null;
  function ensureBackdrop(currentIdx) {
    const bg = $('stage-bg');
    if (!bg) return;
    const dIdx = D.steps.findIndex((s) => s.type === 'diagram');
    const isDiagramNow = steps[currentIdx].type === 'diagram';
    if (dIdx < 0 || isDiagramNow) { bg.style.display = 'none'; bg.innerHTML = ''; bgScene = null; return; }
    bg.style.display = 'flex';
    if (bgScene) return;
    const d = D.steps[dIdx];
    bgScene = window.IsoScene(bg, {
      nodes: d.nodes,
      frames: [{ hl: (d.nodes || []).map((_, k) => k), text: '' }],
      static: true,
      title: d.title,
    });
    if (bgScene) bgScene.setFrame(0, false);
  }

  /* ---------- المسرح ---------- */
  function stageNote(st) {
    canvas.innerHTML = `<div class="stepcard">
      <div class="kicker">${esc(SHORT[st.type])}</div>
      ${st.title ? `<h3>${esc(st.title)}</h3>` : ''}
      <p>${esc(st.text || '')}</p>
    </div>`;
  }

  function stagePhrase(st) {
    const dots = st.n ? `<div class="dots">${Array.from({ length: st.n }, (_, k) => `<i style="animation-delay:${k * 60}ms"></i>`).join('')}</div>` : '';
    const canSpeak = 'speechSynthesis' in window;
    canvas.innerHTML = `<div class="stepcard">
      <div class="kicker">عبارة</div>
      <div class="bigphrase" dir="${/[\u0600-\u06FF]/.test(st.t || '') ? 'rtl' : 'ltr'}">${esc(st.t)}</div>
      ${st.p ? `<div class="pron">${esc(st.p)}</div>` : ''}
      ${st.a ? `<div class="mean">${esc(st.a)}</div>` : ''}
      ${dots}
      ${canSpeak ? `<div class="say"><button class="btn" data-say="${esc(st.t)}" type="button">🔊 اسمع النطق</button></div>` : ''}
    </div>`;
  }

  function stageDialog(st) {
    const upto = sub();
    const lines = (st.lines || []).slice(0, upto);
    canvas.innerHTML = `<div class="stepcard">
      <div class="kicker">حوار · <span dir="ltr">${upto} / ${(st.lines || []).length}</span></div>
      <div class="chat">${lines.map((ln) => `<div class="bubble ${ln[0] === 'B' ? 'b' : ''}">
        <div class="tx" dir="auto">${esc(ln[1])}</div>
        ${ln[2] ? `<div class="tr">${esc(ln[2])}</div>` : ''}</div>`).join('')}</div>
    </div>`;
  }

  function stageDiagram(st, animate) {
    if (L.sceneFor !== L.i || !L.scene) {
      if (L.scene) L.scene.destroy();
      canvas.innerHTML = '';
      L.scene = window.IsoScene(canvas, { nodes: st.nodes, frames: st.frames, title: st.title });
      L.sceneFor = L.i;
      animate = false;
    }
    if (L.scene) L.scene.setFrame(sub() - 1, animate);
  }

  function stageCode(st) {
    canvas.innerHTML = `<div class="stepcard">
      <div class="kicker">كود</div>
      ${st.title ? `<h3>${esc(st.title)}</h3>` : ''}
      <pre class="codeblock">${esc(st.code)}</pre>
      ${st.out ? `<div class="code-lbl">الناتج</div><pre class="codeblock out">${esc(st.out)}</pre>` : ''}
    </div>`;
  }

  function stageQuiz(st) {
    const picked = L.picked[L.i] || [];
    const ok = L.answered[L.i] === 'ok';
    const ltr = !/[\u0600-\u06FF]/.test((st.opts || []).join(''));
    canvas.innerHTML = `<div class="stepcard">
      <div class="kicker">اختار إجابة</div>
      <h3>${esc(st.q)}</h3>
      <div class="opts">${(st.opts || []).map((o, k) => {
        const cls = picked.indexOf(k) >= 0 ? (k === st.ans ? 'right' : 'wrong') : '';
        return `<button class="opt ${ltr ? 'ltr ' : ''}${cls}" data-opt="${k}" type="button" ${ok ? 'disabled' : ''}>${esc(o)}</button>`;
      }).join('')}</div>
      ${ok ? `<div class="fb ok">✓ صح. ${esc(st.why || '')}</div>` : picked.length ? `<div class="fb bad">✗ مش صح، جرّب تاني.</div>` : ''}
    </div>`;
  }

  function stageBuild(st) {
    const words = shuffle(wordsOf(st), L.i);
    L.built[L.i] = L.built[L.i] || [];
    const cur = L.built[L.i];
    const ok = L.answered[L.i] === 'ok';
    canvas.innerHTML = `<div class="stepcard">
      <div class="kicker">رتّب الجملة</div>
      <h3>${esc(st.prompt)}</h3>
      <div class="build-ans">${cur.map((w, k) => `<button class="chip" data-unbuild="${k}" type="button">${esc(words[w])}</button>`).join('')}</div>
      <div class="bank">${words.map((w, k) => `<button class="chip ${cur.indexOf(k) >= 0 ? 'used' : ''}" data-build="${k}" type="button">${esc(w)}</button>`).join('')}</div>
      ${ok ? `<div class="fb ok">✓ تمام! الجملة: ${esc(st.answer)}</div>` : `<div class="say" style="justify-content:flex-start;margin-top:12px"><button class="btn btn--green" data-check="1" type="button">تحقق</button></div>`}
      ${L.tried[L.i] && !ok ? `<div class="fb bad">✗ الترتيب مش مظبوط، جرّب تاني.</div>` : ''}
    </div>`;
  }

  function stageSummary() {
    const phrases = D.steps.filter((s) => s.type === 'phrase');
    const pct = exercises ? Math.round((L.score / exercises) * 100) : 100;
    const review = phrases.length ? `<div class="review">${phrases.map((p) => `<div><span>${esc(p.a)}</span><b dir="auto">${esc(p.t)}</b></div>`).join('')}</div>` : '';
    canvas.innerHTML = `<div class="stepcard summary-card">
      <div class="trophy" aria-hidden="true">
        <svg width="54" height="54" viewBox="0 0 54 54" fill="none">
          <circle cx="27" cy="27" r="22" fill="var(--green-tile)" stroke="var(--ink)" stroke-width="2"/>
          <path d="m18 27.5 6.5 6.5L37 21" stroke="var(--ink)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </div>
      <h3>خلصت الدرس</h3>
      <div class="score-row">
        <div class="score-pill">إجابات صح من أول مرة<b dir="ltr">${L.score} / ${exercises}</b></div>
        <div class="score-pill">النتيجة<b dir="ltr">${pct}%</b></div>
      </div>
      ${review}
      <div class="summary-actions">
        ${D.next ? `<a class="btn btn--green btn--wide" href="${esc(D.next.url)}">الدرس التالي: ${esc(D.next.title)}</a>` : ''}
        <a class="btn btn--wide" href="${esc(D.courseUrl)}">رجوع للكورس</a>
      </div>
    </div>`;
  }

  function wordsOf(st) {
    const ans = String(st.answer || '').split(/\s+/).filter(Boolean);
    const extra = (st.extra || []).filter(Boolean);
    return ans.concat(extra);
  }

  function shuffle(arr, seed) {
    const r = arr.slice();
    let s = seed * 9301 + 49297;
    for (let k = r.length - 1; k > 0; k--) {
      s = (s * 9301 + 49297) % 233280;
      const j = Math.floor((s / 233280) * (k + 1));
      [r[k], r[j]] = [r[j], r[k]];
    }
    return r;
  }

  /* ---------- لوحة الشرح ---------- */
  function paintGuide(st) {
    if (!guide) return;
    const [chapName, chapCls] = CHAPTER[st.type] || ['شرح', ''];
    let title = st.title || '';
    let body = '';
    let callout = '';
    let changed = '';

    if (st.type === 'note') {
      title = st.title || 'فكرة';
      body = st.text ? `<p>${esc(st.text)}</p>` : '';
    } else if (st.type === 'phrase') {
      title = 'العبارة';
      body = `<p>${esc(st.a || '')}</p>`;
      if (st.note) callout = { k: 'ملاحظة', t: st.note, cls: 'callout--green', ic: '✎' };
    } else if (st.type === 'dialog') {
      title = 'حوار قصير';
      const lines = st.lines || [];
      const cur = lines[sub() - 1];
      body = cur ? `<p>${esc(cur[1])}</p><p>${esc(cur[2] || '')}</p>` : '';
    } else if (st.type === 'diagram') {
      title = st.title || 'الرسم';
      const f = (st.frames || [])[sub() - 1] || {};
      body = `<p>${esc(f.text || '')}</p>`;
      const names = (f.hl || []).map((k) => (st.nodes || [])[k]).filter(Boolean);
      if (names.length) {
        const colors = ['#d0683a', '#7fc278', '#7c63d0', '#2f86ce', '#e3ae3c', '#a83a58'];
        changed = `<div class="changed"><span class="k">اللي بيتحرّك</span><ul>${names.map((nm, k) => `<li><i style="background:${colors[k % colors.length]}"></i><span>${esc(nm)}</span></li>`).join('')}</ul></div>`;
      }
    } else if (st.type === 'code') {
      title = st.title || 'كود';
      body = st.text ? `<p>${esc(st.text)}</p>` : '';
    } else if (st.type === 'quiz') {
      title = st.q || 'سؤال';
      if (L.answered[L.i] === 'ok') {
        body = `<p>${esc(st.why || 'إجابة صحيحة.')}</p>`;
        callout = { k: 'فكرة', t: 'الإجابة الصح اتسجلت في تقدّمك.', cls: 'callout--green', ic: '✓' };
      } else {
        body = `<p>اختار الإجابة اللي تشوفها صح من المسرح.</p>`;
      }
    } else if (st.type === 'build') {
      title = st.prompt || 'رتّب الجملة';
      body = `<p>${L.answered[L.i] === 'ok' ? 'الجملة اتظبطت: ' + esc(st.answer) : 'اضغط الكلمات بالترتيب من المسرح.'}</p>`;
    } else if (st.type === 'summary') {
      title = 'خلصت الدرس';
      body = `<p>${esc(D.title)} — ${N - 1} خطوة خلصت.</p>`;
      callout = { k: 'الخطوة الجاية', t: D.next ? `الدرس التالي: ${D.next.title}` : 'ارجع للكورس تختار درس تاني.', cls: 'callout--green', ic: '→' };
    }

    const multi = isMulti(st);
    const atEnd = multi ? sub() >= subMax(st) : true;
    const nextLabel = L.i === N - 1 ? 'خلصت' : (multi && !atEnd ? 'التالي' : (L.i === N - 2 ? 'إنهاء' : 'التالي'));

    guide.innerHTML = `
      <div class="guide-meta">
        <span class="eyebrow">خطوة <span dir="ltr">${L.i + 1} / ${N}</span></span>
        <span class="chapter ${chapCls}">${esc(chapName)}</span>
      </div>
      <div class="guide-body">
        <h2>${esc(title)}</h2>
        ${body}
        ${callout ? `<div class="callout ${callout.cls}"><span class="ic">${callout.ic}</span><div><span class="k">${esc(callout.k)}</span><p>${esc(callout.t)}</p></div></div>` : ''}
        ${changed}
      </div>
      <div class="guide-actions">
        <button class="btn" data-prev="1" type="button" ${L.i === 0 && sub() === 1 ? 'disabled' : ''}>→ السابق</button>
        <button class="btn btn--green" data-next="1" type="button" ${L.i === N - 1 ? 'disabled' : ''}>${esc(nextLabel)} ←</button>
      </div>
      <div class="keys"><b>←</b> خطوة · <b>R</b> إعادة · <b>مسافة</b> إيقاف</div>`;
  }

  /* ---------- الرسم الكامل ---------- */
  function render(animate) {
    const st = steps[L.i];
    if (st.type === 'note') stageNote(st);
    else if (st.type === 'phrase') stagePhrase(st);
    else if (st.type === 'dialog') stageDialog(st);
    else if (st.type === 'diagram') stageDiagram(st, animate !== false);
    else if (st.type === 'code') stageCode(st);
    else if (st.type === 'quiz') stageQuiz(st);
    else if (st.type === 'build') stageBuild(st);
    else stageSummary();
    ensureBackdrop(L.i);
    if (legend) legend.style.display = st.type === 'diagram' ? '' : 'none';
    paintGuide(st);
    paintRail();
    paintMetrics(animate === 'nav' ? [0, 1] : null);
    if (st.type === 'summary') markDone();
  }

  function markDone() {
    if (!store[D.key]) {
      store[D.key] = { done: 1, at: Date.now() };
      persist();
      document.querySelectorAll('[data-key]').forEach((el) => {
        if (el.getAttribute('data-key') === D.key) el.classList.add('done');
      });
      window.dispatchEvent(new CustomEvent('ls:progress'));
    }
  }

  /* ---------- التنقل ---------- */
  function next() {
    const st = steps[L.i];
    if (isMulti(st) && sub() < subMax(st)) { L.sub = sub() + 1; render(true); return; }
    if (L.i >= N - 1) return;
    L.i += 1; L.sub = 1; render('nav');
  }
  function prev() {
    const st = steps[L.i];
    if (isMulti(st) && sub() > 1) { L.sub = sub() - 1; render(true); return; }
    if (L.i === 0) return;
    L.i -= 1;
    const p = steps[L.i];
    L.sub = isMulti(p) ? subMax(p) : 1;
    render('nav');
  }
  function go(k) { if (k >= 0 && k < N) { L.i = k; L.sub = 1; render('nav'); } }

  /* ---------- الأحداث ---------- */
  document.addEventListener('click', (e) => {
    const t = e.target.closest('[data-next],[data-prev],[data-step],[data-opt],[data-build],[data-unbuild],[data-check],[data-say],[data-replay],[data-pause]');
    if (!t) return;
    if (t.hasAttribute('data-next')) return next();
    if (t.hasAttribute('data-prev')) return prev();
    if (t.hasAttribute('data-step')) return go(+t.getAttribute('data-step'));
    if (t.hasAttribute('data-say')) return speak(t.getAttribute('data-say'), D.speech);
    if (t.hasAttribute('data-replay')) {
      const st = steps[L.i];
      if (st.type === 'diagram' && L.scene) L.scene.replay();
      else render(true);
      return;
    }
    if (t.hasAttribute('data-pause')) {
      L.paused = !L.paused;
      const st = steps[L.i];
      if (st.type === 'diagram' && L.scene) { L.paused ? L.scene.pause() : L.scene.play(); }
      t.textContent = L.paused ? '▶ تشغيل' : '⏸ إيقاف';
      paintMetrics();
      return;
    }
    if (t.hasAttribute('data-opt')) {
      const st = steps[L.i];
      const k = +t.getAttribute('data-opt');
      L.picked[L.i] = L.picked[L.i] || [];
      if (L.picked[L.i].indexOf(k) < 0) L.picked[L.i].push(k);
      if (k === st.ans) { L.answered[L.i] = 'ok'; if (L.picked[L.i].length === 1) L.score += 1; }
      render(true);
      return;
    }
    if (t.hasAttribute('data-build')) {
      const k = +t.getAttribute('data-build');
      const cur = L.built[L.i] || (L.built[L.i] = []);
      if (L.answered[L.i] !== 'ok' && cur.indexOf(k) < 0) { cur.push(k); L.tried[L.i] = 0; render(true); }
      return;
    }
    if (t.hasAttribute('data-unbuild')) {
      if (L.answered[L.i] !== 'ok') { L.built[L.i].splice(+t.getAttribute('data-unbuild'), 1); render(true); }
      return;
    }
    if (t.hasAttribute('data-check')) {
      const st = steps[L.i];
      const words = shuffle(wordsOf(st), L.i);
      const got = (L.built[L.i] || []).map((k) => words[k]).join(' ');
      if (got === String(st.answer).trim()) {
        L.answered[L.i] = 'ok';
        if (!L.tried[L.i]) L.score += 1;
      } else { L.tried[L.i] = 1; }
      render(true);
      return;
    }
  });

  function speak(text, lang) {
    try {
      const u = new SpeechSynthesisUtterance(text);
      u.lang = lang || 'en-US';
      u.rate = 0.85;
      speechSynthesis.cancel();
      speechSynthesis.speak(u);
    } catch (e) { /* المتصفح مش بيدعم النطق */ }
  }

  document.addEventListener('keydown', (e) => {
    if (e.target.matches('input,textarea')) return;
    if (e.key === 'ArrowLeft') { e.preventDefault(); next(); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); prev(); }
    else if (e.key === ' ' && !e.target.matches('button,a')) { e.preventDefault(); const b = document.querySelector('[data-pause]'); if (b) b.click(); }
    else if (e.key === 'r' || e.key === 'R') { const b = document.querySelector('[data-replay]'); if (b) b.click(); }
  });

  /* ---------- بدء ---------- */
  buildRail();
  // ?step=3 يفتح الدرس على الخطوة الثالثة (مفيد للمشاركة والتجربة)
  const qs = new URLSearchParams(location.search);
  const startAt = parseInt(qs.get('step') || '1', 10);
  if (startAt > 1) { L.i = Math.max(0, Math.min(N - 1, startAt - 1)); L.sub = 1; }
  render(false);
  window.LessonPlayer = { go, next, prev, state: L };
})();
