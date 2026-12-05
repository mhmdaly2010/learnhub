/* اختبارات قاعدة إكمال الدرس: node --test tests/js/ */
const test = require('node:test');
const assert = require('node:assert');
const rule = require('../../courses/static/courses/lesson-rule.js');

const steps = [
  { type: 'note' },
  { type: 'quiz' },
  { type: 'phrase' },
  { type: 'build' },
  { type: 'summary' },
];

test('بس التمارين بتتحسب في الإجمالي', () => {
  assert.equal(rule.exerciseTotal(steps), 2);
  assert.equal(rule.exerciseTotal([{ type: 'note' }, { type: 'summary' }]), 0);
  assert.equal(rule.exerciseTotal([]), 0);
});

test('بنعدّ التمارين اللي اتجاوبت صح بس', () => {
  assert.equal(rule.exerciseDone({ 1: 'ok', 3: 'ok' }, steps), 2);
  assert.equal(rule.exerciseDone({ 1: 'ok', 3: 'wrong' }, steps), 1);
  assert.equal(rule.exerciseDone({ 0: 'ok' }, steps), 0); // خطوة مش تمرين
  assert.equal(rule.exerciseDone({}, steps), 0);
  assert.equal(rule.exerciseDone(undefined, steps), 0);
});

test('الدرس مش مكتمل قبل ما التمارين تخلص', () => {
  const total = rule.exerciseTotal(steps);
  assert.equal(rule.isComplete(total, 0), false);
  assert.equal(rule.isComplete(total, 1), false);
  assert.equal(rule.isComplete(total, 2), true);
});

test('درس من غير تمارين يتحسب مكتمل', () => {
  assert.equal(rule.isComplete(0, 0), true);
});

test('اسم الخطوة الجاية: كلمة ألمانية زي null بتظهر مع معناها', () => {
  const phrase = { type: 'phrase', t: 'null', a: 'صفر', p: 'نُول' };
  assert.equal(rule.stepLabel(phrase, false, 'عبارة'), 'null (صفر)');
  assert.equal(rule.stepLabel(phrase, true, 'عبارة'), 'صفر');
});

test('اسم الخطوة الجاية: مفيش اسم بيرجع لنوع الخطوة، ومفيش null', () => {
  assert.equal(rule.stepLabel({ type: 'note' }, false, 'شرح'), 'شرح');
  assert.equal(rule.stepLabel({ type: 'note' }, false, ''), '');
  assert.equal(rule.stepLabel(null, false, 'شرح'), '');
  assert.equal(rule.stepLabel(undefined, false, 'شرح'), '');
});

test('اسم الخطوة الجاية: العنوان والملخص والسؤال', () => {
  assert.equal(rule.stepLabel({ type: 'note', title: 'المشكلة' }, false, 'شرح'), 'المشكلة');
  assert.equal(rule.stepLabel({ type: 'quiz', q: 'إيه الفرق؟' }, false, 'سؤال'), 'إيه الفرق؟');
  assert.equal(rule.stepLabel({ type: 'summary' }, false, 'ملخص'), 'ملخص');
});
