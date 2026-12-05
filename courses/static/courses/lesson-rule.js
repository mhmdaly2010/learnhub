/* ============================================================
   lesson-rule.js — قاعدة إكمال الدرس في مكان واحد.
   الدرس يتحسب مكتمل لما كل التمارين تتجاوب صح، أو لما الدرس
   أصلاً مفيش فيه تمارين. الملف مستقل عشان يتختبر لوحده
   (tests/js/lesson-rule.test.js).
   ============================================================ */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.LessonRule = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var EXERCISE_TYPES = ['quiz', 'build', 'gap', 'match'];

  var isExercise = function (st) { return !!st && EXERCISE_TYPES.indexOf(st.type) >= 0; };

  function exerciseTotal(steps) {
    return (steps || []).filter(isExercise).length;
  }

  function exerciseDone(answered, steps) {
    var a = answered || {};
    return Object.keys(a).filter(function (k) { return a[k] === 'ok' && isExercise((steps || [])[+k]); }).length;
  }

  function isComplete(total, done) {
    return !total || done >= total;
  }

  function text(v) {
    return v == null ? '' : String(v).trim();
  }

  /* اسم الخطوة اللي بيتعرض في زرار "التالي" وفي شريط الخطوات.
     short=true يرجّع نسخة قصيرة لشريط الخطوات.
     لو الخطوة ملها اسم، بيرجّع '' عشان اللي بينادي يقرر بديل (مثلاً "التالي" وبس). */
  function stepLabel(st, short, typeLabel) {
    if (!st) return '';
    var own = [st.title, st.q, st.prompt].map(text).filter(Boolean)[0];
    if (own) return own;
    var word = text(st.t);
    var mean = text(st.a);
    if (st.type === 'phrase') {
      if (short) return mean || text(typeLabel);
      if (word && mean) return word + ' (' + mean + ')';
      return mean || text(typeLabel);
    }
    return word || text(typeLabel);
  }

  return {
    EXERCISE_TYPES: EXERCISE_TYPES,
    isExercise: isExercise,
    exerciseTotal: exerciseTotal,
    exerciseDone: exerciseDone,
    isComplete: isComplete,
    stepLabel: stepLabel
  };
});
