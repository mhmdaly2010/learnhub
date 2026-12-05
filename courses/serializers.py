from rest_framework import serializers

from .i18n import get_lang
from .models import Course, Lesson, Section, accessible_courses


def _req_lang(serializer):
    return get_lang(serializer.context.get("request"))


class LessonListSerializer(serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = ["id", "slug", "title", "description", "order"]

    def get_title(self, obj):
        return obj.loc("title", _req_lang(self))

    def get_description(self, obj):
        return obj.loc("description", _req_lang(self))


class LessonDetailSerializer(serializers.ModelSerializer):
    title = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    steps = serializers.SerializerMethodField()
    course = serializers.SerializerMethodField()
    mode = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = ["id", "slug", "title", "description", "course", "mode", "steps"]

    def get_mode(self, obj):
        return obj.unit.course.stage_mode or "diagram"

    def get_title(self, obj):
        return obj.loc("title", _req_lang(self))

    def get_description(self, obj):
        return obj.loc("description", _req_lang(self))

    def get_steps(self, obj):
        return obj.steps_payload(lang=_req_lang(self))

    def get_course(self, obj):
        c = obj.unit.course
        return {"id": c.id, "slug": c.slug, "name": c.loc("name", _req_lang(self)), "section": c.section.slug,
                "mode": c.stage_mode or "diagram"}


class CourseListSerializer(serializers.ModelSerializer):
    section = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    name = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    lesson_count = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = ["id", "slug", "section", "name", "native_name", "badge", "color", "speech_lang", "stage_mode", "description", "coming_soon", "lesson_count"]

    def get_name(self, obj):
        return obj.loc("name", _req_lang(self))

    def get_description(self, obj):
        return obj.loc("description", _req_lang(self))

    def get_lesson_count(self, obj):
        return obj.published_lessons().count()


class CourseDetailSerializer(CourseListSerializer):
    units = serializers.SerializerMethodField()

    class Meta(CourseListSerializer.Meta):
        fields = CourseListSerializer.Meta.fields + ["units"]

    def get_units(self, obj):
        lang = _req_lang(self)
        out = []
        for u in obj.units.all():
            lessons = u.lessons.filter(is_published=True)
            if lessons:
                out.append({
                    "id": u.id,
                    "title": u.loc("title", lang),
                    "lessons": LessonListSerializer(lessons, many=True, context=self.context).data,
                })
        return out


class SectionSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()
    courses = serializers.SerializerMethodField()

    class Meta:
        model = Section
        fields = ["id", "slug", "name", "icon", "description", "courses"]

    def get_name(self, obj):
        return obj.loc("name", _req_lang(self))

    def get_description(self, obj):
        return obj.loc("description", _req_lang(self))

    def get_courses(self, obj):
        req = self.context.get("request")
        qs = accessible_courses(req.user).filter(section=obj) if req is not None else obj.courses.filter(is_published=True)
        return CourseListSerializer(qs, many=True, context=self.context).data
