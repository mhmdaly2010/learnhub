from django import forms
from django.contrib import admin, messages
from django.http import FileResponse
from django.shortcuts import redirect, render
from django.urls import path, reverse

from .importer import ImportErrorList, import_data, load_text, summary

from .models import Course, DiagramFrame, DialogLine, Lesson, Section, Step, Unit


class ImportForm(forms.Form):
    file = forms.FileField(label="ملف JSON")
    update = forms.BooleanField(label="اكتب فوق الدروس/الكورسات الموجودة بنفس المعرّف (هيمسح تعديلاتك عليها)", required=False)


class CourseInline(admin.TabularInline):
    model = Course
    extra = 0
    fields = ("name", "name_en", "slug", "order", "is_published", "coming_soon")
    show_change_link = True


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("name", "name_en", "icon", "slug", "order", "is_published")
    list_editable = ("order", "is_published")
    prepopulated_fields = {}
    inlines = [CourseInline]
    search_fields = ("name", "name_en", "slug")
    fieldsets = (
        (None, {"fields": ("name", "name_en", "slug", "icon", "description", "description_en", "order", "is_published")}),
    )
    change_list_template = "admin/courses/section/change_list.html"

    def get_urls(self):
        return [
            path("import/", self.admin_site.admin_view(self.import_view), name="courses_section_import"),
            path("import/example/", self.admin_site.admin_view(self.example_view), name="courses_section_import_example"),
        ] + super().get_urls()

    def example_view(self, request):
        from pathlib import Path
        f = Path(__file__).parent / "fixtures" / "example_import.json"
        return FileResponse(open(f, "rb"), as_attachment=True, filename="example_import.json")

    def import_view(self, request):
        if not self.has_add_permission(request):
            return redirect("admin:courses_section_changelist")
        result = None
        if request.method == "POST":
            form = ImportForm(request.POST, request.FILES)
            if form.is_valid():
                try:
                    data = load_text(form.cleaned_data["file"].read().decode("utf-8-sig"))
                    dry = "dry_run" in request.POST
                    n = import_data(data, update=form.cleaned_data["update"], dry_run=dry)
                    msg = ("تجربة فقط (مفيش حاجة اتحفظت): " if dry else "تم الاستيراد: ") + summary(n)
                    messages.success(request, msg)
                    if not dry:
                        return redirect("admin:courses_section_changelist")
                except ImportErrorList as e:
                    result = e.errors
                except UnicodeDecodeError:
                    result = ["الملف لازم يكون بترميز UTF-8"]
        else:
            form = ImportForm()
        ctx = dict(self.admin_site.each_context(request), title="استيراد محتوى من ملف", form=form, errors=result, opts=self.model._meta)
        return render(request, "admin/courses/section/import.html", ctx)


class UnitInline(admin.TabularInline):
    model = Unit
    extra = 0
    fields = ("title", "title_en", "order")
    show_change_link = True


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("name", "name_en", "section", "badge", "order", "is_published", "coming_soon")
    list_editable = ("order", "is_published", "coming_soon")
    list_filter = ("section", "is_published")
    search_fields = ("name", "name_en", "native_name", "slug")
    inlines = [UnitInline]
    fieldsets = (
        (None, {"fields": ("section", "name", "name_en", "slug", "description", "description_en", "order", "is_published", "coming_soon")}),
        ("المظهر", {"fields": ("native_name", "badge", "color")}),
        ("النطق الصوتي (لكورسات اللغات)", {"fields": ("speech_lang",)}),
    )


class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 0
    fields = ("title", "title_en", "slug", "order", "is_published")
    show_change_link = True


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ("title", "title_en", "course", "order")
    list_editable = ("order",)
    list_filter = ("course__section", "course")
    search_fields = ("title", "title_en")
    inlines = [LessonInline]


class StepInline(admin.TabularInline):
    model = Step
    extra = 0
    fields = ("order", "type", "title", "title_en", "target", "question")
    readonly_fields = ()
    show_change_link = True
    verbose_name_plural = "الخطوات (اضغط 'تغيير' لتعديل محتوى الخطوة، أو '+' لإضافة خطوة)"


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "title_en", "unit", "step_count", "order", "is_published")
    list_editable = ("order", "is_published")
    list_filter = ("unit__course__section", "unit__course", "is_published")
    search_fields = ("title", "title_en", "slug")
    inlines = [StepInline]

    @admin.display(description="عدد الخطوات")
    def step_count(self, obj):
        return obj.steps.count()


class DialogInline(admin.TabularInline):
    model = DialogLine
    extra = 1
    fields = ("order", "speaker", "text", "translation", "translation_en")


class FrameInline(admin.TabularInline):
    model = DiagramFrame
    extra = 1
    fields = ("order", "highlight", "text", "text_en", "label", "label_en")


@admin.register(Step)
class StepAdmin(admin.ModelAdmin):
    list_display = ("__str__", "lesson", "type", "order")
    list_editable = ("order",)
    list_filter = ("type", "lesson__unit__course")
    search_fields = ("title", "title_en", "text", "text_en", "target", "question", "question_en")
    inlines = [DialogInline, FrameInline]
    fieldsets = (
        (None, {"fields": ("lesson", "order", "type")}),
        ("العنوان والنص (شرح / عبارة: ملاحظة / رسم: عنوان / كود: عنوان وشرح)", {"classes": ("g-note", "g-phrase", "g-diagram", "g-code"), "fields": ("title", "title_en", "text", "text_en")}),
        ("بطاقة عبارة", {"classes": ("g-phrase",), "fields": ("target", "pronunciation", "pronunciation_en", "meaning", "meaning_en", "dots")}),
        ("رسم متحرك (العنوان في خانة العنوان، والخطوات في الجدول تحت)", {"classes": ("g-diagram",), "fields": ("diagram_nodes", "diagram_nodes_en")}),
        ("كود", {"classes": ("g-code",), "fields": ("code", "output")}),
        ("سؤال اختيار", {"classes": ("g-quiz",), "fields": ("question", "question_en", "options", "options_en", "correct_option", "explanation", "explanation_en")}),
        ("ترتيب جملة", {"classes": ("g-build",), "fields": ("build_prompt", "build_prompt_en", "build_answer", "build_extra")}),
        ("شرح اللوحة الجانبية (اختياري، لكل الأنواع)", {"classes": ("collapse",), "fields": ("chapter", "callout_kind", "callout", "callout_en", "changes", "changes_en", "metrics", "metrics_en")}),
    )

    class Media:
        js = ("admin_extra/step_admin.js",)
