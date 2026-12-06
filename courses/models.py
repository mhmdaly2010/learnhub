"""
هيكل المحتوى: قسم (Section) > كورس (Course) > وحدة (Unit) > درس (Lesson) > خطوة (Step)

كل أنواع الخطوات اللي كانت في النسخة الأولى مدعومة:
note (شرح) / phrase (بطاقة عبارة بنطق) / dialog (حوار) / diagram (رسم متحرك)
/ code (كود) / quiz (سؤال اختيار) / build (ترتيب جملة)
+ أنواع المسرح التفاعلي لكورسات اللغات (اختيارية، متاحة لكل الكورسات):
flashcards (بطاقات بتتقلب) / gap (إكمال فراغ) / match (توصيل) / table (جدول) / timeline (خط زمني)

كل كورس بيختار شكل المسرح: «رسم متحرك» للبرمجة والتقنية، أو «مسرح تفاعلي» للغات.
الملفات القديمة اللي مش محدّدة شكل المسرح بتفضل على الرسم المتحرك زي ما هي.
"""
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone


def pick_lang(obj, field, lang="ar"):
    if lang == "en":
        val = getattr(obj, f"{field}_en", "")
        if val:
            return val
    return getattr(obj, field, "")


class Section(models.Model):
    slug = models.SlugField("المعرّف (في الرابط)", unique=True, allow_unicode=False, help_text="حروف إنجليزية صغيرة وشرطات، مثال: system-design")
    name = models.CharField("اسم القسم", max_length=120)
    name_en = models.CharField("اسم القسم (إنجليزي)", max_length=120, blank=True, default="")
    icon = models.CharField("أيقونة (إيموجي)", max_length=8, default="📘")
    description = models.TextField("وصف مختصر", blank=True)
    description_en = models.TextField("وصف مختصر (إنجليزي)", blank=True, default="")
    order = models.PositiveIntegerField("الترتيب", default=0)
    is_published = models.BooleanField("منشور", default=True)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "قسم"
        verbose_name_plural = "الأقسام"

    def __str__(self):
        return self.name

    def loc(self, field, lang="ar"):
        return pick_lang(self, field, lang)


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
    name_en = models.CharField("اسم الكورس (إنجليزي)", max_length=120, blank=True, default="")
    native_name = models.CharField("الاسم بلغته الأصلية (اختياري)", max_length=120, blank=True, help_text="مثال: English أو Deutsch")
    badge = models.CharField("شارة قصيرة", max_length=8, blank=True, help_text="مثال: EN")
    color = models.CharField("اللون", max_length=9, default="#0f766e", help_text="كود لون مثل #2563eb")
    speech_lang = models.CharField("لغة النطق الصوتي", max_length=10, blank=True, default="en-US",
                                   help_text="لبطاقات العبارات بالنطق: en-US أو de-DE أو fr-FR. اتركه فاضي لو مش كورس لغة.")
    description = models.TextField("وصف الكورس", blank=True)
    description_en = models.TextField("وصف الكورس (إنجليزي)", blank=True, default="")
    stage_mode = models.CharField(
        "شكل المسرح", max_length=12, default="diagram",
        choices=[("diagram", "رسم متحرك (برمجة وتقنية)"), ("interactive", "مسرح تفاعلي (لغات)")],
        help_text="الرسم المتحرك هو الافتراضي لكورسات البرمجة. المسرح التفاعلي لكورسات اللغات: بطاقات بتتقلب، ترتيب جملة بالسحب، إكمال فراغ، توصيل، جداول، وخط زمني بيتحرك مع الخطوات.",
    )
    coming_soon = models.BooleanField("قريباً (غير متاح بعد)", default=False)
    order = models.PositiveIntegerField("الترتيب", default=0)
    is_published = models.BooleanField("منشور", default=True)
    students = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        verbose_name="الطلاب المسجلون",
        related_name="enrolled_courses",
        blank=True,
    )

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "كورس"
        verbose_name_plural = "الكورسات"
        constraints = [models.UniqueConstraint(fields=["section", "slug"], name="uniq_course_slug_per_section")]

    def __str__(self):
        return f"{self.section.name} / {self.name}"

    def loc(self, field, lang="ar"):
        return pick_lang(self, field, lang)


    def get_absolute_url(self):
        return reverse("course", args=[self.section.slug, self.slug])

    def published_lessons(self):
        return Lesson.objects.filter(unit__course=self, is_published=True).order_by("unit__order", "unit__id", "order", "id")


