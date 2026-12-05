"""
هيكل المحتوى: قسم (Section) > كورس (Course) > وحدة (Unit) > درس (Lesson) > خطوة (Step)

كل أنواع الخطوات اللي كانت في النسخة الأولى مدعومة:
note (شرح) / phrase (بطاقة عبارة بنطق) / dialog (حوار) / diagram (رسم متحرك)
/ code (كود) / quiz (سؤال اختيار) / build (ترتيب جملة)
"""
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse


class Section(models.Model):
    slug = models.SlugField("المعرّف (في الرابط)", unique=True, allow_unicode=False, help_text="حروف إنجليزية صغيرة وشرطات، مثال: system-design")
    name = models.CharField("اسم القسم", max_length=120)
    icon = models.CharField("أيقونة (إيموجي)", max_length=8, default="📘")
    description = models.TextField("وصف مختصر", blank=True)
    order = models.PositiveIntegerField("الترتيب", default=0)
    is_published = models.BooleanField("منشور", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "قسم"
        verbose_name_plural = "الأقسام"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("section", args=[self.slug])

    @property
    def color(self):
        c = self.courses.filter(is_published=True).first()
        return c.color if c else "#0f766e"


class Course(models.Model):
    section = models.ForeignKey(Section, verbose_name="القسم", on_delete=models.CASCADE, related_name="courses")
    slug = models.SlugField("المعرّف (في الرابط)", help_text="مثال: english. لازم يكون فريد جوه القسم.")
    name = models.CharField("اسم الكورس", max_length=120)
    native_name = models.CharField("الاسم بلغته الأصلية (اختياري)", max_length=120, blank=True, help_text="مثال: English أو Deutsch")
    badge = models.CharField("شارة قصيرة", max_length=8, blank=True, help_text="مثال: EN")
    color = models.CharField("اللون", max_length=9, default="#0f766e", help_text="كود لون مثل #2563eb")
    speech_lang = models.CharField("لغة النطق الصوتي", max_length=10, blank=True, default="en-US",
                                   help_text="لبطاقات العبارات بالنطق: en-US أو de-DE أو fr-FR. اتركه فاضي لو مش كورس لغة.")
    description = models.TextField("وصف الكورس", blank=True)
    coming_soon = models.BooleanField("قريباً (غير متاح بعد)", default=False)
    order = models.PositiveIntegerField("الترتيب", default=0)
    is_published = models.BooleanField("منشور", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "كورس"
        verbose_name_plural = "الكورسات"
        constraints = [models.UniqueConstraint(fields=["section", "slug"], name="uniq_course_slug_per_section")]

    def __str__(self):
        return f"{self.section.name} / {self.name}"

    def get_absolute_url(self):
        return reverse("course", args=[self.section.slug, self.slug])

    def published_lessons(self):
        return Lesson.objects.filter(unit__course=self, is_published=True).order_by("unit__order", "unit__id", "order", "id")


class Unit(models.Model):
    course = models.ForeignKey(Course, verbose_name="الكورس", on_delete=models.CASCADE, related_name="units")
    title = models.CharField("عنوان الوحدة", max_length=160)
    order = models.PositiveIntegerField("الترتيب", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "وحدة"
        verbose_name_plural = "الوحدات"

    def __str__(self):
        return f"{self.course.name} / {self.title}"


class Lesson(models.Model):
    unit = models.ForeignKey(Unit, verbose_name="الوحدة", on_delete=models.CASCADE, related_name="lessons")
    slug = models.SlugField("المعرّف (في الرابط)", help_text="مثال: greetings. لازم يكون فريد جوه الكورس.")
    title = models.CharField("عنوان الدرس", max_length=160)
    description = models.CharField("وصف قصير", max_length=255, blank=True)
    order = models.PositiveIntegerField("الترتيب", default=0)
    is_published = models.BooleanField("منشور", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "درس"
        verbose_name_plural = "الدروس"

    def __str__(self):
        return self.title

    def clean(self):
        if self.unit_id and self.slug:
            dup = Lesson.objects.filter(unit__course_id=self.unit.course_id, slug=self.slug).exclude(pk=self.pk)
            if dup.exists():
                raise ValidationError({"slug": "المعرّف ده مستخدم في درس تاني جوه نفس الكورس."})

    @property
    def course(self):
        return self.unit.course

    def get_absolute_url(self):
        c = self.unit.course
        return reverse("lesson", args=[c.section.slug, c.slug, self.slug])

    def steps_payload(self):
        return [s.to_player() for s in self.steps.all()]


class Step(models.Model):
    NOTE, PHRASE, DIALOG, DIAGRAM, CODE, QUIZ, BUILD = "note", "phrase", "dialog", "diagram", "code", "quiz", "build"
    TYPES = [
        (NOTE, "شرح (بطاقة نص)"),
        (PHRASE, "بطاقة عبارة (مع نطق ومعنى)"),
        (DIALOG, "حوار (يظهر سطر بسطر)"),
        (DIAGRAM, "رسم متحرك خطوة بخطوة"),
        (CODE, "كود مع الناتج"),
        (QUIZ, "سؤال اختيار من متعدد"),
        (BUILD, "ترتيب جملة"),
    ]
    lesson = models.ForeignKey(Lesson, verbose_name="الدرس", on_delete=models.CASCADE, related_name="steps")
    order = models.PositiveIntegerField("الترتيب", default=0)
    type = models.CharField("نوع الخطوة", max_length=10, choices=TYPES, default=NOTE)

    # شرح / رسم / كود: العنوان.  شرح: النص.  عبارة: ملاحظة.  كود: الشرح.
    title = models.CharField("العنوان", max_length=200, blank=True)
    text = models.TextField("النص / الملاحظة / الشرح", blank=True)

    # بطاقة عبارة
    target = models.CharField("العبارة (باللغة المتعلَّمة)", max_length=255, blank=True)
    pronunciation = models.CharField("النطق بحروف عربية", max_length=255, blank=True)
    meaning = models.CharField("المعنى بالعربي", max_length=255, blank=True)
    dots = models.PositiveSmallIntegerField("عدد النقاط (للأرقام، اختياري)", null=True, blank=True)

    # رسم متحرك
    diagram_nodes = models.TextField("عناصر الرسم", blank=True, help_text="عنصر في كل سطر، بالترتيب. مثال: المستخدم / Load Balancer / سيرفر ١")

    # شرح الخطوة في اللوحة الجانبية (كله اختياري)
    chapter = models.CharField("نوع الفصل (شارة الخطوة)", max_length=10, blank=True,
                               choices=[("problem", "المشكلة"), ("idea", "الفكرة"), ("technique", "التقنية"), ("solution", "الحل"), ("review", "مراجعة"), ("warn", "تحذير")],
                               help_text="اتركه فاضي ويتحدد تلقائي من نوع الخطوة وترتيبها.")
    callout = models.TextField("الفكرة الأساسية (بطاقة ملوّنة تحت الشرح)", blank=True)
    callout_kind = models.CharField("نوع البطاقة", max_length=8, blank=True, default="insight",
                                    choices=[("insight", "فكرة أساسية"), ("tip", "معلومة مفيدة"), ("warn", "تحذير"), ("next", "الجاي")])
    changes = models.TextField("إيه اللي اتغيّر (سطر لكل تغيير، يبدأ بـ + أو ~ أو -)", blank=True)
    metrics = models.TextField("عدّادات المسرح (سطر لكل عدّاد: الاسم = القيمة)", blank=True,
                               help_text="مثال: زمن الاستجابة = 120 ms. لو فاضي بيظهر عدّادات الخطوة والتقدّم.")
    # كود
    code = models.TextField("الكود", blank=True)
    output = models.TextField("الناتج (اختياري)", blank=True)

    # سؤال
    question = models.CharField("السؤال", max_length=300, blank=True)
    options = models.TextField("الخيارات", blank=True, help_text="خيار في كل سطر")
    correct_option = models.PositiveSmallIntegerField("رقم الإجابة الصحيحة", null=True, blank=True, help_text="١ للخيار الأول، ٢ للتاني... (اكتبه بالأرقام الإنجليزية)")
    explanation = models.CharField("تعليق بعد الإجابة الصحيحة", max_length=400, blank=True)

    # ترتيب جملة
    build_prompt = models.CharField("المطلوب بالعربي", max_length=300, blank=True)
    build_answer = models.CharField("الجملة الصحيحة", max_length=300, blank=True)
    build_extra = models.CharField("كلمات زيادة مشتتة (مفصولة بمسافة)", max_length=300, blank=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "خطوة"
        verbose_name_plural = "الخطوات"

    def __str__(self):
        label = self.title or self.target or self.question or self.build_prompt or self.get_type_display()
        return f"{self.get_type_display()}: {label}"[:90]

    @staticmethod
    def _lines(value):
        return [ln.strip() for ln in (value or "").splitlines() if ln.strip()]

    def clean(self):
        t = self.type
        err = {}
        if t == self.NOTE and not (self.title or self.text):
            err["text"] = "اكتب عنوان أو نص للشرح."
        elif t == self.PHRASE:
            if not self.target:
                err["target"] = "العبارة مطلوبة."
            if not self.meaning:
                err["meaning"] = "المعنى مطلوب."
        elif t == self.QUIZ:
            opts = self._lines(self.options)
            if not self.question:
                err["question"] = "السؤال مطلوب."
            elif len(opts) < 2:
                err["options"] = "اكتب خيارين على الأقل (خيار في كل سطر)."
            elif not self.correct_option or not (1 <= self.correct_option <= len(opts)):
                err["correct_option"] = "رقم الإجابة الصحيحة لازم يكون بين 1 وعدد الخيارات."
        elif t == self.BUILD:
            if not self.build_prompt:
                err["build_prompt"] = "المطلوب بالعربي مطلوب."
            if not self.build_answer:
                err["build_answer"] = "الجملة الصحيحة مطلوبة."
        elif t == self.CODE and not self.code:
            err["code"] = "الكود مطلوب."
        elif t == self.DIAGRAM:
            if len(self._lines(self.diagram_nodes)) < 2:
                err["diagram_nodes"] = "اكتب عنصرين على الأقل (عنصر في كل سطر). بعد كده ضيف الخطوات المتحركة تحت."
        if err:
            raise ValidationError(err)

    def to_player(self):
        d = self._to_player()
        extra = {}
        if self.chapter:
            extra["chapter"] = self.chapter
        if self.callout:
            extra["callout"] = {"kind": self.callout_kind or "insight", "text": self.callout}
        ch = []
        for ln in self._lines(self.changes):
            k = ln[0] if ln[0] in "+~-" else "+"
            ch.append([k, ln.lstrip("+~- ").strip() if ln[0] in "+~-" else ln])
        if ch:
            extra["changes"] = ch
        ms = []
        for ln in self._lines(self.metrics):
            if "=" in ln:
                a, b = ln.split("=", 1)
                ms.append([a.strip(), b.strip()])
        if ms:
            extra["metrics"] = ms
        d.update(extra)
        return d

    def _to_player(self):
        """الشكل اللي مشغّل الدروس (player.js) بيفهمه."""
        t = self.type
        if t == self.NOTE:
            return {"type": "note", "title": self.title, "text": self.text}
        if t == self.PHRASE:
            return {"type": "phrase", "t": self.target, "p": self.pronunciation, "a": self.meaning, "note": self.text, "n": self.dots}
        if t == self.DIALOG:
            return {"type": "dialog", "lines": [[d.speaker, d.text, d.translation] for d in self.dialog_lines.all()]}
        if t == self.DIAGRAM:
            frames = []
            for f in self.frames.all():
                hl = [int(x) - 1 for x in f.highlight.replace("،", ",").replace(" ", ",").split(",") if x.strip().isdigit()]
                frames.append({"hl": hl, "text": f.text, "label": f.label})
            return {"type": "diagram", "title": self.title, "nodes": self._lines(self.diagram_nodes), "frames": frames}
        if t == self.CODE:
            return {"type": "code", "title": self.title, "code": self.code, "out": self.output, "text": self.text}
        if t == self.QUIZ:
            return {"type": "quiz", "q": self.question, "opts": self._lines(self.options), "ans": (self.correct_option or 1) - 1, "why": self.explanation}
        if t == self.BUILD:
            return {"type": "build", "prompt": self.build_prompt, "answer": self.build_answer, "extra": self.build_extra.split()}
        return {"type": "note", "title": self.title, "text": self.text}


class DialogLine(models.Model):
    step = models.ForeignKey(Step, verbose_name="الخطوة", on_delete=models.CASCADE, related_name="dialog_lines")
    order = models.PositiveIntegerField("الترتيب", default=0)
    speaker = models.CharField("المتحدث", max_length=1, choices=[("A", "A (يمين/أول شخص)"), ("B", "B (الشخص التاني)")], default="A")
    text = models.CharField("الجملة", max_length=300)
    translation = models.CharField("الترجمة بالعربي", max_length=300, blank=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "سطر حوار"
        verbose_name_plural = "سطور الحوار"

    def __str__(self):
        return self.text


class DiagramFrame(models.Model):
    step = models.ForeignKey(Step, verbose_name="الخطوة", on_delete=models.CASCADE, related_name="frames")
    order = models.PositiveIntegerField("الترتيب", default=0)
    highlight = models.CharField("العناصر المضاءة (أرقامها)", max_length=60, help_text="أرقام العناصر بالترتيب اللي كتبته (١ للأول). مثال: 1,2")
    text = models.TextField("الشرح اللي يظهر في الخطوة دي")
    label = models.CharField("تسمية على السهم (اختياري)", max_length=60, blank=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "خطوة رسم متحرك"
        verbose_name_plural = "خطوات الرسم المتحرك"

    def __str__(self):
        return self.text[:50]
