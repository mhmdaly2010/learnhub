/* ============================================================
   player.js — مشغّل الدرس: مسرح متحرك + عدّادات + شريط خطوات +
   لوحة شرح (شارة، فكرة أساسية، إيه اللي اتغيّر، قراءة بصوت عالي)
   + أهداف الدرس، والتقدّم محفوظ في المتصفح. الرابط: #/رقم-الخطوة

   المسرح ليه وضعين (بييجي من الكورس في D.mode):
   - «رسم متحرك» diagram: مسرح الرسم للبرمجة والتقنية (زي الأول بالظبط).
   - «تفاعلي» interactive: كورسات اللغات — بطاقات بتتقلب، ترتيب جملة
     بالسحب، إكمال فراغ، توصيل، جداول منظمة، وخط زمني بيتحرك مع الخطوات.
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
  const canSay = (txt) => 'speechSynthesis' in window && !!txt;
  const sayBtn = (txt) => (canSay(txt) ? `<button class="say-mini" data-say="${esc(txt)}" type="button" aria-label="${esc(T.listen)}">${ic('speak', 12)}</button>` : '');
  const isRow = (l) => (l.match(/\|/g) || []).length >= 2 || /\s\|\s/.test(l);
  const isBullet = (l) => /^\s*[-•*]\s+/.test(l);
  /* نص عادي أو منسّق: فقرات + قوايم نقط + جداول بخطوط | — كل ده اختياري */
  function blocksHtml(text) {
    const lines = String(text == null ? '' : text).split(/\r?\n/);
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const raw = lines[i].trim();
      if (!raw) { i++; continue; }
      if (isRow(raw)) {
        const rows = [];
        while (i < lines.length && isRow(lines[i].trim())) { rows.push(lines[i].trim()); i++; }
        const cells = (r) => r.replace(/^\||\|$/g, '').split('|').map((c) => c.trim());
        let head = null, body = rows;
        if (rows.length >= 2 && /^[\s|:-]+$/.test(rows[1])) { head = rows[0]; body = rows.slice(2); }
        out.push(`<div class="datatable-wrap"><table class="datatable">${head ? `<thead><tr>${cells(head).map((c) => `<th>${rich(c)}</th>`).join('')}</tr></thead>` : ''}<tbody>${body.map((r) => `<tr>${cells(r).map((c) => `<td>${rich(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`);
        continue;
      }
      if (isBullet(raw)) {
        const items = [];
        while (i < lines.length && isBullet(lines[i].trim())) { items.push(lines[i].trim().replace(/^\s*[-•*]\s+/, '')); i++; }
        out.push(`<ul class="bullets">${items.map((t) => `<li>${rich(t)}</li>`).join('')}</ul>`);
        continue;
      }
      if (/^###\s+/.test(raw)) { out.push(`<h4 class="block-h">${rich(raw.replace(/^###\s+/, ''))}</h4>`); i++; continue; }
      out.push(`<p>${rich(raw)}</p>`);
      i++;
    }
    return out.join('');
  }

  const KEY = (window.LS && window.LS.progressKey) || 'ls-progress-v1';
  let store = {};
  try { store = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { store = {}; }
  const persist = () => { try { localStorage.setItem(KEY, JSON.stringify(store)); } catch (e) {} };
  const pref = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) {} return null; };
  const LAST_KEY = 'ls-last:' + (KEY.indexOf(':') >= 0 ? KEY.split(':').slice(1).join(':') : 'anon');
  function rememberLast() {
    try {
      localStorage.setItem(LAST_KEY, JSON.stringify({
        key: D.key,
        title: D.title,
        course: (D.lesson && D.lesson.course) || '',
        url: location.pathname + location.search,
        step: L.i + 1,
        at: Date.now(),
      }));
    } catch (e) {}
  }

  const MODE = D.mode === 'interactive' ? 'interactive' : 'diagram';
  const steps = D.steps.concat([{ type: 'summary' }]);
  const N = steps.length;
  const RULE = window.LessonRule || { // القاعدة نفسها في lesson-rule.js
    exerciseTotal: (list) => (list || []).filter((s) => s && ['quiz', 'build', 'gap', 'match'].indexOf(s.type) >= 0).length,
    exerciseDone: (answered, list) => Object.keys(answered || {}).filter((k) => answered[k] === 'ok' && list[+k] && ['quiz', 'build', 'gap', 'match'].indexOf(list[+k].type) >= 0).length,
    isComplete: (total, done) => !total || done >= total,
    stepLabel: (st, short, typeLabel) => {
      if (!st) return '';
      const own = [st.title, st.q, st.prompt].map((v) => (v == null ? '' : String(v).trim())).filter(Boolean)[0];
      if (own) return own;
      const word = st.t == null ? '' : String(st.t).trim();
      const mean = st.a == null ? '' : String(st.a).trim();
      if (st.type === 'phrase') return short ? (mean || typeLabel || '') : (word && mean ? word + ' (' + mean + ')' : (mean || typeLabel || ''));
      return word || typeLabel || '';
    },
  };
  const exercises = RULE.exerciseTotal(D.steps);
  const rtl = root.getAttribute('dir') === 'rtl';
  const i18nEl = $('ui-i18n');
  const T = Object.assign({
    lang: 'ar',
    chapters: {
      problem: ['المشكلة', 'red'], idea: ['الفكرة', 'violet'], technique: ['التقنية', 'blue'], solution: ['الحل', 'green'],
      review: ['مراجعة', 'amber'], warn: ['تحذير', 'red'], recap: ['ملخص', 'ink'], sand: ['شرح', 'sand'],
    },
    short: { note: 'شرح', phrase: 'عبارة', dialog: 'حوار', diagram: 'رسم', code: 'كود', quiz: 'سؤال', build: 'تركيب', summary: 'ملخص' },
    railCount: 'خطوة {i} من {n}',
    hud: { step: 'الخطوة', progress: 'التقدّم', motion: 'الحركة', time: 'الزمن', hop: 'قفزة', exercises: 'تمارين', status: 'الحالة', done: 'خلصت', paused: 'موقوف', running: 'جاري' },
    you: 'أنت',
    phraseKicker: 'عبارة',
    listen: 'اسمع النطق',
    dialogKicker: 'حوار',
    codeKicker: 'كود',
    output: 'الناتج',
    quizKicker: 'اختار إجابة',
    quizOk: '✓ صح. ',
    quizBad: '✗ مش صح، جرّب تاني.',
    buildKicker: 'رتّب الجملة',
    check: 'تحقق',
    buildOk: '✓ تمام! الجملة: ',
    buildBad: '✗ الترتيب مش مظبوط، جرّب تاني.',
    noteKicker: 'شرح',
    cardsKicker: 'بطاقات',
    cardFront: 'الوش',
    cardBack: 'الضهر',
    flip: 'اقلب البطاقة',
    gapKicker: 'كمّل الفراغ',
    gapOk: '✓ تمام، الفراغات صح.',
    gapBad: '✗ في فراغ مش مظبوط، جرّب تاني.',
    matchKicker: 'وصّل كل كلمة بمعناها',
    matchOk: '✓ التوصيل كله صح.',
    matchBad: '✗ مش صح، جرّب تاني.',
    tableKicker: 'جدول',
    timelineKicker: 'خط زمني',
    typeHere: 'اكتب هنا',
    summaryTitle: 'خلصت الدرس',
    firstTry: 'إجابات صح من أول مرة',
    score: 'النتيجة',
    nextLesson: 'الدرس التالي: ',
    backToCourse: 'رجوع للكورس',
    resumeStep: 'كمّل من الخطوة {n}',
    skippedTitle: 'خلصت من غير تمارين',
    skippedNote: 'حليت {done} من {total} تمارين. الدرس مش محسوب مكتمل لحد ما تخلص التمارين.',
    skippedBack: 'ارجع للتمارين',
    hudSkip: 'ناقص تمارين',
    guideDefaults: {
      note: 'فكرة', phrase: 'العبارة', dialog: 'حوار قصير', diagram: 'الرسم', code: 'كود',
      quiz: 'سؤال', quizOk: 'إجابة صحيحة.', quizTip: 'الإجابة الصح اتسجلت في تقدّمك.', quizPrompt: 'اختار الإجابة اللي تشوفها صح من المسرح.',
      build: 'رتّب الجملة', buildDone: 'الجملة اتظبطت: ', buildPrompt: 'اضغط الكلمات بالترتيب من المسرح.',
      summarySub: '{title} — {n} خطوة خلصت.', summaryNext: 'الدرس التالي: {next}', summaryBack: 'ارجع للكورس تختار درس تاني.',
    },
    calloutTitles: { warn: 'خد بالك', tip: 'ملاحظة', insight: 'فكرة أساسية', next: 'الجاي' },
    whatChanged: 'إيه اللي اتغيّر',
    stepPrefix: 'خطوة',
    next: 'التالي',
    done: 'خلصت',
    nextPrefix: 'التالي: ',
    prev: 'السابق',
    hint: '<kbd dir="ltr">←</kbd><kbd dir="ltr">→</kbd> خطوة · <kbd dir="ltr">R</kbd> إعادة · <kbd dir="ltr">Space</kbd> إيقاف',
    pause: 'إيقاف',
    play: 'تشغيل',
    voiceHead: 'الصوت',
    voiceEmpty: 'مفيش أصوات متاحة على الجهاز ده.',
    voiceNote: 'مفيش صوت عربي متثبّت على جهازك. ضيف صوت عربي من إعدادات النظام عشان القراءة تطلع بالعربي.',
    readAloud: 'قراءة بصوت عالي',
    chooseVoice: 'اختيار الصوت',
    voiceFallbackLang: 'ar-SA',
    speedLabel: 'سرعة الصوت',
    rateSlow: 'بطيء',
    rateNormal: 'عادي',
    rateFast: 'سريع',
  }, i18nEl ? JSON.parse(i18nEl.textContent || '{}') : {});

  const CHAPTERS = T.chapters;
  const SHORT = T.short;

  function chapterOf(st, i) {
    if (st.chapter && CHAPTERS[st.chapter]) return CHAPTERS[st.chapter];
    if (st.type === 'summary') return CHAPTERS.recap;
    if (st.type === 'note') return i === 0 ? CHAPTERS.problem : CHAPTERS.idea;
    if (st.type === 'diagram' || st.type === 'code') return CHAPTERS.technique;
    if (isExercise(st)) return CHAPTERS.review;
    if (st.type === 'table' || st.type === 'timeline') return CHAPTERS.technique;
    if (st.type === 'dialog') return CHAPTERS.solution;
    return CHAPTERS.idea;
  }

  const L = { i: 0, sub: 1, maxI: 0, score: 0, picked: {}, answered: {}, built: {}, tried: {}, scene: null, sceneKey: '', paused: false, hudPrev: [],
    flip: {}, gapVals: {}, matched: {}, matchSel: {}, matchWrong: {} };
  const subMax = (st) => (st.type === 'dialog' ? (st.lines || []).length
    : st.type === 'diagram' ? (st.frames || []).length
      : st.type === 'flashcards' ? (st.cards || []).length
        : st.type === 'timeline' ? (st.items || []).length : 1);
  const isMulti = (st) => st.type === 'dialog' || st.type === 'diagram' || st.type === 'flashcards' || st.type === 'timeline';
  const sub = () => Math.max(1, Math.min(L.sub || 1, subMax(steps[L.i])));
  const isExercise = (st) => st.type === 'quiz' || st.type === 'build' || st.type === 'gap' || st.type === 'match';
  function stepDone(st, i) {
    if (isMulti(st)) return i < L.i || (L.sub || 1) >= subMax(st);
    if (isExercise(st)) return L.answered[i] === 'ok';
    return true;
  }
  const exDoneCount = () => RULE.exerciseDone(L.answered, steps);
  /* أرقام التمارين اللي اتجربت وغلطت — بتروح للسيرفر تظهر في «نقاط ضعفك» */
  const missedIndexes = () => Object.keys(L.tried || {}).filter((k) => L.tried[k]).map(Number);
  const exercisesDone = () => RULE.isComplete(exercises, exDoneCount());

  /* ---------- شريط الخطوات ---------- */
  function buildRail() {
    rail.style.setProperty('--n', N);
    rail.parentElement.style.setProperty('--n', N);
    rail.innerHTML = steps.map((st, k) => {
      const typeLabel = SHORT[st.type] || '';
      const label = RULE.stepLabel(st, false, typeLabel);
      const short = RULE.stepLabel(st, true, typeLabel) || label;
      return `<li data-step="${k}"><button type="button" data-step="${k}" title="${esc(label)}"><span class="timeline__dot">${k + 1}</span><span class="timeline__label">${esc(short)}</span></button></li>`;
    }).join('');
    const tl = $('timeline');
    const tight = () => tl.classList.toggle('is-tight', rail.clientWidth / N < 78);
    tight(); window.addEventListener('resize', tight);
  }
  function paintRail() {
    $('rail-count').textContent = T.railCount.replace('{i}', L.i + 1).replace('{n}', N);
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
      cells.push([T.hud.step, `${L.i + 1} / ${N}`, '', 'list']);
      cells.push([T.hud.progress, `${Math.round((L.i / (N - 1)) * 100)}%`, finished ? 'good' : '', 'signal']);
      if (L.scene && st.type === 'diagram') {
        const inf = L.scene.info();
        cells.push([T.hud.motion, `${Math.max(0, (inf.hl || []).length - 1)} ${T.hud.hop}`, '', 'bolt']);
        if (inf.ms != null) cells.push([T.hud.time, `${inf.ms} ms`, inf.ms <= 50 ? 'good' : 'warn', 'clock']);
      }
      if (exercises) cells.push([T.hud.exercises, `${doneEx} / ${exercises}`, doneEx === exercises ? 'good' : doneEx ? 'warn' : '', 'check']);
      const allEx = exercisesDone();
      cells.push([T.hud.status, finished ? (allEx ? T.hud.done : T.hudSkip) : L.paused ? T.hud.paused : T.hud.running, finished ? (allEx ? 'good' : 'warn') : L.paused ? 'warn' : '', 'clock']);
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
      L.scene = window.IsoScene(canvas, { nodes: [T.you, D.lesson.course], kinds: ['laptop', 'window'], frames: [{ hl: [], text: '' }], static: true, title: D.title, onZoom: onZoom });
    }
    L.sceneKey = key;
    return true;
  }
  function destroyScene() { if (L.scene) { L.scene.destroy(); L.scene = null; L.sceneKey = ''; } onZoom(false); }
  function onZoom(z) { const b = stage.querySelector('[data-fit]'); if (b) b.hidden = !z; }

  /* ---------- بطاقات المسرح للأنواع التفاعلية ---------- */
  const RATES = { slow: 0.7, normal: 0.9, fast: 1.1 };
  const RATE_LABELS = { slow: T.rateSlow, normal: T.rateNormal, fast: T.rateFast };
  let rateKey = pref('ls-rate');
  if (!RATES[rateKey]) rateKey = 'normal';
  const sayRate = () => RATES[rateKey] || RATES.normal;
  function rateCtl() {
    return `<div class="ratectl" role="group" aria-label="${esc(T.speedLabel)}"><span class="ratectl__l">${esc(T.speedLabel)}</span>${Object.keys(RATES).map((k) => `<button type="button" class="ratectl__b${k === rateKey ? ' is-on' : ''}" data-rate="${k}" aria-pressed="${k === rateKey}">${esc(RATE_LABELS[k])}</button>`).join('')}</div>`;
  }
  function cardWrap(html) {
    destroyScene(); canvas.classList.add('is-cards');
    canvas.innerHTML = ('speechSynthesis' in window && html.indexOf('data-say=') !== -1 ? rateCtl() : '') + html;
  }

  function stagePhrase(st) {
    const dots = st.n ? `<div class="dots">${Array.from({ length: st.n }, (_, k) => `<i style="animation-delay:${k * 60}ms"></i>`).join('')}</div>` : '';
    const canSpeak = 'speechSynthesis' in window;
    cardWrap(`<div class="stepcard"><div class="kicker">${esc(T.phraseKicker)}</div>
      <div class="bigphrase" dir="${/[\u0600-\u06FF]/.test(st.t || '') ? 'rtl' : 'ltr'}">${esc(st.t)}</div>
      ${st.p ? `<div class="pron">${esc(st.p)}</div>` : ''}${st.a ? `<div class="mean">${esc(st.a)}</div>` : ''}${dots}
      ${canSpeak ? `<div class="say"><button class="btn" data-say="${esc(st.t)}" type="button">${ic('speak', 14)} ${esc(T.listen)}</button></div>` : ''}</div>`);
  }
  function stageDialog(st) {
    const upto = sub();
    const lines = (st.lines || []).slice(0, upto);
    cardWrap(`<div class="stepcard"><div class="kicker">${esc(T.dialogKicker)} · <span dir="ltr">${upto} / ${(st.lines || []).length}</span></div>
      <div class="chat">${lines.map((ln) => `<div class="bubble ${ln[0] === 'B' ? 'b' : ''}"><div class="tx" dir="auto">${esc(ln[1])}</div>${ln[2] ? `<div class="tr">${esc(ln[2])}</div>` : ''}${sayBtn(ln[1])}</div>`).join('')}</div></div>`);
  }
  function stageCode(st) {
    cardWrap(`<div class="stepcard" style="width:min(680px,100%)"><div class="kicker">${esc(T.codeKicker)}</div>${st.title ? `<h3>${esc(st.title)}</h3>` : ''}
      <pre class="codeblock">${esc(st.code)}</pre>${st.out ? `<div class="code-lbl">${esc(T.output)}</div><pre class="codeblock out">${esc(st.out)}</pre>` : ''}</div>`);
  }
  function stageQuiz(st) {
    const picked = L.picked[L.i] || [];
    const ok = L.answered[L.i] === 'ok';
    const ltr = !/[\u0600-\u06FF]/.test((st.opts || []).join(''));
    cardWrap(`<div class="stepcard"><div class="kicker">${esc(T.quizKicker)}</div><h3>${esc(st.q)}</h3>
      <div class="opts">${(st.opts || []).map((o, k) => {
        const cls = picked.indexOf(k) >= 0 ? (k === st.ans ? 'right' : 'wrong') : '';
        return `<button class="opt ${ltr ? 'ltr ' : ''}${cls}" data-opt="${k}" type="button" ${ok ? 'disabled' : ''}>${esc(o)}</button>`;
      }).join('')}</div>
      ${ok ? `<div class="fb ok">${esc(T.quizOk)}${esc(st.why || '')}</div>` : picked.length ? `<div class="fb bad">${esc(T.quizBad)}</div>` : ''}</div>`);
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
    cardWrap(`<div class="stepcard"><div class="kicker">${esc(T.buildKicker)}</div><h3>${esc(st.prompt)}</h3>
      <div class="build-ans" data-drop="ans">${cur.map((w, k) => `<button class="chip" data-unbuild="${k}" type="button" draggable="true">${esc(words[w])}</button>`).join('')}</div>
      <div class="bank" data-drop="bank">${words.map((w, k) => `<button class="chip ${cur.indexOf(k) >= 0 ? 'used' : ''}" data-build="${k}" type="button" draggable="true">${esc(w)}</button>`).join('')}</div>
      ${ok ? `<div class="fb ok">${esc(T.buildOk)}${esc(st.answer)}</div>` : `<div class="say"><button class="btn btn--green" data-check="1" type="button">${esc(T.check)}</button></div>`}
      ${L.tried[L.i] && !ok ? `<div class="fb bad">${esc(T.buildBad)}</div>` : ''}</div>`);
  }
  /* ---------- مسرح اللغات التفاعلي ---------- */
  function stageNote(st) {
    const t = st.title || '';
    cardWrap(`<div class="stepcard stepcard--note">${t ? `<div class="kicker">${esc(T.noteKicker)}</div><h3>${rich(t)}</h3>` : ''}<div class="note-body">${blocksHtml(st.text)}</div></div>`);
  }

  function stageFlashcards(st) {
    const cards = st.cards || [];
    const k = Math.max(0, Math.min(sub(), cards.length) - 1);
    const c = cards[k] || ['', '', ''];
    const flipped = !!L.flip[L.i + ':' + k];
    const dots = cards.map((_, j) => `<i class="${j === k ? 'is-on' : j < k ? 'is-past' : ''}"></i>`).join('');
    cardWrap(`<div class="stepcard stepcard--deck">
      <div class="kicker">${esc(T.cardsKicker)} · <span dir="ltr">${k + 1} / ${cards.length}</span></div>
      ${st.title ? `<h3>${rich(st.title)}</h3>` : ''}
      <button class="flipcard${flipped ? ' is-flipped' : ''}" type="button" data-flip="1" aria-pressed="${flipped}">
        <span class="flipcard__face flipcard__front"><span class="flipcard__tag">${esc(T.cardFront)}</span><span class="flipcard__word" dir="ltr">${esc(c[0])}</span></span>
        <span class="flipcard__face flipcard__back"><span class="flipcard__tag">${esc(T.cardBack)}</span><span class="flipcard__word" dir="auto">${esc(c[1])}</span>${c[2] ? `<span class="flipcard__hint">${esc(c[2])}</span>` : ''}</span>
      </button>
      <div class="deck-dots" aria-hidden="true">${dots}</div>
      <div class="say">
        <button class="btn" data-say="${esc(c[0])}" type="button">${ic('speak', 14)} ${esc(T.listen)}</button>
        <button class="btn btn--ghost" data-flip="1" type="button">${esc(T.flip)}</button>
      </div>
    </div>`);
  }

  function stageGap(st) {
    const ok = L.answered[L.i] === 'ok';
    const sents = st.sentences || [];
    const vals = L.gapVals[L.i] || (L.gapVals[L.i] = {});
    const opts = st.opts || [];
    const rows = sents.map((s, k) => {
      const parts = String(s).replace(/\s*___\s*/g, '___').split('___');
      const field = opts.length
        ? `<span class="gap__slot${vals[0] ? ' is-filled' : ''}">${esc(vals[0] || '')}</span>`
        : `<input class="gap__input" data-gap-input="${k}" value="${esc(vals[k] || '')}" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="…" aria-label="${esc(T.gapKicker)} ${k + 1}" ${ok ? 'disabled' : ''}/>`;
      const body = parts.map((part, j) => `${esc(part)}${j < parts.length - 1 ? field : ''}`).join('');
      return `<div class="gap__row"><span class="gap__n" dir="ltr">${k + 1}</span><span class="gap__sent" dir="ltr">${body}</span>${sayBtn(String(s).replace('___', ' '))}</div>`;
    }).join('');
    const optHtml = opts.length ? `<div class="opts opts--inline">${opts.map((o) => `<button class="opt${vals[0] === o ? ' is-picked' : ''}" data-gap-pick="${esc(o)}" type="button" ${ok ? 'disabled' : ''}>${esc(o)}</button>`).join('')}</div>` : '';
    cardWrap(`<div class="stepcard stepcard--gap"><div class="kicker">${esc(T.gapKicker)}</div>
      ${st.title ? `<h3>${rich(st.title)}</h3>` : ''}${rows}${optHtml}
      ${ok ? `<div class="fb ok">${esc(T.gapOk)}</div>` : `<div class="say"><button class="btn btn--green" data-gap-check="1" type="button">${esc(T.check)}</button></div>`}
      ${L.tried[L.i] && !ok ? `<div class="fb bad">${esc(T.gapBad)}</div>` : ''}
      ${st.text ? `<div class="note-body note-body--soft">${blocksHtml(st.text)}</div>` : ''}
    </div>`);
  }

  function stageMatch(st) {
    const pairs = st.pairs || [];
    const ok = L.answered[L.i] === 'ok';
    const done = L.matched[L.i] || (L.matched[L.i] = []);
    const order = shuffle(pairs.map((_, k) => k), L.i + 7);
    const sel = L.matchSel[L.i] || null;
    const wrong = L.matchWrong[L.i];
    const cls = (side, k) => `match__item${done.indexOf(k) >= 0 ? ' is-done' : ''}${sel && sel.side === side && sel.k === k ? ' is-sel' : ''}${wrong === k ? ' is-wrong' : ''}`;
    const left = pairs.map((pr, k) => `<button class="${cls('l', k)}" data-match="l:${k}" type="button" ${done.indexOf(k) >= 0 ? 'disabled' : ''}><span dir="ltr">${esc(pr[0])}</span></button>`).join('');
    const right = order.map((k) => `<button class="${cls('r', k)}" data-match="r:${k}" type="button" ${done.indexOf(k) >= 0 ? 'disabled' : ''}><span dir="auto">${esc(pairs[k][1])}</span></button>`).join('');
    cardWrap(`<div class="stepcard stepcard--match"><div class="kicker">${esc(T.matchKicker)} · <span dir="ltr">${done.length} / ${pairs.length}</span></div>
      ${st.title ? `<h3>${rich(st.title)}</h3>` : ''}
      <div class="match"><div class="match__col">${left}</div><div class="match__mid" aria-hidden="true">${ic('arrow-left', 13, 'i-dir')}</div><div class="match__col">${right}</div></div>
      ${ok ? `<div class="fb ok">${esc(T.matchOk)}</div>` : ''}
      ${st.text ? `<div class="note-body note-body--soft">${blocksHtml(st.text)}</div>` : ''}
    </div>`);
  }

  function stageTable(st) {
    const head = st.head || [];
    const rows = st.rows || [];
    const body = rows.map((r) => `<tr>${r.map((c, j) => `<td${j === 0 ? ' class="cell-key"' : ''} dir="auto">${rich(c)}</td>`).join('')}<td class="cell-say">${sayBtn(rowSayText(r, D.speech))}</td></tr>`).join('');
    cardWrap(`<div class="stepcard stepcard--table"><div class="kicker">${esc(T.tableKicker)}</div>
      ${st.title ? `<h3>${rich(st.title)}</h3>` : ''}
      <div class="datatable-wrap"><table class="datatable datatable--stage"><thead><tr>${head.map((h) => `<th>${rich(h)}</th>`).join('')}<th class="cell-say"></th></tr></thead><tbody>${body}</tbody></table></div>
      ${st.text ? `<div class="note-body">${blocksHtml(st.text)}</div>` : ''}
    </div>`);
  }

  function stageTimeline(st) {
    const items = st.items || [];
    const cur = Math.max(0, Math.min(sub(), items.length) - 1);
    const dots = items.map((it, k) => `<li class="tl-item${k === cur ? ' is-cur' : k < cur ? ' is-past' : ''}"><span class="tl-dot">${k + 1}</span><span class="tl-label">${esc(it[0])}</span></li>`).join('');
    const note = items[cur] ? items[cur][1] : '';
    cardWrap(`<div class="stepcard stepcard--timeline"><div class="kicker">${esc(T.timelineKicker)} · <span dir="ltr">${cur + 1} / ${items.length}</span></div>
      ${st.title ? `<h3>${rich(st.title)}</h3>` : ''}
      <div class="tl"><span class="tl-line"><span class="tl-progress" style="width:${items.length > 1 ? (cur / (items.length - 1)) * 100 : 0}%"></span></span><ol class="tl-items">${dots}</ol></div>
      ${note ? `<div class="tl-note" dir="auto">${rich(note)}</div>` : ''}
    </div>`);
  }

  function stageSummary() {
    const phrases = D.steps.filter((s) => s.type === 'phrase');
    const pct = exercises ? Math.round((L.score / exercises) * 100) : 100;
    const ex = exDoneCount();
    const complete = exercisesDone();
    const review = phrases.length ? `<div class="review">${phrases.map((p) => `<div><span>${esc(p.a)}</span><b dir="auto">${esc(p.t)}</b></div>`).join('')}</div>` : '';
    const skipNote = exercises && !complete
      ? `<div class="summary-note"><b>${esc(T.skippedTitle)}</b><span>${esc(String(T.skippedNote).replace('{done}', ex).replace('{total}', exercises))}</span></div>`
      : '';
    const backToEx = exercises && !complete
      ? `<button class="btn btn--wide" type="button" data-goto-ex>${esc(T.skippedBack)}</button>`
      : '';
    cardWrap(`<div class="stepcard summary-card${complete ? '' : ' is-skip'}"><div class="trophy" aria-hidden="true"><svg width="54" height="54" viewBox="0 0 54 54" fill="none"><circle cx="27" cy="27" r="22" fill="var(--green-tile)" stroke="var(--ink)" stroke-width="2"/><path d="m18 27.5 6.5 6.5L37 21" stroke="var(--ink)" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg></div>
      <h3>${esc(complete ? T.summaryTitle : T.skippedTitle)}</h3>
      ${exercises ? `<div class="score-row"><div class="score-pill">${esc(T.firstTry)}<b dir="ltr">${L.score} / ${exercises}</b></div><div class="score-pill">${esc(T.score)}<b dir="ltr">${pct}%</b></div></div>` : ''}
      ${skipNote}
      ${review}<div class="summary-actions">${backToEx}${D.next ? `<a class="btn btn--green btn--wide" href="${esc(D.next.url)}">${esc(T.nextLesson)}${esc(D.next.title)}</a>` : ''}<a class="btn btn--wide" href="${esc(D.courseUrl)}">${esc(T.backToCourse)}</a></div></div>`);
  }

  /* ---------- لوحة الشرح ---------- */
  function guideModel(st) {
    let title = st.title || '', paras = [], callout = st.callout || null, changes = st.changes || null;
    const split = (t) => String(t || '').split(/\n+/).map((x) => x.trim()).filter(Boolean);
    const gd = T.guideDefaults;
    if (st.type === 'note') { title = st.title || gd.note; paras = split(st.text); }
    else if (st.type === 'phrase') { title = gd.phrase; paras = split(st.a); if (st.note && !callout) callout = { kind: 'tip', text: st.note }; }
    else if (st.type === 'dialog') { title = gd.dialog; const cur = (st.lines || [])[sub() - 1]; if (cur) paras = [cur[1], cur[2] || ''].filter(Boolean); }
    else if (st.type === 'diagram') {
      title = st.title || gd.diagram;
      const f = (st.frames || [])[sub() - 1] || {};
      paras = split(f.text);
      if (!changes && L.scene) {
        const inf = L.scene.info(), nm = (i) => (st.nodes || [])[i];
        const ch = [];
        (inf.added || []).forEach((i) => ch.push(['+', nm(i)]));
        (inf.moved || []).forEach((m) => ch.push(['~', `${nm(m[0])} → ${nm(m[1])}`]));
        if (ch.length) changes = ch;
      }
    } else if (st.type === 'code') { title = st.title || gd.code; paras = split(st.text); }
    else if (st.type === 'quiz') {
      title = st.q || gd.quiz;
      if (L.answered[L.i] === 'ok') { paras = split(st.why || gd.quizOk); if (!callout) callout = { kind: 'tip', text: gd.quizTip }; }
      else paras = [gd.quizPrompt];
    } else if (st.type === 'build') {
      title = st.prompt || gd.build;
      paras = [L.answered[L.i] === 'ok' ? gd.buildDone + st.answer : gd.buildPrompt];
    } else if (st.type === 'flashcards') {
      title = st.title || gd.flashcards;
      const cards = st.cards || [];
      const c = cards[Math.max(0, Math.min(sub(), cards.length) - 1)] || [];
      paras = c.length ? [c[1], c[2] || ''].filter(Boolean) : [gd.flashcardsPrompt];
    } else if (st.type === 'gap') {
      title = st.title || gd.gap;
      paras = L.answered[L.i] === 'ok' ? [gd.gapDone] : [gd.gapPrompt].concat(split(st.text));
    } else if (st.type === 'match') {
      title = st.title || gd.match;
      paras = L.answered[L.i] === 'ok' ? [gd.matchDone] : [gd.matchPrompt].concat(split(st.text));
    } else if (st.type === 'table') {
      title = st.title || gd.table;
      paras = split(st.text);
    } else if (st.type === 'timeline') {
      title = st.title || gd.timeline;
      const items = st.items || [];
      const cur = items[Math.max(0, Math.min(sub(), items.length) - 1)] || [];
      paras = [cur[0] || '', cur[1] || ''].filter(Boolean);
    } else if (st.type === 'summary') {
      const allEx = exercisesDone();
      title = allEx ? T.summaryTitle : T.skippedTitle;
      paras = allEx
        ? [gd.summarySub.replace('{title}', D.title).replace('{n}', N - 1)]
        : [String(T.skippedNote).replace('{done}', exDoneCount()).replace('{total}', exercises)];
      callout = { kind: 'next', text: D.next ? gd.summaryNext.replace('{next}', D.next.title) : gd.summaryBack };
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
    if (multi && !atEnd) nextLabel = T.next;
    else if (!nextStep) nextLabel = T.done;
    else {
      // اسم الخطوة الجاية؛ لو مفيش اسم الزرار يقول "التالي" وبس (مش null)
      const stepName = RULE.stepLabel(nextStep, false, SHORT[nextStep.type] || '');
      nextLabel = stepName ? T.nextPrefix + stepName : T.next;
    }
    const icons = { warn: 'warn', tip: 'bulb', insight: 'sparkle', next: 'arrow-right' };
    const titles = T.calloutTitles;
    const co = m.callout ? `<div class="callout callout--${m.callout.kind || 'insight'}" data-read><span class="callout__icon">${ic(icons[m.callout.kind] || 'sparkle', 15)}</span><div><div class="callout__title">${titles[m.callout.kind] || titles.insight}</div><p>${rich(m.callout.text)}</p></div></div>` : '';
    const ch = m.changes && m.changes.length ? `<div class="changes"><div class="eyebrow">${esc(T.whatChanged)}</div><ul>${m.changes.map((c) => `<li class="chg chg--${c[0] === '+' ? 'add' : c[0] === '-' ? 'del' : 'mod'}"><b>${c[0] === '+' ? '+' : c[0] === '-' ? '−' : '~'}</b><span>${rich(c[1])}</span></li>`).join('')}</ul></div>` : '';
    const long = nextLabel.length > 22;
    const wasContent = guide.querySelector('.guide__content');
    guide.innerHTML = `
      <div class="guide__meta">
        <span class="eyebrow">${esc(T.stepPrefix)} <span dir="ltr">${L.i + 1} / ${N}</span></span>
        <span class="guide__meta-end">
          ${canTTS ? `<span class="speak${speakOn ? ' is-on' : ''}"><button class="speak__btn${speakOn ? ' is-on' : ''}" type="button" data-speak aria-pressed="${speakOn}" aria-label="${esc(T.readAloud)}">${ic('speak', 14)}</button><button class="speak__voice" type="button" data-voice aria-expanded="false" aria-label="${esc(T.chooseVoice)}">${ic('chev-down', 10, 'speak__chev')}</button><div class="voice-menu" id="voice-menu"></div></span>` : ''}
          <span class="chapter chapter--${chapCol} is-in" style="--slide:${slide}px">${esc(chapName)}</span>
        </span>
      </div>
      <div class="guide__content is-in" id="guide-content" style="--slide:${slide}px">
        <h2 class="guide__title" data-read>${rich(m.title)}</h2>
        <div class="guide__body">${m.paras.length ? blocksHtml(m.paras.join('\n')).replace(/<p>/g, '<p data-read>').replace(/<li>/g, '<li data-read>').replace(/<td>/g, '<td data-read>') : ''}</div>
        ${co}${ch}
      </div>
      <div class="guide__nav">
        <button class="btn-ghost" id="back" data-prev type="button" ${L.i === 0 && sub() === 1 ? 'disabled' : ''}>${ic('arrow-left', 15, 'i-dir')} ${esc(T.prev)}</button>
        <button class="btn-pop btn-next" id="next" data-next type="button" ${L.i === N - 1 ? 'disabled' : ''}><span class="btn-next__label${long ? ' is-long' : ''}">${esc(nextLabel)}</span>${ic('arrow-right', 15, 'i-dir')}</button>
      </div>
      <div class="guide__hint">${T.hint}</div>`;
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
  const voiceRe = T.lang === 'en' ? /^en/i : /^ar/i;
  function voices() { try { return speechSynthesis.getVoices() || []; } catch (e) { return []; } }
  function pickVoice() {
    const vs = voices();
    return vs.find((v) => v.name === voiceName) || vs.find((v) => voiceRe.test(v.lang)) || null;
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
      const spoken = cleanSay(b.textContent);
      if (!spoken) { next(); return; }
      const u = new SpeechSynthesisUtterance(spoken);
      const v = pickVoice(); u.lang = v ? v.lang : T.voiceFallbackLang; if (v) u.voice = v; u.rate = 0.95 * sayRate() / RATES.normal;
      u.onend = next; u.onerror = () => { if (my === speakQ) next(); };
      speechSynthesis.speak(u);
    }
    if (sp) sp.classList.add('is-speaking');
    try { next(); } catch (e) {}
  }
  function paintVoiceMenu() {
    const m = $('voice-menu'); if (!m) return;
    const vs = voices();
    const matched = vs.filter((v) => voiceRe.test(v.lang));
    const list = matched.length ? matched : vs.slice(0, 12);
    const cur = pickVoice();
    m.innerHTML = `<div class="voice-menu__head">${esc(T.voiceHead)}</div>` + (list.length ? list.map((v) => `<button class="voice-menu__item${cur && cur.name === v.name ? ' is-on' : ''}" type="button" data-voice-name="${esc(v.name)}"><span class="voice-menu__tick">${cur && cur.name === v.name ? ic('check', 11) : ''}</span><span class="voice-menu__names"><b>${esc(v.name)}</b><span>${esc(v.lang)}</span></span></button>`).join('') : `<div class="voice-menu__empty">${esc(T.voiceEmpty)}</div>`)
      + (matched.length ? '' : `<div class="voice-menu__note">${esc(T.voiceNote)}</div>`);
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
      if (MODE === 'interactive') stageNote(st);
      else { ensureScene('backdrop'); L.scene.setFrame(0, false); }
    } else if (st.type === 'phrase') stagePhrase(st);
    else if (st.type === 'dialog') stageDialog(st);
    else if (st.type === 'code') stageCode(st);
    else if (st.type === 'quiz') stageQuiz(st);
    else if (st.type === 'build') stageBuild(st);
    else if (st.type === 'flashcards') stageFlashcards(st);
    else if (st.type === 'gap') stageGap(st);
    else if (st.type === 'match') stageMatch(st);
    else if (st.type === 'table') stageTable(st);
    else if (st.type === 'timeline') stageTimeline(st);
    else stageSummary();
    legend.style.display = (st.type === 'diagram' || (st.type === 'note' && MODE !== 'interactive')) ? '' : 'none';
    if (L.scene && L.paused) L.scene.pause();
    paintGuide(st);
    paintRail();
    paintHud();
    try { history.replaceState(null, '', location.pathname + location.search + (L.i ? '#/' + (L.i + 1) : '')); } catch (e) {}
    if (L.i >= N - 2) markDone();
    rememberLast();
  }

  function markDone() {
    const cur = store[D.key] || {};
    if (cur.done) { // الدرس متسجّل مكتمل قبل كده (أو جاي مكتمل من السيرفر)
      if (window.LS && window.LS.syncProgress) window.LS.syncProgress(D.key);
      return;
    }
    const ex = exDoneCount();
    if (exercisesDone()) {
      store[D.key] = { done: 1, at: cur.at || Date.now(), ex: ex };
      persist();
      window.dispatchEvent(new CustomEvent('ls:progress'));
      if (window.LS && window.LS.syncProgress) window.LS.syncProgress(D.key, missedIndexes());
      return;
    }
    // وصل لآخر الدرس من غير ما يخلص التمارين: حالة منفصلة، مش مكتمل
    if (cur.ex !== ex) {
      store[D.key] = { skip: 1, ex: ex, at: cur.at || Date.now() };
      persist();
      window.dispatchEvent(new CustomEvent('ls:progress'));
      if (window.LS && window.LS.syncMisses) window.LS.syncMisses(D.key, missedIndexes());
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
    if (b) b.innerHTML = `${ic(L.paused ? 'play' : 'pause', 14)}<span>${esc(L.paused ? T.play : T.pause)}</span>`;
    paintHud();
  }

  /* ---------- منطق الفراغ والتوصيل ---------- */
  function norm(s) { return String(s == null ? '' : s).toLowerCase().replace(/[.,!?;:«»"'’…]/g, '').replace(/\s+/g, ' ').trim(); }
  function checkGap() {
    const st = steps[L.i];
    const vals = L.gapVals[L.i] || {};
    const answers = st.answers || [];
    if (!answers.length) return;
    const ok = answers.every((acc, k) => {
      const got = norm(vals[k]);
      return got && acc.map(norm).indexOf(got) >= 0;
    });
    if (ok) { if (!L.tried[L.i]) L.score += 1; L.answered[L.i] = 'ok'; }
    else L.tried[L.i] = 1;
    render(false);
  }
  function onMatch(spec) {
    const st = steps[L.i];
    const pairs = st.pairs || [];
    const [side, ks] = String(spec).split(':');
    const k = +ks;
    const done = L.matched[L.i] || (L.matched[L.i] = []);
    if (done.indexOf(k) >= 0) return;
    const sel = L.matchSel[L.i];
    if (!sel) { L.matchSel[L.i] = { side, k }; L.matchWrong[L.i] = undefined; render(false); return; }
    if (sel.side === side) { L.matchSel[L.i] = { side, k }; render(false); return; }
    if (sel.k === k) {
      done.push(k);
      L.matchSel[L.i] = null;
      L.matchWrong[L.i] = undefined;
      if (done.length === pairs.length) {
        if (!Object.keys(L.matchWrong).length || !L.matchWrong[L.i]) L.score += 1;
        L.answered[L.i] = 'ok';
      }
    } else {
      L.matchWrong[L.i] = k;
      L.matchSel[L.i] = null;
    }
    render(false);
  }

  /* ---------- الأحداث ---------- */
  document.addEventListener('click', (e) => {
    const vm = e.target.closest('[data-voice-name]');
    if (vm) { voiceName = vm.getAttribute('data-voice-name'); pref('ls-voice', voiceName); paintVoiceMenu(); if (speakOn) startSpeak(); return; }
    const rb = e.target.closest('[data-rate]');
    if (rb) {
      rateKey = RATES[rb.getAttribute('data-rate')] ? rb.getAttribute('data-rate') : 'normal'; pref('ls-rate', rateKey);
      document.querySelectorAll('[data-rate]').forEach((b) => { const on = b.getAttribute('data-rate') === rateKey; b.classList.toggle('is-on', on); b.setAttribute('aria-pressed', String(on)); });
      if (speakOn) startSpeak();
      return;
    }
    const t = e.target.closest('[data-next],[data-prev],[data-step],[data-goto-ex],[data-opt],[data-build],[data-unbuild],[data-check],[data-say],[data-replay],[data-pause],[data-fit],[data-expand],[data-speak],[data-voice],[data-flip],[data-gap-check],[data-gap-pick],[data-match]');
    const menu = $('voice-menu');
    if (menu && menu.classList.contains('is-open') && !e.target.closest('.speak')) { menu.classList.remove('is-open'); const vb = guide.querySelector('[data-voice]'); if (vb) vb.setAttribute('aria-expanded', 'false'); }
    if (!t) return;
    if (t.hasAttribute('data-next')) return next();
    if (t.hasAttribute('data-prev')) return prev();
    if (t.hasAttribute('data-step')) return go(+t.getAttribute('data-step'));
    if (t.hasAttribute('data-goto-ex')) {
      const k = steps.findIndex((s, j) => isExercise(s) && L.answered[j] !== 'ok');
      if (k >= 0) go(k);
      return;
    }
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
    if (t.hasAttribute('data-flip')) {
      const st = steps[L.i];
      const k = Math.max(0, Math.min(sub(), (st.cards || []).length) - 1);
      const key = L.i + ':' + k;
      L.flip[key] = !L.flip[key];
      render(false);
      return;
    }
    if (t.hasAttribute('data-gap-pick')) {
      const m = L.gapVals[L.i] || (L.gapVals[L.i] = {});
      m[0] = t.getAttribute('data-gap-pick');
      render(false);
      return;
    }
    if (t.hasAttribute('data-gap-check')) return checkGap();
    if (t.hasAttribute('data-match')) return onMatch(t.getAttribute('data-match'));
    if (t.hasAttribute('data-fit')) { if (L.scene) L.scene.fit(); return; }
    if (t.hasAttribute('data-expand')) { const on = stage.classList.toggle('is-full'); root.classList.toggle('has-full', on); return; }
    if (t.hasAttribute('data-replay')) { L.paused = false; const b = $('pause-btn'); if (b) b.innerHTML = `${ic('pause', 14)}<span>${esc(T.pause)}</span>`; if (L.scene) L.scene.replay(); else render(true); paintHud(); return; }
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

  /* رموز مش بتتقرا: جمع ومساواة وحسابات وأسهم وشرطات مائلة وعلامات تنسيق. الفاصلة والنقطة وعلامة الاستفهام والتعجب بتفضل عشان الصوت يوقف عندها. */
  const SAY_STRIP = /[+\uFF0B\uFE62\u207A\u2795\u271A=\u2260\u2248\u2261\uFF1D\u00D7\u00F7\u2716<>\u2264\u2265\uFF1C\uFF1E%\u066A\u2030\u00B1\u00B0\u00A7\u2022\u00B7\u2219\u25CF\u2013\u2014\u2015\u2026\/\\\uFF0F\uFF3C|\uFF5C\u2192\u2190\u2194\u21D2\u21D4\u279C\u00AB\u00BB`~^*#{}\[\]_]/g;
  function cleanSay(text) {
    return String(text || '')
      .replace(SAY_STRIP, ' ')
      .replace(/\s+([,.;:!?\u060C\u061B\u061F])/g, '$1')
      .replace(/^[\s\-,\u060C]+/, '')
      .replace(/\s+/g, ' ')
      .trim();
  }
  function langVoice(lang) {
    try {
      const vs = speechSynthesis.getVoices() || [];
      if (!lang || !vs.length) return null;
      const norm = (s) => String(s || '').toLowerCase().replace('_', '-');
      const want = norm(lang), base = want.split('-')[0];
      return vs.find((v) => norm(v.lang) === want) || vs.find((v) => norm(v.lang).split('-')[0] === base) || null;
    } catch (e) { return null; }
  }
  function rowSayText(row, lang) {
    /* كل خلية تخص لغة الكورس (حرف، اسمه، كلمة) بالترتيب، من غير الخلايا العربية */
    const wantAr = !!(lang && /^ar/i.test(lang));
    const ar = /[\u0600-\u06FF]/, lat = /[A-Za-z\u00C0-\u024F]/;
    const parts = [];
    (row || []).forEach((c) => {
      let t = cleanSay(c);
      if (!t) return;
      if (wantAr) { if (ar.test(t)) parts.push(t); return; }
      if (!lat.test(t)) return;
      t = t.replace(/[\u0600-\u06FF]+/g, ' ').replace(/[()\[\]]/g, ' ').replace(/\s+/g, ' ').trim();
      if (t) parts.push(t);
    });
    return parts.join(', ');
  }
  function say(text, lang) {
    try {
      const clean = cleanSay(text);
      if (!clean) return;
      const u = new SpeechSynthesisUtterance(clean);
      const v = langVoice(lang);
      if (v) { u.voice = v; u.lang = v.lang; } else { u.lang = lang || 'en-US'; }
      u.rate = sayRate();
      speechSynthesis.cancel(); speechSynthesis.speak(u);
    } catch (e) {}
  }

  document.addEventListener('input', (e) => {
    const g = e.target.closest('[data-gap-input]');
    if (!g) return;
    const m = L.gapVals[L.i] || (L.gapVals[L.i] = {});
    m[+g.getAttribute('data-gap-input')] = g.value;
  });

  /* ---------- ترتيب الجملة بالسحب (وبالضغط زي الأول) ---------- */
  document.addEventListener('dragstart', (e) => {
    const c = e.target.closest('[data-build],[data-unbuild]');
    if (!c || !e.dataTransfer) return;
    const val = c.hasAttribute('data-build') ? 'b:' + c.getAttribute('data-build') : 'u:' + c.getAttribute('data-unbuild');
    e.dataTransfer.setData('text/plain', val);
    e.dataTransfer.effectAllowed = 'move';
    c.classList.add('is-drag');
  });
  document.addEventListener('dragend', (e) => {
    const c = e.target.closest('.chip');
    if (c) c.classList.remove('is-drag');
    document.querySelectorAll('.build-ans.is-over,.bank.is-over').forEach((z) => z.classList.remove('is-over'));
  });
  document.addEventListener('dragover', (e) => {
    const zone = e.target.closest('.build-ans,.bank');
    if (!zone || L.answered[L.i] === 'ok') return;
    e.preventDefault();
    zone.classList.add('is-over');
    if (e.dataTransfer) e.dataTransfer.dropEffect = 'move';
  });
  document.addEventListener('dragleave', (e) => {
    const zone = e.target.closest('.build-ans,.bank');
    if (zone) zone.classList.remove('is-over');
  });
  document.addEventListener('drop', (e) => {
    const zone = e.target.closest('.build-ans,.bank');
    if (!zone || L.answered[L.i] === 'ok') return;
    e.preventDefault();
    zone.classList.remove('is-over');
    const val = e.dataTransfer ? e.dataTransfer.getData('text/plain') : '';
    const m = /^([bu]):(\d+)$/.exec(val || '');
    if (!m) return;
    const cur = L.built[L.i] || (L.built[L.i] = []);
    if (m[1] === 'b' && zone.classList.contains('build-ans')) {
      const k = +m[2];
      if (cur.indexOf(k) < 0) { cur.push(k); L.tried[L.i] = 0; render(false); }
    } else if (m[1] === 'u' && zone.classList.contains('bank')) {
      cur.splice(+m[2], 1);
      render(false);
    }
  });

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
  if (MODE === 'interactive') stage.classList.add('stage--interactive');
  buildRail();
  const qs = new URLSearchParams(location.search);
  const startAt = parseHash() !== null ? parseHash() + 1 : parseInt(qs.get('step') || '1', 10);
  if (startAt > 1) { L.i = Math.max(0, Math.min(N - 1, startAt - 1)); L.sub = 1; L.maxI = L.i; }
  render(false);
  window.LessonPlayer = { go, next, prev, state: L };
})();
