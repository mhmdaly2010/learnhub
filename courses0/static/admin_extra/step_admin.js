/* يخفي الحقول اللي مالهاش علاقة بنوع الخطوة المختار، عشان الفورم يبقى بسيط. */
(function () {
  function apply() {
    var sel = document.getElementById('id_type');
    if (!sel) return;
    var t = sel.value;
    document.querySelectorAll('fieldset[class*="g-"]').forEach(function (fs) {
      fs.style.display = fs.classList.contains('g-' + t) ? '' : 'none';
    });
    var d = document.getElementById('dialog_lines-group');
    var f = document.getElementById('frames-group');
    if (d) d.style.display = t === 'dialog' ? '' : 'none';
    if (f) f.style.display = t === 'diagram' ? '' : 'none';
  }
  document.addEventListener('DOMContentLoaded', function () {
    var sel = document.getElementById('id_type');
    if (sel) { sel.addEventListener('change', apply); apply(); }
  });
})();