class Unit(models.Model):
    course = models.ForeignKey(Course, verbose_name="الكورس", on_delete=models.CASCADE, related_name="units")
    title = models.CharField("عنوان الوحدة", max_length=160)
    title_en = models.CharField("عنوان الوحدة (إنجليزي)", max_length=160, blank=True, default="")
    order = models.PositiveIntegerField("الترتيب", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "وحدة"
        verbose_name_plural = "الوحدات"

    def __str__(self):
        return f"{self.course.name} / {self.title}"

    def loc(self, field, lang="ar"):
        return pick_lang(self, field, lang)



class Lesson(models.Model):
    unit = models.ForeignKey(Unit, verbose_name="الوحدة", on_delete=models.CASCADE, related_name="lessons")
    slug = models.SlugField("المعرّف (في الرابط)", help_text="مثال: greetings. لازم يكون فريد جوه الكورس.")
    title = models.CharField("عنوان الدرس", max_length=160)
    title_en = models.CharField("عنوان الدرس (إنجليزي)", max_length=160, blank=True, default="")
    description = models.CharField("وصف قصير", max_length=255, blank=True)
    description_en = models.CharField("وصف قصير (إنجليزي)", max_length=255, blank=True, default="")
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

    def loc(self, field, lang="ar"):
        return pick_lang(self, field, lang)


    def steps_payload(self, lang="ar"):
        return [s.to_player(lang=lang) for s in self.steps.all()]


class Step(models.Model):
    NOTE, PHRASE, DIALOG, DIAGRAM, CODE, QUIZ, BUILD = "note", "phrase", "dialog", "diagram", "code", "quiz", "build"
    FLASHCARDS, GAP, MATCH, TABLE, TIMELINE = "flashcards", "gap", "match", "table", "timeline"
    TYPES = [
        (NOTE, "شرح (بطاقة نص)"),
        (PHRASE, "بطاقة عبارة (مع نطق ومعنى)"),
        (DIALOG, "حوار (يظهر سطر بسطر)"),
        (DIAGRAM, "رسم متحرك خطوة بخطوة"),
        (CODE, "كود مع الناتج"),
        (QUIZ, "سؤال اختيار من متعدد"),
        (BUILD, "ترتيب جملة (بالسحب أو بالضغط)"),
        (FLASHCARDS, "بطاقات بتتقلب (كلمات ومعاني)"),
        (GAP, "إكمال فراغ"),
        (MATCH, "توصيل كلمة بمعناها"),
        (TABLE, "جدول منظم (تصريفات وقواعد)"),
        (TIMELINE, "خط زمني بيتحرك مع الخطوات"),
    ]
    lesson = models.ForeignKey(Lesson, verbose_name="الدرس", on_delete=models.CASCADE, related_name="steps")
    order = models.PositiveIntegerField("الترتيب", default=0)
    type = models.CharField("نوع الخطوة", max_length=12, choices=TYPES, default=NOTE)

    # شرح / رسم / كود: العنوان.  شرح: النص.  عبارة: ملاحظة.  كود: الشرح.
    title = models.CharField("العنوان", max_length=200, blank=True)
    title_en = models.CharField("العنوان (إنجليزي)", max_length=200, blank=True, default="")
    text = models.TextField("النص / الملاحظة / الشرح", blank=True)
    text_en = models.TextField("النص / الملاحظة / الشرح (إنجليزي)", blank=True, default="")

    # بطاقة عبارة
    target = models.CharField("العبارة (باللغة المتعلَّمة)", max_length=255, blank=True)
    pronunciation = models.CharField("النطق بحروف عربية", max_length=255, blank=True)
    pronunciation_en = models.CharField("النطق بحروف لاتينية (إنجليزي)", max_length=255, blank=True, default="")
    meaning = models.CharField("المعنى بالعربي", max_length=255, blank=True)
    meaning_en = models.CharField("المعنى بالإنجليزي", max_length=255, blank=True, default="")
    dots = models.PositiveSmallIntegerField("عدد النقاط (للأرقام، اختياري)", null=True, blank=True)

    # رسم متحرك
    diagram_nodes = models.TextField("عناصر الرسم", blank=True, help_text="عنصر في كل سطر، بالترتيب. مثال: المستخدم / Load Balancer / سيرفر ١")
    diagram_nodes_en = models.TextField("عناصر الرسم (إنجليزي)", blank=True, default="", help_text="عنصر في كل سطر بنفس ترتيب العناصر العربية.")

    # شرح الخطوة في اللوحة الجانبية (كله اختياري)
    chapter = models.CharField("نوع الفصل (شارة الخطوة)", max_length=10, blank=True,
                               choices=[("problem", "المشكلة"), ("idea", "الفكرة"), ("technique", "التقنية"), ("solution", "الحل"), ("review", "مراجعة"), ("warn", "تحذير")],
                               help_text="اتركه فاضي ويتحدد تلقائي من نوع الخطوة وترتيبها.")
    callout = models.TextField("الفكرة الأساسية (بطاقة ملوّنة تحت الشرح)", blank=True)
    callout_en = models.TextField("الفكرة الأساسية (إنجليزي)", blank=True, default="")
    callout_kind = models.CharField("نوع البطاقة", max_length=8, blank=True, default="insight",
                                    choices=[("insight", "فكرة أساسية"), ("tip", "معلومة مفيدة"), ("warn", "تحذير"), ("next", "الجاي")])
    changes = models.TextField("إيه اللي اتغيّر (سطر لكل تغيير، يبدأ بـ + أو ~ أو -)", blank=True)
    changes_en = models.TextField("إيه اللي اتغيّر (إنجليزي)", blank=True, default="")
    metrics = models.TextField("عدّادات المسرح (سطر لكل عدّاد: الاسم = القيمة)", blank=True,
                               help_text="مثال: زمن الاستجابة = 120 ms. لو فاضي بيظهر عدّادات الخطوة والتقدّم.")
    metrics_en = models.TextField("عدّادات المسرح (إنجليزي)", blank=True, default="")
    # كود
    code = models.TextField("الكود", blank=True)
    output = models.TextField("الناتج (اختياري)", blank=True)

    # سؤال
    question = models.CharField("السؤال", max_length=300, blank=True)
    question_en = models.CharField("السؤال (إنجليزي)", max_length=300, blank=True, default="")
    options = models.TextField("الخيارات", blank=True, help_text="خيار في كل سطر")
    options_en = models.TextField("الخيارات (إنجليزي)", blank=True, default="", help_text="خيار في كل سطر بنفس ترتيب الخيارات العربية.")
    correct_option = models.PositiveSmallIntegerField("رقم الإجابة الصحيحة", null=True, blank=True, help_text="١ للخيار الأول، ٢ للتاني... (اكتبه بالأرقام الإنجليزية)")
    explanation = models.CharField("تعليق بعد الإجابة الصحيحة", max_length=400, blank=True)
    explanation_en = models.CharField("تعليق بعد الإجابة الصحيحة (إنجليزي)", max_length=400, blank=True, default="")

    # ترتيب جملة
    build_prompt = models.CharField("المطلوب بالعربي", max_length=300, blank=True)
    build_prompt_en = models.CharField("المطلوب بالإنجليزي", max_length=300, blank=True, default="")
    build_answer = models.CharField("الجملة الصحيحة", max_length=300, blank=True)
    build_extra = models.CharField("كلمات زيادة مشتتة (مفصولة بمسافة)", max_length=300, blank=True)

    # ---------- المسرح التفاعلي (كورسات اللغات) ----------
    # بطاقات بتتقلب: بطاقة في كل سطر «الوش | الضهر | تلميح اختياري»
    cards = models.TextField("البطاقات (الوش | الضهر | تلميح اختياري)", blank=True,
                             help_text="بطاقة في كل سطر: الكلمة الإنجليزية | المعنى | تلميح اختياري.")
    cards_en = models.TextField("البطاقات (إنجليزي)", blank=True, default="",
                                help_text="نفس عدد البطاقات وبنفس الترتيب.")
    # إكمال فراغ: جملة في كل سطر فيها ___، والإجابة في نفس ترتيب السطر
    gap_text = models.TextField("جمل الفراغ (سطر لكل جملة، فيها ___)", blank=True)
    gap_text_en = models.TextField("جمل الفراغ (إنجليزي)", blank=True, default="")
    gap_answer = models.TextField("إجابات الفراغ (سطر لكل إجابة)", blank=True,
                                  help_text="سطر لكل جملة بنفس ترتيبها. أكتر من إجابة مقبولة لنفس السطر: افصل بينهم بـ |")
    gap_options = models.TextField("اختيارات الفراغ (اختياري، سطر لكل اختيار)", blank=True,
                                   help_text="لو فاضي الطالب بيكتب الإجابة بنفسه. لو مليان بيختار من الاختيارات (لجملة واحدة بس).")
    gap_options_en = models.TextField("اختيارات الفراغ (إنجليزي)", blank=True, default="")
    # توصيل
    pairs = models.TextField("أزواج التوصيل (شمال | يمين)", blank=True,
                             help_text="زوج في كل سطر: الكلمة الإنجليزية | معناها بالعربي.")
    pairs_en = models.TextField("أزواج التوصيل (إنجليزي)", blank=True, default="")
    # جدول
    table_head = models.CharField("رأس الجدول (عمود | عمود)", max_length=300, blank=True)
    table_head_en = models.CharField("رأس الجدول (إنجليزي)", max_length=300, blank=True, default="")
    table_rows = models.TextField("صفوف الجدول (خلية | خلية)", blank=True, help_text="صف في كل سطر.")
    table_rows_en = models.TextField("صفوف الجدول (إنجليزي)", blank=True, default="")
    # خط زمني
    timeline_items = models.TextField("عناصر الخط الزمني (عنوان | ملاحظة)", blank=True,
                                      help_text="عنصر في كل سطر. كل عنصر بيتفعّل لوحده مع الخطوة.")
    timeline_items_en = models.TextField("عناصر الخط الزمني (إنجليزي)", blank=True, default="")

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

    @staticmethod
    def _rows(value):
        """سطر لكل صف، والخلية مفصولة بـ | (أو بـ · لو مفيش |)."""
        rows = []
        for ln in (value or "").splitlines():
            ln = ln.strip()
            if not ln:
                continue
            cells = [c.strip() for c in (ln.split("|") if "|" in ln else ln.split("·"))]
            rows.append([c for c in cells])
        return rows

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
        elif t == self.FLASHCARDS:
            rows = self._rows(self.cards)
            if len(rows) < 2:
                err["cards"] = "اكتب بطاقتين على الأقل (بطاقة في كل سطر: الوش | الضهر)."
            elif any(len(r) < 2 for r in rows):
                err["cards"] = "كل بطاقة لازم يكون فيها الوش والضهر مفصولين بـ |"
            elif len(self._rows(self.cards_en)) not in (0, len(rows)):
                err["cards_en"] = "البطاقات الإنجليزية لازم تكون بنفس عدد البطاقات العربية."
        elif t == self.GAP:
            sentences = self._lines(self.gap_text)
            answers = self._lines(self.gap_answer)
            opts = self._lines(self.gap_options)
            if not sentences:
                err["gap_text"] = "اكتب الجملة (أو الجمل) وفيها ___ مكان الفراغ."
            elif not any("___" in x or "…" in x for x in sentences):
                err["gap_text"] = "حدد الفراغ بـ ___ في الجملة."
            if not answers:
                err["gap_answer"] = "اكتب إجابة الفراغ."
            elif len(answers) != len(sentences):
                err["gap_answer"] = f"عدد الإجابات ({len(answers)}) لازم يساوي عدد الجمل ({len(sentences)})."
            if opts and len(sentences) > 1:
                err["gap_options"] = "الاختيارات بتشتغل مع جملة واحدة بس؛ سيبها فاضية لو فيه أكتر من جملة."
        elif t == self.MATCH:
            rows = self._rows(self.pairs)
            if len(rows) < 2:
                err["pairs"] = "اكتب زوجين على الأقل (زوج في كل سطر: شمال | يمين)."
            elif any(len(r) < 2 for r in rows):
                err["pairs"] = "كل زوج لازم يكون فيه ناحيتين مفصولين بـ |"
            elif len(self._rows(self.pairs_en)) not in (0, len(rows)):
                err["pairs_en"] = "الأزواج الإنجليزية لازم تكون بنفس عدد الأزواج العربية."
        elif t == self.TABLE:
            head = self._rows(self.table_head)
            rows = self._rows(self.table_rows)
            if not head or len(head[0]) < 2:
                err["table_head"] = "اكتب عمودين على الأقل في رأس الجدول مفصولين بـ |"
            elif not rows:
                err["table_rows"] = "اكتب صف واحد على الأقل."
            elif any(len(r) != len(head[0]) for r in rows):
                err["table_rows"] = f"كل صف لازم يكون فيه {len(head[0])} خلايا زي رأس الجدول."
        elif t == self.TIMELINE:
            if len(self._rows(self.timeline_items)) < 2:
                err["timeline_items"] = "اكتب عنصرين على الأقل (عنصر في كل سطر)."
        if err:
            raise ValidationError(err)

    def loc(self, field, lang="ar"):
        return pick_lang(self, field, lang)


    def to_player(self, lang="ar"):
        d = self._to_player(lang=lang)
        extra = {}
        if self.chapter:
            extra["chapter"] = self.chapter
        co_text = self.loc("callout", lang)
        if co_text:
            extra["callout"] = {"kind": self.callout_kind or "insight", "text": co_text}
        ch = []
        for ln in self._lines(self.loc("changes", lang)):
            k = ln[0] if ln[0] in "+~-" else "+"
            ch.append([k, ln.lstrip("+~- ").strip() if ln[0] in "+~-" else ln])
        if ch:
            extra["changes"] = ch
        ms = []
        for ln in self._lines(self.loc("metrics", lang)):
            if "=" in ln:
                a, b = ln.split("=", 1)
                ms.append([a.strip(), b.strip()])
        if ms:
            extra["metrics"] = ms
        d.update(extra)
        return d

    def _to_player(self, lang="ar"):
        """الشكل اللي مشغّل الدروس (player.js) بيفهمه."""
        t = self.type
        if t == self.NOTE:
            return {"type": "note", "title": self.loc("title", lang), "text": self.loc("text", lang)}
        if t == self.PHRASE:
            return {
                "type": "phrase",
                "t": self.target,
                "p": self.loc("pronunciation", lang),
                "a": self.loc("meaning", lang),
                "note": self.loc("text", lang),
                "n": self.dots,
            }
        if t == self.DIALOG:
            return {"type": "dialog", "lines": [[d.speaker, d.text, d.loc("translation", lang)] for d in self.dialog_lines.all()]}
        if t == self.DIAGRAM:
            ar_nodes = self._lines(self.diagram_nodes)
            en_nodes = self._lines(self.diagram_nodes_en) if lang == "en" else []
            nodes = en_nodes if len(en_nodes) == len(ar_nodes) and en_nodes else ar_nodes
            frames = []
            for f in self.frames.all():
                hl = [int(x) - 1 for x in f.highlight.replace("،", ",").replace(" ", ",").split(",") if x.strip().isdigit()]
                fr = {"hl": hl, "text": f.loc("text", lang), "label": f.loc("label", lang)}
                if f.ms is not None:
                    fr["ms"] = f.ms
                badge = f.loc("badge", lang)
                if badge:
                    fr["badge"] = badge
                    fr["tone"] = f.badge_tone
                    if f.badge_node:
                        fr["badge_at"] = f.badge_node - 1
                frames.append(fr)
            return {"type": "diagram", "title": self.loc("title", lang), "nodes": nodes, "frames": frames}
        if t == self.CODE:
            return {"type": "code", "title": self.loc("title", lang), "code": self.code, "out": self.output, "text": self.loc("text", lang)}
        if t == self.QUIZ:
            ar_opts = self._lines(self.options)
            en_opts = self._lines(self.options_en) if lang == "en" else []
            opts = en_opts if len(en_opts) == len(ar_opts) and en_opts else ar_opts
            return {"type": "quiz", "q": self.loc("question", lang), "opts": opts, "ans": (self.correct_option or 1) - 1, "why": self.loc("explanation", lang)}
        if t == self.BUILD:
            return {"type": "build", "prompt": self.loc("build_prompt", lang), "answer": self.build_answer, "extra": self.build_extra.split()}
        if t == self.FLASHCARDS:
            return {
                "type": "flashcards",
                "title": self.loc("title", lang),
                "text": self.loc("text", lang),
                "cards": [[c[0], c[1], c[2] if len(c) > 2 else ""] for c in self._rows(self.loc("cards", lang))],
            }
        if t == self.GAP:
            answers = [a.strip() for a in self._lines(self.gap_answer)]
            opts = self._lines(self.loc("gap_options", lang))
            return {
                "type": "gap",
                "title": self.loc("title", lang),
                "text": self.loc("text", lang),
                "sentences": self._lines(self.loc("gap_text", lang)),
                "answers": [[x.strip() for x in a.split("|") if x.strip()] for a in answers],
                "opts": opts,
            }
        if t == self.MATCH:
            return {
                "type": "match",
                "title": self.loc("title", lang),
                "text": self.loc("text", lang),
                "pairs": [[c[0], c[1]] for c in self._rows(self.loc("pairs", lang))],
            }
        if t == self.TABLE:
            head = self._rows(self.loc("table_head", lang))
            return {
                "type": "table",
                "title": self.loc("title", lang),
                "text": self.loc("text", lang),
                "head": head[0] if head else [],
                "rows": self._rows(self.loc("table_rows", lang)),
            }
        if t == self.TIMELINE:
            return {
                "type": "timeline",
                "title": self.loc("title", lang),
                "text": self.loc("text", lang),
                "items": [[c[0], c[1] if len(c) > 1 else ""] for c in self._rows(self.loc("timeline_items", lang))],
            }
        return {"type": "note", "title": self.loc("title", lang), "text": self.loc("text", lang)}


class DialogLine(models.Model):
    step = models.ForeignKey(Step, verbose_name="الخطوة", on_delete=models.CASCADE, related_name="dialog_lines")
    order = models.PositiveIntegerField("الترتيب", default=0)
    speaker = models.CharField("المتحدث", max_length=1, choices=[("A", "A (يمين/أول شخص)"), ("B", "B (الشخص التاني)")], default="A")
    text = models.CharField("الجملة", max_length=300)
    translation = models.CharField("الترجمة بالعربي", max_length=300, blank=True)
    translation_en = models.CharField("الترجمة بالإنجليزي", max_length=300, blank=True, default="")

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "سطر حوار"
        verbose_name_plural = "سطور الحوار"

    def __str__(self):
        return self.text

    def loc(self, field, lang="ar"):
        return pick_lang(self, field, lang)



class DiagramFrame(models.Model):
    step = models.ForeignKey(Step, verbose_name="الخطوة", on_delete=models.CASCADE, related_name="frames")
    order = models.PositiveIntegerField("الترتيب", default=0)
    highlight = models.CharField("العناصر المضاءة (أرقامها)", max_length=60, help_text="أرقام العناصر بالترتيب اللي كتبته (١ للأول). مثال: 1,2")
    text = models.TextField("الشرح اللي يظهر في الخطوة دي")
    text_en = models.TextField("الشرح (إنجليزي)", blank=True, default="")
    label = models.CharField("تسمية على السهم (اختياري)", max_length=60, blank=True)
    label_en = models.CharField("تسمية على السهم (إنجليزي)", max_length=60, blank=True, default="")
    ms = models.PositiveIntegerField("زمن الاستجابة بالمللي ثانية (اختياري)", null=True, blank=True, help_text="لو كتبته، العدّاد فوق الرسم بيعدّ من قيمة الخطوة السابقة لحد القيمة دي مع حركة الحزمة.")
    badge = models.CharField("شارة فوق آخر عنصر مضاء (اختياري)", max_length=40, blank=True, help_text="مثال: Cache miss")
    badge_en = models.CharField("الشارة (إنجليزي)", max_length=40, blank=True, default="")
    badge_node = models.PositiveSmallIntegerField("رقم العنصر اللي عليه الشارة (اختياري)", null=True, blank=True, help_text="١ للأول. لو سبته فاضي الشارة بتكون على آخر عنصر مضاء.")
    badge_tone = models.CharField("لون الشارة", max_length=8, blank=True, default="", choices=[("", "محايد"), ("good", "أخضر (نجاح)"), ("warn", "برتقالي (بطيء)"), ("bad", "أحمر (فشل)")])

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "خطوة رسم متحرك"
        verbose_name_plural = "خطوات الرسم المتحرك"

    def __str__(self):
        return self.text[:50]

    def loc(self, field, lang="ar"):
        return pick_lang(self, field, lang)


class LessonProgress(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="المستخدم", on_delete=models.CASCADE, related_name="lesson_progress")
    lesson = models.ForeignKey(Lesson, verbose_name="الدرس", on_delete=models.CASCADE, related_name="user_progress")
    completed_at = models.DateTimeField("تاريخ الإكمال", auto_now_add=True)

    class Meta:
        ordering = ["-completed_at"]
        verbose_name = "تقدّم درس"
        verbose_name_plural = "تقدّم الدروس"
        constraints = [models.UniqueConstraint(fields=["user", "lesson"], name="uniq_user_lesson_progress")]

    def __str__(self):
        return f"{self.user} — {self.lesson}"


class DailyActivity(models.Model):
    """يوم نشاط واحد لكل مستخدم: بيتحدّث لما يفتح درس، يخلّص درس، أو يراجع بطاقة."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="المستخدم", on_delete=models.CASCADE, related_name="daily_activity")
    day = models.DateField("اليوم")
    opened = models.PositiveIntegerField("دروس اتفتحت", default=0)
    completed = models.PositiveIntegerField("دروس اكتملت", default=0)
    reviews = models.PositiveIntegerField("بطاقات اتراجعت", default=0)

    class Meta:
        ordering = ["-day"]
        verbose_name = "نشاط يومي"
        verbose_name_plural = "النشاط اليومي"
        constraints = [models.UniqueConstraint(fields=["user", "day"], name="uniq_user_day_activity")]

    def __str__(self):
        return f"{self.user} — {self.day}"


def touch_activity(user, opened=0, completed=0, reviews=0, day=None):
    """يسجّل نشاط المستخدم في يوم معيّن (اليوم افتراضياً). آمن للتكرار."""
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    day = day or timezone.localdate()
    row, _ = DailyActivity.objects.get_or_create(user=user, day=day)
    if opened or completed or reviews:
        DailyActivity.objects.filter(pk=row.pk).update(
            opened=models.F("opened") + opened,
            completed=models.F("completed") + completed,
            reviews=models.F("reviews") + reviews,
        )
        row.refresh_from_db()
    return row


def streak_stats(user, day=None, review_goal=10):
    """أيام النشاط، السلسلة الحالية وأطول سلسلة، وحالة هدف اليوم.

    السلسلة بتتحسب من الأيام اللي فيها نشاط (فتح درس، إكمال درس، أو مراجعة بطاقات).
    اليوم بيتحسب لو فيه نشاط؛ لو مفيش، السلسلة بتتحسب من إمبارح عشان ما تنكسرش
    قبل ما اليوم يخلص.
    """
    day = day or timezone.localdate()
    days = sorted(set(DailyActivity.objects.filter(user=user).values_list("day", flat=True)))
    dayset = set(days)
    current = 0
    cursor = day if day in dayset else day - timedelta(days=1)
    while cursor in dayset:
        current += 1
        cursor -= timedelta(days=1)
    longest = 0
    run = 0
    prev = None
    for d in days:
        run = run + 1 if prev is not None and (d - prev).days == 1 else 1
        longest = max(longest, run)
        prev = d
    today = DailyActivity.objects.filter(user=user, day=day).first()
    done_today = today.completed if today else 0
    reviews_today = today.reviews if today else 0
    units = done_today + (reviews_today / review_goal if review_goal else 0)
    pct = max(0, min(100, int(round(units * 100))))
    return {
        "days": len(days),
        "current": current,
        "longest": max(longest, current),
        "active_today": day in dayset,
        "completed_today": done_today,
        "reviews_today": reviews_today,
        "review_goal": review_goal,
        "goal_pct": pct,
        "goal_met": pct >= 100,
    }


class ExerciseMiss(models.Model):
    """تمرين جاوب عليه المستخدم غلط — ده اللي بيبني قائمة «نقاط ضعفك»."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="المستخدم", on_delete=models.CASCADE, related_name="exercise_misses")
    step = models.ForeignKey("Step", verbose_name="التمرين", on_delete=models.CASCADE, related_name="misses")
    misses = models.PositiveIntegerField("عدد مرات الغلط", default=1)
    last_at = models.DateTimeField("آخر مرة", auto_now=True)

    class Meta:
        ordering = ["-last_at"]
        verbose_name = "غلطة تمرين"
        verbose_name_plural = "غلطات التمارين"
        constraints = [models.UniqueConstraint(fields=["user", "step"], name="uniq_user_step_miss")]

    def __str__(self):
        return f"{self.user} — {self.step}"


class ReviewCard(models.Model):
    """حالة تكرار متباعد لبطاقة واحدة (بطاقة جوّه خطوة «بطاقات بتتقلب»)."""
    GRADES = ("again", "hard", "good", "easy")

    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="المستخدم", on_delete=models.CASCADE, related_name="review_cards")
    step = models.ForeignKey("Step", verbose_name="الخطوة", on_delete=models.CASCADE, related_name="review_cards")
    card_index = models.PositiveSmallIntegerField("رقم البطاقة في الخطوة", default=0)
    ease = models.FloatField("معامل السهولة", default=2.5)
    interval_days = models.PositiveIntegerField("الفاصل بالأيام", default=0)
    reps = models.PositiveIntegerField("عدد المراجعات", default=0)
    lapses = models.PositiveIntegerField("عدد النسيان", default=0)
    due = models.DateField("مستحقة في", default=timezone.localdate)
    last_at = models.DateTimeField("آخر مراجعة", null=True, blank=True)

    class Meta:
        ordering = ["due", "id"]
        verbose_name = "بطاقة مراجعة"
        verbose_name_plural = "بطاقات المراجعة"
        constraints = [models.UniqueConstraint(fields=["user", "step", "card_index"], name="uniq_user_card_review")]

    def __str__(self):
        return f"{self.user} — {self.step_id}:{self.card_index}"

    def schedule(self, grade, day=None):
        """SM-2 مبسّط: again / hard / good / easy. بيرجّع نفس البطاقة بعد التحديث."""
        day = day or timezone.localdate()
        g = {"again": 0, "hard": 1, "good": 2, "easy": 3}.get((grade or "").strip().lower(), 2)
        if g == 0:
            self.lapses += 1
            self.reps = 0
            self.interval_days = 0
            self.ease = max(1.3, round(self.ease - 0.2, 2))
            self.due = day
        else:
            if g == 1:
                nxt = max(1, int(round((self.interval_days or 1) * 1.2)))
                self.ease = max(1.3, round(self.ease - 0.15, 2))
            elif g == 2:
                if self.reps == 0:
                    nxt = 1
                elif self.reps == 1:
                    nxt = 3
                else:
                    nxt = int(round(max(1, self.interval_days) * self.ease))
            else:
                if self.reps == 0:
                    nxt = 3
                else:
                    nxt = int(round(max(1, self.interval_days) * self.ease * 1.3))
                self.ease = min(3.2, round(self.ease + 0.15, 2))
            nxt = max(1, min(nxt, 365))
            self.interval_days = nxt
            self.reps += 1
            self.due = day + timedelta(days=nxt)
        self.last_at = timezone.now()
        return self


def accessible_courses(user):
    qs = Course.objects.filter(is_published=True, section__is_published=True).order_by("order", "id")
    if user is None or not user.is_authenticated:
        return qs.none()
    if user.is_staff or user.is_superuser:
        return qs
    return qs.filter(students=user).distinct()


def accessible_sections(user):
    qs = Section.objects.filter(is_published=True).order_by("order", "id")
    if user is None or not user.is_authenticated:
        return qs.none()
    if user.is_staff or user.is_superuser:
        return qs
    return qs.filter(courses__is_published=True, courses__students=user).distinct()


def accessible_lessons(user):
    qs = Lesson.objects.filter(
        is_published=True,
        unit__course__is_published=True,
        unit__course__section__is_published=True,
    )
    if user is None or not user.is_authenticated:
        return qs.none()
    if user.is_staff or user.is_superuser:
        return qs
    return qs.filter(unit__course__students=user).distinct()

