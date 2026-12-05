/* ============================================================
   player.js — مشغّل الدرس: مسرح متحرك + عدّادات + شريط خطوات +
   لوحة شرح (شارة، فكرة أساسية، إيه اللي اتغيّر، قراءة بصوت عالي)
   + أهداف الدرس، والتقدّم محفوظ في المتصفح. الرابط: #/رقم-الخطوة
   ============================================================ */
(function () {
  'use strict';

  const dataEl = document.getElementById('lesson-data');
  if (!dataEl) return;
  const D = JSON.parse(dataEl.textContent);
  const root = document.documentElement;
  const $ = (id) => document.getElementById(id);
  const stage = $('stage'), canvas = $('stage-canvas'), guide = $('guide'), rail = $('rail-track'), hud = $('stage-metrics'), legend = $('stage-legend');
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const ic = (name, size, cls) => `<svg class="i ${cls || ''}" width="${size || 14}" height="${size || 14}"><use href="#i-${name}"/></svg>`;
  const rich = (s) => esc(s).replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/\{\{([^}]+)\}\}/g, '<span class="term">$1</span>');

  const KEY = 'ls-progress-v1';
  let store = {};
  try { store = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { store = {}; }
  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(store)); } catch (e) {} };
  const pref = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) {} return null; };

  const steps = D.steps.concat([{ type: 'summary' }]);
  const N = steps.length;
  const exercises = D.steps.filter((s) => s.type === 'quiz' || s.type === 'build').length;
  const rtl = root.getAttribute('dir') === 'rtl';

  const CHAPTERS = {
    problem: ['المشكلة', 'red'], idea: ['الفكرة', 'violet'], technique: ['التقنية', 'blue'], solution: ['الحل', 'green'],
    review: ['مراجعة', 'amber'], warn: ['تحذير', 'red'], recap: ['ملخص', 'ink'], sand: ['شرح', 'sand'],
  };
  const SHORT = { note: 'شرح', phrase: 'عبارة', dialog: 'حوار', diagram: 'رسم', code: 'كود', quiz: 'سؤال', build: 'تركيب', summary: 'ملخص' };

  function chapterOf(st, i) {
    if (st.chapter && CHAPTERS[st.chapter]) return CHAPTERS[st.chapter];
    if (st.type === 'summary') return CHAPTERS.recap;
    if (st.type === 'note') return i === 0 ? CHAPTERS.problem : CHAPTERS.idea;
    if (st.type === 'diagram' || st.type === 'code') return CHAPTERS.technique;
    if (st.type === 'quiz' || st.type === 'build') return CHAPTERS.review;
    if (st.type === 'dialog') return CHAPTERS.solution;
    return CHAPTERS.idea;
  }

  const L = { i: 0, sub: 1, maxI: 0, score: 0, picked: {}, answered: {}, built: {}, tried: {}, scene: null, sceneKey: '', paused: false, hudPrev: [] };
  const subMax = (st) => (st.type === 'dialog' ? (st.lines || []).length : st.type === 'diagram' ? (st.frames || []).length : 1);
  const isMulti = (st) => st.type === 'dialog' || st.type === 'diagram';
  const sub = () => Math.max(1, Math.min(L.sub || 1, subMax(steps[L.i])));
  function stepDone(st, i) {
    if (isMulti(st)) return i < L.i || (L.sub || 1) >= subMax(st);
    if (st.type === 'quiz' || st.type === 'build') return L.answered[i] === 'ok';
    return true;
  }

  /* ---------- شريط الخطوات ---------- */
  function buildRail() {
    rail.style.setProperty('--n', N);
    rail.parentElement.style.setProperty('--n', N);
    rail.innerHTML = steps.map((st, k) => {
      const label = st.type === 'summary' ? 'ملخص' : (st.title || st.q || st.prompt || st.t || SHORT[st.type] || '').toString();
      const short = label.length > 22 ? label.slice(0, 21) + '…' : label;
      return `<li data-step="${k}"><button type="button" data-step="${k}" title="${esc(label)}"><span class="timeline__dot">${k + 1}</span><span class="timeline__label">${esc(short)}</span></button></li>`;
    }).join('');
    const tl = $('timeline');
    const tight = () => tl.classList.toggle('is-tight', rail.clientWidth / N < 78);
    tight(); window.addEventListener('resize', tight);
  }
  function paintRail() {
    $('rail-count').textContent = `خطوة ${L.i + 1} من ${N}`;
    rail.querySelectorAll('li').forEach((el, k) => {
      el.classList.toggle('is-current', k === L.i);
      el.classList.toggle('is-done', k < L.i);
    });
    const fill = $('rail-fill');
    if (fill) fill.style.width = (N > 1 ? (L.i / (N - 1)) * 100 : 0) + '%';
  }

  /* ---------- العدّادات فوق المسرح ---------- */
  function paintHud() {
    const st = steps[L.i];
    const finished = L.i === N - 1;
    let cells = [];
    if (st.metrics && st.metrics.length) {
      cells = st.metrics.map((m) => [m[0], m[1], 'good', 'signal']);
    } else {
      const doneEx = Object.keys(L.answered).filter((k) => L.answered[k] === 'ok').length;
      cells.push(['الخطوة', `${L.i + 1} / ${N}`, '', 'list']);
      cells.push(['التقدّم', `${Math.round((L.i / (N - 1)) * 100)}%`, finished ? 'good' : '', 'signal']);
      if (L.scene && st.type === 'diagram') {
        const inf = L.scene.info();
        cells.push(['الحركة', `${Math.max(0, (inf.hl || []).length - 1)} قفزة`, '', 'bolt']);
      }
      if (exercises) cells.push(['تمارين', `${doneEx} / ${exercises}`, doneEx === exercises ? 'good' : doneEx ? 'warn' : '', 'check']);
      cells.push(['الحالة', finished ? 'خلصت' : L.paused ? 'موقوف' : 'جاري', finished ? 'good' : L.paused ? 'warn' : '', 'clock']);
    }
    hud.innerHTML = cells.map((c, k) => {
      const changed = L.hudPrev[k] !== undefined && L.hudPrev[k] !== c[1];
      return `<div class="chip${changed ? ' is-changed' : ''}" data-level="${c[2]}"><span class="chip__label">${ic(c[3], 11)}${esc(c[0])}</span><span class="chip__value${changed ? ' is-swap' : ''}" dir="auto">${esc(c[1])}</span></div>`;
    }).join('');
    L.hudPrev = cells.map((c) => c[1]);
  }

  /* ---------- المشهد ---------- */
  const diagStep = D.steps.find((s) => s.type === 'diagram') || null;
  function ensureScene(kind, st) {
    // kind: 'frames' (خطوة رسم) | 'backdrop' (باقي الخطوات)
    const key = kind === 'frames' ? 'f' + L.i : 'b';
    if (L.scene && L.sceneKey === key) return false;
    if (L.scene) L.scene.destroy();
    canvas.classList.remove('is-cards'); canvas.innerHTML = '';
    if (kind === 'frames') {
      L.scene = window.IsoScene(canvas, { nodes: st.nodes, frames: st.frames, title: st.title, onZoom: onZoom });
    } else if (diagStep) {
      L.scene = window.IsoScene(canvas, { nodes: diagStep.nodes, frames: [{ hl: [], text: '' }], static: true, title: diagStep.title, onZoom: onZoom });
    } else {
      L.scene = window.IsoScene(canvas, { nodes: ['أنت', D.lesson.course], kinds: ['laptop', 'window'], frames: [{ hl: [], text: '' }], static: true, title: D.title, onZoom: onZoom });
    }
    L.sceneKey = key;
    return true;
  }
  function destroyScene() { if (L.scene) { L.scene.destroy(); L.scene = null; L.sceneKey = ''; } onZoom(false); }
  function onZoom(z) { const b = stage.querySelector('[data-fit]'); if (b) b.hidden = !z; }

  /* ---------- بطاقات المسرح للأنواع التفاعلية ---------- */
  function cardWrap(html) { destroyScene(); canvas.classList.add('is-cards'); canvas.innerHTML = html; }

  function stagePhrase(st) {
    const dots = st.n ? `<div class="dots">${Array.from({ length: st.n }, (_, k) => `<i style="animation-delay:${k * 60}ms"></i>`).join('')}</div>` : '';
    const canSpeak = 'speechSynthesis' in window;
    cardWrap(`<div class="stepcard"><div class="kicker">عبارة</div>
      <div class="bigphrase" dir="${/[\u0600-\u06FF]/.test(st.t || '') ? 'rtl' : 'ltr'}">${esc(st.t)}</div>
      ${st.p ? `<div class="pron">${esc(st.p)}</div>` : ''}${st.a ? `<div class="mean">${esc(st.a)}</div>` : ''}${dots}
      ${canSpeak ? `<div class="say"><button class="btn" data-say="${esc(st.t)}" type="button">${ic('speak', 14)} اسمع النطق</button></div>` : ''}</div>`);
  }
  function stageDialog(st) {
    const upto = sub();
    const lines = (st.lines || []).slice(0, upto);
    cardWrap(`<div class="stepcard"><div class="kicker">حوار · <span dir="ltr">${upto} / ${(st.lines || []).length}</span></div>
      <div class="chat">${lines.map((ln) => `<div class="bubble ${ln[0] === 'B' ? 'b' : ''}"><div class="tx" dir="auto">${esc(ln[1])}</div>${ln[2] ? `<div class="tr">${esc(ln[2])}</div>` : ''}</div>`).join('')}</div></div>`);
  }
  function stageCode(st) {
    cardWrap(`<div class="stepcard" style="width:min(680px,100%)"><div class="kicker">كود</div>${st.title ? `<h3>${esc(st.title)}</h3>` : ''}
      <pre class="codeblock">${esc(st.code)}</pre>${st.out ? `<div class="code-lbl">الناتج</div><pre class="codeblock out">${esc(st.out)}</pre>` : ''}</div>`);
  }
  function stageQuiz(st) {
    const picked = L.picked[L.i] || [];
    const ok = L.answered[L.i] === 'ok';
    const ltr = !/[\u0600-\u06FF]/.test((st.opts || []).join(''));
    cardWrap(`<div class="stepcard"><div class="kicker">اختار إجابة</div><h3>${esc(st.q)}</h3>
      <div class="opts">${(st.opts || []).map((o, k) => {
        const cls = picked.indexOf(k) >= 0 ? (k === st.ans ? 'right' : 'wrong') : '';
        return `<button class="opt ${ltr ? 'ltr ' : ''}${cls}" data-opt="${k}" type="button" ${ok ? 'disabled' : ''}>${esc(o)}</button>`;
      }).join('')}</div>
      ${ok ? `<div class="fb ok">✓ صح. ${esc(st.why || '')}</div>` : picked.length ? `<div class="fb bad">✗ مش صح، جرّب تاني.</div>` : ''}</div>`);
  }
  function wordsOf(st) { return String(st.answer || '').split(/\s+/).filter(Boolean).concat((st.extra || []).filter(Boolean)); }
  function shuffle(arr, seed) {
    const r = arr.slice(); let s = seed * 9301 + 49297;
    for (let k = r.length - 1; k > 0; k--) { s = (s * 9301 + 49297) % 233280; const j = Math.floor((s / 233280) * (k + 1)); [r[k], r[j]] = [r[j], r[k]]; }
    return r;
  }
  function stageBuild(st) {
    const words = shuffle(wordsOf(st), L.i);
    L.built[L.i] = L.built[L.i] || [];
    const cur = L.built[L.i];
    const ok = L.answered[L.i] === 'ok';
    cardWrap(`<div class="stepcard"><div class="kicker">رتّب الجملة</div><h3>${esc(st.prompt)}</h3>
      <div class="build-ans">${cur.map((w, k) => `<button class="chip" data-unbuild="${k}" type="button">${esc(words[w])}</button>`).join('')}</div>
      <div class="bank">${words.map((w, k) => `<button class="chip ${cur.indexOf(k) >= 0 ? 'used' : ''}" data-build="${k}" type="button">${esc(w)}</button>`).join('')}</div>
      ${ok ? `<div class="fb ok">✓ تمام! الجملة: ${esc(st.answer)}</div>` : `<div class="say"><button class="btn btn--green" data-check="1" type="button">تحقق</button></div>`}
      ${L.tried[L.i] && !ok ? `<div class="fb bad">✗ الترتيب مش مظبوط، جرّب تاني.</div>` : ''}</div>`);
  }
  function stageSummary() {
    const phrases = D.steps.filter((s) => s.type === 'phrase');
    const pct = exercises ? Math.round((L.score / exercises) * 100) : 100;
    const review = phrases.length ? `<div class="review">${phrases.map((p) => `<div><span>${esc(p.a)}</span><b dir="auto">${esc(p.t)}</b></div>`).join('')}</div>` : '';
    cardWrap(`<div class="stepcard summary-card"><div class="trophy" aria-hidden="true"><svg width="54" height="54" viewBox="0 0 54 54" fill="none"><circle cx="27" cy="27" r="22" fill="var(--green-tile)" stroke="var(--ink)" stroke-width="2"/><path d="m18 27.5 6.5 6.5L37 21" stroke="var(--ink)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>
      <h3>خلصت الدرس</h3>
      ${exercises ? `<div class="score-row"><div class="score-pill">إجابات صح من أول مرة<b dir="ltr">${L.score} / ${exercises}</b></div><div class="score-pill">النتيجة<b dir="ltr">${pct}%</b></div></div>` : ''}
      ${review}<div class="summary-actions">${D.next ? `<a class="btn btn--green btn--wide" href="${esc(D.next.url)}">الدرس التالي: ${esc(D.next.title)}</a>` : ''}<a class="btn btn--wide" href="${esc(D.courseUrl)}">رجوع للكورس</a></div></div>`);
  }

  /* ---------- لوحة الشرح ---------- */
  function guideModel(st) {
    let title = st.title || '', paras = [], callout = st.callout || null, changes = st.changes || null;
    const split = (t) => String(t || '').split(/\n+/).map((x) => x.trim()).filter(Boolean);
    if (st.type === 'note') { title = st.title || 'فكرة'; paras = split(st.text); }
    else if (st.type === 'phrase') { title = 'العبارة'; paras = split(st.a); if (st.note && !callout) callout = { kind: 'tip', text: st.note }; }
    else if (st.type === 'dialog') { title = 'حوار قصير'; const cur = (st.lines || [])[sub() - 1]; if (cur) paras = [cur[1], cur[2] || ''].filter(Boolean); }
    else if (st.type === 'diagram') {
      title = st.title || 'الرسم';
      const f = (st.frames || [])[sub() - 1] || {};
      paras = split(f.text);
      if (!changes && L.scene) {
        const inf = L.scene.info(), nm = (i) => (st.nodes || [])[i];
        const ch = [];
        (inf.added || []).forEach((i) => ch.push(['+', nm(i)]));
        (inf.moved || []).forEach((m) => ch.push(['~', `${nm(m[0])} ← ${nm(m[1])}`.replace('←', '→')]));
        if (ch.length) changes = ch;
      }
    } else if (st.type === 'code') { title = st.title || 'كود'; paras = split(st.text); }
    else if (st.type === 'quiz') {
      title = st.q || 'سؤال';
      if (L.answered[L.i] === 'ok') { paras = split(st.why || 'إجابة صحيحة.'); if (!callout) callout = { kind: 'tip', text: 'الإجابة الصح اتسجلت في تقدّمك.' }; }
      else paras = ['اختار الإجابة اللي تشوفها صح من المسرح.'];
    } else if (st.type === 'build') {
      title = st.prompt || 'رتّب الجملة';
      paras = [L.answered[L.i] === 'ok' ? 'الجملة اتظبطت: ' + st.answer : 'اضغط الكلمات بالترتيب من المسرح.'];
    } else if (st.type === 'summary') {
      title = 'خلصت الدرس'; paras = [`${D.title} — ${N - 1} خطوة خلصت.`];
      callout = { kind: 'next', text: D.next ? `الدرس التالي: ${D.next.title}` : 'ارجع للكورس تختار درس تاني.' };
    }
    return { title, paras, callout, changes };
  }

  let slide = 0, speakOn = pref('ls-speak') === '1', voiceName = pref('ls-voice') || '', speakQ = 0, speakTimer = null;
  const canTTS = 'speechSynthesis' in window;

  function paintGuide(st) {
    const m = guideModel(st);
    const [chapName, chapCol] = chapterOf(st, L.i);
    const multi = isMulti(st);
    const atEnd = multi ? sub() >= subMax(st) : true;
    const nextStep = steps[L.i + 1];
    let nextLabel;
    if (multi && !atEnd) nextLabel = 'التالي';
    else if (!nextStep) nextLabel = 'خلصت';
    else nextLabel = 'التالي: ' + (nextStep.type === 'summary' ? 'ملخص' : (nextStep.title || nextStep.q || nextStep.prompt || nextStep.t || SHORT[nextStep.type]));
    const icons = { warn: 'warn', tip: 'bulb', insight: 'sparkle', next: 'arrow-right' };
    const titles = { warn: 'خد بالك', tip: 'ملاحظة', insight: 'فكرة أساسية', next: 'الجاي' };
    const co = m.callout ? `<div class="callout callout--${m.callout.kind || 'insight'}" data-read><span class="callout__icon">${ic(icons[m.callout.kind] || 'sparkle', 15)}</span><div><div class="callout__title">${titles[m.callout.kind] || titles.insight}</div><p>${rich(m.callout.text)}</p></div></div>` : '';
    const ch = m.changes && m.changes.length ? `<div class="changes"><div class="eyebrow">إيه اللي اتغيّر</div><ul>${m.changes.map((c) => `<li class="chg chg--${c[0] === '+' ? 'add' : c[0] === '-' ? 'del' : 'mod'}"><b>${c[0] === '+' ? '+' : c[0] === '-' ? '−' : '~'}</b><span>${rich(c[1])}</span></li>`).join('')}</ul></div>` : '';
    const long = nextLabel.length > 22;
    const wasContent = guide.querySelector('.guide__content');
    guide.innerHTML = `
      <div class="guide__meta">
        <span class="eyebrow">خطوة <span dir="ltr">${L.i + 1} / ${N}</span></span>
        <span class="guide__meta-end">
          ${canTTS ? `<span class="speak${speakOn ? ' is-on' : ''}"><button class="speak__btn${speakOn ? ' is-on' : ''}" type="button" data-speak aria-pressed="${speakOn}" aria-label="قراءة بصوت عالي">${ic('speak', 14)}</button><button class="speak__voice" type="button" data-voice aria-expanded="false" aria-label="اختيار الصوت">${ic('chev-down', 10, 'speak__chev')}</button><div class="voice-menu" id="voice-menu"></div></span>` : ''}
          <span class="chapter chapter--${chapCol} is-in" style="--slide:${slide}px">${esc(chapName)}</span>
        </span>
      </div>
      <div class="guide__content is-in" id="guide-content" style="--slide:${slide}px">
        <h2 class="guide__title" data-read>${rich(m.title)}</h2>
        <div class="guide__body">${m.paras.map((p) => `<p data-read>${rich(p)}</p>`).join('')}</div>
        ${co}${ch}
      </div>
      <div class="guide__nav">
        <button class="btn-ghost" id="back" data-prev type="button" ${L.i === 0 && sub() === 1 ? 'disabled' : ''}>${ic('arrow-right', 15, 'i-dir')} السابق</button>
        <button class="btn-pop btn-next" id="next" data-next type="button" ${L.i === N - 1 ? 'disabled' : ''}><span class="btn-next__label${long ? ' is-long' : ''}">${esc(nextLabel)}</span>${ic('arrow-left', 15, 'i-dir')}</button>
      </div>
      <div class="guide__hint"><kbd dir="ltr">←</kbd><kbd dir="ltr">→</kbd> خطوة · <kbd dir="ltr">R</kbd> إعادة · <kbd dir="ltr">Space</kbd> إيقاف</div>`;
    if (wasContent === null) { /* أول رسم */ }
    paintGoals();
    if (speakOn) startSpeak();
  }

  function paintGoals() {
    document.querySelectorAll('#goals li').forEach((li) => {
      const hit = +li.getAttribute('data-step') <= L.maxI;
      li.classList.toggle('is-on', hit);
    });
  }

  /* ---------- قراءة بصوت عالي مع تظليل ---------- */
  function voices() { try { return speechSynthesis.getVoices() || []; } catch (e) { return []; } }
  function pickVoice() {
    const vs = voices();
    return vs.find((v) => v.name === voiceName) || vs.find((v) => /^ar/i.test(v.lang)) || null;
  }
  function stopSpeak() {
    speakQ++;
    try { speechSynthesis.cancel(); } catch (e) {}
    const sp = guide.querySelector('.speak'); if (sp) sp.classList.remove('is-speaking');
    guide.classList.remove('is-paused');
    guide.querySelectorAll('.is-reading').forEach((e) => e.classList.remove('is-reading'));
  }
  function startSpeak() {
    stopSpeak();
    const my = speakQ;
    const blocks = Array.from(guide.querySelectorAll('[data-read]'));
    const sp = guide.querySelector('.speak');
    let k = 0;
    function next() {
      if (my !== speakQ || k >= blocks.length) { if (my === speakQ && sp) sp.classList.remove('is-speaking'); blocks.forEach((b) => b.classList.remove('is-reading')); return; }
      const b = blocks[k++];
      blocks.forEach((x) => x.classList.toggle('is-reading', x === b));
      const u = new SpeechSynthesisUtterance(b.textContent);
      const v = pickVoice(); u.lang = v ? v.lang : 'ar-SA'; if (v) u.voice = v; u.rate = 0.95;
      u.onend = next; u.onerror = () => { if (my === speakQ) next(); };
      speechSynthesis.speak(u);
    }
    if (sp) sp.classList.add('is-speaking');
    try { next(); } catch (e) {}
  }
  function paintVoiceMenu() {
    const m = $('voice-menu'); if (!m) return;
    const vs = voices();
    const ar = vs.filter((v) => /^ar/i.test(v.lang));
    const list = ar.length ? ar : vs.slice(0, 12);
    const cur = pickVoice();
    m.innerHTML = `<div class="voice-menu__head">الصوت</div>` + (list.length ? list.map((v) => `<button class="voice-menu__item${cur && cur.name === v.name ? ' is-on' : ''}" type="button" data-voice-name="${esc(v.name)}"><span class="voice-menu__tick">${cur && cur.name === v.name ? ic('check', 11) : ''}</span><span class="voice-menu__names"><b>${esc(v.name)}</b><span>${esc(v.lang)}</span></span></button>`).join('') : '<div class="voice-menu__empty">مفيش أصوات متاحة على الجهاز ده.</div>')
      + (ar.length ? '' : '<div class="voice-menu__note">مفيش صوت عربي متثبّت على جهازك. ضيف صوت عربي من إعدادات النظام عشان القراءة تطلع بالعربي.</div>');
  }

  /* ---------- الرسم الكامل ---------- */
  function render(mode) {
    const st = steps[L.i];
    stopSpeak();
    L.maxI = Math.max(L.maxI, L.i);
    if (st.type === 'diagram') {
      const fresh = ensureScene('frames', st);
      L.scene.setFrame(sub() - 1, !fresh || mode !== false);
    } else if (st.type === 'note') {
      ensureScene('backdrop');
      L.scene.setFrame(0, false);
    } else if (st.type === 'phrase') stagePhrase(st);
    else if (st.type === 'dialog') stageDialog(st);
    else if (st.type === 'code') stageCode(st);
    else if (st.type === 'quiz') stageQuiz(st);
    else if (st.type === 'build') stageBuild(st);
    else stageSummary();
    legend.style.display = st.type === 'diagram' || st.type === 'note' ? '' : 'none';
    if (L.scene && L.paused) L.scene.pause();
    paintGuide(st);
    paintRail();
    paintHud();
    try { history.replaceState(null, '', location.pathname + location.search + (L.i ? '#/' + (L.i + 1) : '')); } catch (e) {}
    if (L.i >= N - 2) markDone();
  }

  function markDone() {
    if (!store[D.key]) {
      store[D.key] = { done: 1, at: Date.now() };
      persist();
      window.dispatchEvent(new CustomEvent('ls:progress'));
    }
  }

  /* ---------- التنقل ---------- */
  function next() {
    const st = steps[L.i];
    slide = rtl ? -14 : 14;
    if (isMulti(st) && sub() < subMax(st)) { L.sub = sub() + 1; render(true); return; }
    if (L.i >= N - 1) return;
    L.i += 1; L.sub = 1; render(true);
  }
  function prev() {
    const st = steps[L.i];
    slide = rtl ? 14 : -14;
    if (isMulti(st) && sub() > 1) { L.sub = sub() - 1; render(true); return; }
    if (L.i === 0) return;
    L.i -= 1;
    const p = steps[L.i];
    L.sub = isMulti(p) ? subMax(p) : 1;
    render(true);
  }
  function go(k) { if (k >= 0 && k < N && k !== L.i) { slide = (k > L.i) === rtl ? -14 : 14; L.i = k; L.sub = 1; render(true); } }

  function togglePause() {
    L.paused = !L.paused;
    if (L.scene) (L.paused ? L.scene.pause() : L.scene.play());
    if (speechSynthesis && canTTS) { try { L.paused ? speechSynthesis.pause() : speechSynthesis.resume(); } catch (e) {} guide.classList.toggle('is-paused', L.paused); }
    const b = $('pause-btn');
    if (b) b.innerHTML = `${ic(L.paused ? 'play' : 'pause', 14)}<span>${L.paused ? 'تشغيل' : 'إيقاف'}</span>`;
    paintHud();
  }

  /* ---------- الأحداث ---------- */
  document.addEventListener('click', (e) => {
    const vm = e.target.closest('[data-voice-name]');
    if (vm) { voiceName = vm.getAttribute('data-voice-name'); pref('ls-voice', voiceName); paintVoiceMenu(); if (speakOn) startSpeak(); return; }
    const t = e.target.closest('[data-next],[data-prev],[data-step],[data-opt],[data-build],[data-unbuild],[data-check],[data-say],[data-replay],[data-pause],[data-fit],[data-expand],[data-speak],[data-voice]');
    const menu = $('voice-menu');
    if (menu && menu.classList.contains('is-open') && !e.target.closest('.speak')) { menu.classList.remove('is-open'); const vb = guide.querySelector('[data-voice]'); if (vb) vb.setAttribute('aria-expanded', 'false'); }
    if (!t) return;
    if (t.hasAttribute('data-next')) return next();
    if (t.hasAttribute('data-prev')) return prev();
    if (t.hasAttribute('data-step')) return go(+t.getAttribute('data-step'));
    if (t.hasAttribute('data-say')) return say(t.getAttribute('data-say'), D.speech);
    if (t.hasAttribute('data-speak')) {
      speakOn = !speakOn; pref('ls-speak', speakOn ? '1' : '0');
      t.classList.toggle('is-on', speakOn); t.setAttribute('aria-pressed', String(speakOn));
      if (speakOn) startSpeak(); else stopSpeak();
      return;
    }
    if (t.hasAttribute('data-voice')) {
      const m = $('voice-menu'); paintVoiceMenu();
      const open = !m.classList.contains('is-open'); m.classList.toggle('is-open', open); t.setAttribute('aria-expanded', String(open));
      return;
    }
    if (t.hasAttribute('data-fit')) { if (L.scene) L.scene.fit(); return; }
    if (t.hasAttribute('data-expand')) { const on = stage.classList.toggle('is-full'); root.classList.toggle('has-full', on); return; }
    if (t.hasAttribute('data-replay')) { L.paused = false; const b = $('pause-btn'); if (b) b.innerHTML = `${ic('pause', 14)}<span>إيقاف</span>`; if (L.scene) L.scene.replay(); else render(true); paintHud(); return; }
    if (t.hasAttribute('data-pause')) return togglePause();
    if (t.hasAttribute('data-opt')) {
      const st = steps[L.i], k = +t.getAttribute('data-opt');
      L.picked[L.i] = L.picked[L.i] || [];
      if (L.picked[L.i].indexOf(k) < 0) L.picked[L.i].push(k);
      if (k === st.ans) { L.answered[L.i] = 'ok'; if (L.picked[L.i].length === 1) L.score += 1; }
      render(false); return;
    }
    if (t.hasAttribute('data-build')) {
      const k = +t.getAttribute('data-build'), cur = L.built[L.i] || (L.built[L.i] = []);
      if (L.answered[L.i] !== 'ok' && cur.indexOf(k) < 0) { cur.push(k); L.tried[L.i] = 0; render(false); }
      return;
    }
    if (t.hasAttribute('data-unbuild')) { if (L.answered[L.i] !== 'ok') { L.built[L.i].splice(+t.getAttribute('data-unbuild'), 1); render(false); } return; }
    if (t.hasAttribute('data-check')) {
      const st = steps[L.i], words = shuffle(wordsOf(st), L.i);
      const got = (L.built[L.i] || []).map((k) => words[k]).join(' ');
      if (got === String(st.answer).trim()) { L.answered[L.i] = 'ok'; if (!L.tried[L.i]) L.score += 1; } else L.tried[L.i] = 1;
      render(false);
    }
  });

  function say(text, lang) {
    try { const u = new SpeechSynthesisUtterance(text); u.lang = lang || 'en-US'; u.rate = 0.85; speechSynthesis.cancel(); speechSynthesis.speak(u); } catch (e) {}
  }

  document.addEventListener('keydown', (e) => {
    if (e.target.matches('input,textarea') || e.ctrlKey || e.metaKey || e.altKey) return;
    if (document.getElementById('sx') && !document.getElementById('sx').hidden) return;
    const fwd = rtl ? 'ArrowLeft' : 'ArrowRight', back = rtl ? 'ArrowRight' : 'ArrowLeft';
    if (e.key === fwd) { e.preventDefault(); next(); }
    else if (e.key === back) { e.preventDefault(); prev(); }
    else if (e.key === ' ' && !e.target.matches('button,a')) { e.preventDefault(); togglePause(); }
    else if (e.key === 'r' || e.key === 'R') { const b = document.querySelector('[data-replay]'); if (b) b.click(); }
    else if (e.key === 'f' || e.key === 'F') { if (L.scene) L.scene.fit(); }
    else if (e.key === 'Home') { go(0); }
    else if (e.key === 'End') { go(N - 1); }
  });
  window.addEventListener('hashchange', () => { const k = parseHash(); if (k !== null && k !== L.i) go(k); });
  if (canTTS) { try { speechSynthesis.onvoiceschanged = () => paintVoiceMenu(); } catch (e) {} }

  function parseHash() {
    const m = /^#\/(\d+)$/.exec(location.hash || '');
    return m ? Math.max(0, Math.min(N - 1, +m[1] - 1)) : null;
  }

  /* ---------- بدء ---------- */
  buildRail();
  const qs = new URLSearchParams(location.search);
  const startAt = parseHash() !== null ? parseHash() + 1 : parseInt(qs.get('step') || '1', 10);
  if (startAt > 1) { L.i = Math.max(0, Math.min(N - 1, startAt - 1)); L.sub = 1; L.maxI = L.i; }
  render(false);
  window.LessonPlayer = { go, next, prev, state: L };
})();
