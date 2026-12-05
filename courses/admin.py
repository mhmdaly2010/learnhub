import io
import zipfile
from pathlib import Path

from django import forms
from django.contrib import admin, messages
from django.contrib.admin.widgets import FilteredSelectMultiple
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm
from django.http import FileResponse
from django.shortcuts import redirect, render
from django.urls import path, reverse

from .importer import ImportErrorList, import_data, import_many, load_text, summary

from .models import Course, DiagramFrame, DialogLine, Lesson, LessonProgress, Section, Step, Unit


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"multiple": True, "accept": ".json,application/json,.zip,application/zip"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            if not data:
                return [single_file_clean(None, initial)]
            return [single_file_clean(d, initial) for d in data]
        return [single_file_clean(data, initial)]


class ImportForm(forms.Form):
    file = MultipleFileField(label="ملفات أو مجلدات JSON (أو ملف ZIP)")
    update = forms.BooleanField(label="اكتب فوق الدروس/الكورسات الموجودة بنفس المعرّف (هيمسح تعديلاتك عليها)", required=False)


def _extract_uploaded_json(files):
    parsed = []
    errors = []
    multi_upload = len(files) > 1
    for f in files:
        name = getattr(f, "name", "file.json")
        if name.lower().endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(f.read())) as zf:
                    entries = sorted(
                        info.filename
                        for info in zf.infolist()
                        if not info.is_dir()
                        and info.filename.lower().endswith(".json")
                        and not info.filename.startswith("__MACOSX/")
                        and not Path(info.filename).name.startswith("._")
                    )
                    if not entries:
                        errors.append(f"{name}: الأرشيف مفيش فيه ملفات JSON")
                        continue
                    for entry in entries:
                        label = f"{name}/{entry}"
                        try:
                            data = load_text(zf.read(entry).decode("utf-8-sig"))
                            parsed.append((label, data))
                        except ImportErrorList as e:
                            for err in e.errors:
                                errors.append(f"{label}: {err}")
                        except UnicodeDecodeError:
                            errors.append(f"{label}: الملف لازم يكون بترميز UTF-8")
            except zipfile.BadZipFile:
                errors.append(f"{name}: ملف ZIP مش سليم")
        else:
            try:
                data = load_text(f.read().decode("utf-8-sig"))
                parsed.append((name, data))
            except ImportErrorList as e:
                for err in e.errors:
                    errors.append(f"{name}: {err}" if multi_upload else err)
            except UnicodeDecodeError:
                msg = "الملف لازم يكون بترميز UTF-8"
                errors.append(f"{name}: {msg}" if multi_upload else msg)
    return parsed, errors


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
                parsed, parse_errors = _extract_uploaded_json(form.cleaned_data["file"])
                if parse_errors:
                    result = parse_errors
                else:
                    try:
                        dry = "dry_run" in request.POST
                        n = import_many(parsed, update=form.cleaned_data["update"], dry_run=dry)
                        count = len(parsed)
                        if count > 1:
                            prefix = f"تجربة فقط ({count} ملفات، مفيش حاجة اتحفظت): " if dry else f"تم الاستيراد ({count} ملفات): "
                        else:
                            prefix = "تجربة فقط (مفيش حاجة اتحفظت): " if dry else "تم الاستيراد: "
                        messages.success(request, prefix + summary(n))
                        if not dry:
                            return redirect("admin:courses_section_changelist")
                    except ImportErrorList as e:
                        result = e.errors
        else:
            form = ImportForm()
        ctx = dict(self.admin_site.each_context(request), title="استيراد محتوى من ملفات أو مجلدات", form=form, errors=result, opts=self.model._meta)
        return render(request, "admin/courses/section/import.html", ctx)


class UnitInline(admin.TabularInline):
    model = Unit
    extra = 0
    fields = ("title", "title_en", "order")
    show_change_link = True


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("name", "name_en", "section", "badge", "student_count", "order", "is_published", "coming_soon")
    list_editable = ("order", "is_published", "coming_soon")
    list_filter = ("section", "is_published")
    search_fields = ("name", "name_en", "native_name", "slug")
    filter_horizontal = ("students",)
    inlines = [UnitInline]
    fieldsets = (
        (None, {"fields": ("section", "name", "name_en", "slug", "description", "description_en", "order", "is_published", "coming_soon")}),
        ("المظهر", {"fields": ("native_name", "badge", "color")}),
        ("المسرح والنطق (لكورسات اللغات)", {"fields": ("stage_mode", "speech_lang")}),
        ("الطلاب", {"fields": ("students",)}),
    )

    @admin.display(description="الطلاب")
    def student_count(self, obj):
        return obj.students.count()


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
    fields = ("order", "highlight", "text", "text_en", "label", "label_en", "ms", "badge", "badge_en", "badge_node", "badge_tone")


@admin.register(Step)
class StepAdmin(admin.ModelAdmin):
    list_display = ("__str__", "lesson", "type", "order")
    list_editable = ("order",)
    list_filter = ("type", "lesson__unit__course")
    search_fields = ("title", "title_en", "text", "text_en", "target", "question", "question_en",
                     "gap_text", "cards", "pairs", "table_rows")
    inlines = [DialogInline, FrameInline]
    fieldsets = (
        (None, {"fields": ("lesson", "order", "type")}),
        ("العنوان والنص (شرح / عبارة: ملاحظة / رسم: عنوان / كود: عنوان وشرح)", {"classes": ("g-note", "g-phrase", "g-diagram", "g-code", "g-flashcards", "g-gap", "g-match", "g-table", "g-timeline"), "fields": ("title", "title_en", "text", "text_en")}),
        ("بطاقة عبارة", {"classes": ("g-phrase",), "fields": ("target", "pronunciation", "pronunciation_en", "meaning", "meaning_en", "dots")}),
        ("رسم متحرك (العنوان في خانة العنوان، والخطوات في الجدول تحت)", {"classes": ("g-diagram",), "fields": ("diagram_nodes", "diagram_nodes_en")}),
        ("كود", {"classes": ("g-code",), "fields": ("code", "output")}),
        ("سؤال اختيار", {"classes": ("g-quiz",), "fields": ("question", "question_en", "options", "options_en", "correct_option", "explanation", "explanation_en")}),
        ("ترتيب جملة (بالسحب أو بالضغط)", {"classes": ("g-build",), "fields": ("build_prompt", "build_prompt_en", "build_answer", "build_extra")}),
        ("بطاقات بتتقلب", {"classes": ("g-flashcards",), "fields": ("cards", "cards_en")}),
        ("إكمال فراغ", {"classes": ("g-gap",), "fields": ("gap_text", "gap_text_en", "gap_answer", "gap_options", "gap_options_en")}),
        ("توصيل", {"classes": ("g-match",), "fields": ("pairs", "pairs_en")}),
        ("جدول منظم", {"classes": ("g-table",), "fields": ("table_head", "table_head_en", "table_rows", "table_rows_en")}),
        ("خط زمني", {"classes": ("g-timeline",), "fields": ("timeline_items", "timeline_items_en")}),
        ("شرح اللوحة الجانبية (اختياري، لكل الأنواع)", {"classes": ("collapse",), "fields": ("chapter", "callout_kind", "callout", "callout_en", "changes", "changes_en", "metrics", "metrics_en")}),
    )

    class Media:
        js = ("admin_extra/step_admin.js",)


@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):
    list_display = ("user", "lesson", "completed_at")
    list_filter = ("lesson__unit__course__section", "lesson__unit__course")
    search_fields = ("user__username", "user__email", "lesson__title")


User = get_user_model()


class UserCoursesChangeForm(UserChangeForm):
    courses = forms.ModelMultipleChoiceField(
        queryset=Course.objects.select_related("section").all(),
        required=False,
        widget=FilteredSelectMultiple("الكورسات", is_stacked=False),
        label="الكورسات المسجل بها",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["courses"].initial = self.instance.enrolled_courses.all()

    def save(self, commit=True):
        user = super().save(commit=False)
        old_save_m2m = self.save_m2m

        def _save_courses():
            old_save_m2m()
            user.enrolled_courses.set(self.cleaned_data["courses"])

        if commit:
            user.save()
            _save_courses()
        else:
            self.save_m2m = _save_courses
        return user


try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass


@admin.register(User)
class StudentUserAdmin(BaseUserAdmin):
    form = UserCoursesChangeForm
    list_display = BaseUserAdmin.list_display + ("enrolled_count",)
    fieldsets = BaseUserAdmin.fieldsets + (("الكورسات", {"fields": ("courses",)}),)

    @admin.display(description="الكورسات")
    def enrolled_count(self, obj):
        return obj.enrolled_courses.count()
