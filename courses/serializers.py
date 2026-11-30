from rest_framework import serializers

from .models import Course, Lesson, Section


class LessonListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Lesson
        fields = ["id", "slug", "title", "description", "order"]


class LessonDetailSerializer(serializers.ModelSerializer):
    steps = serializers.SerializerMethodField()
    course = serializers.SerializerMethodField()

    class Meta:
        model = Lesson
        fields = ["id", "slug", "title", "description", "course", "steps"]

    def get_steps(self, obj):
        return obj.steps_payload()

    def get_course(self, obj):
        c = obj.unit.course
        return {"id": c.id, "slug": c.slug, "name": c.name, "section": c.section.slug}


class CourseListSerializer(serializers.ModelSerializer):
    section = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    lesson_count = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = ["id", "slug", "section", "name", "native_name", "badge", "color", "speech_lang", "description", "coming_soon", "lesson_count"]

    def get_lesson_count(self, obj):
        return obj.published_lessons().count()


class CourseDetailSerializer(CourseListSerializer):
    units = serializers.SerializerMethodField()

    class Meta(CourseListSerializer.Meta):
        fields = CourseListSerializer.Meta.fields + ["units"]

    def get_units(self, obj):
        out = []
        for u in obj.units.all():
            lessons = u.lessons.filter(is_published=True)
            if lessons:
                out.append({"id": u.id, "title": u.title, "lessons": LessonListSerializer(lessons, many=True).data})
        return out


class SectionSerializer(serializers.ModelSerializer):
    courses = serializers.SerializerMethodField()

    class Meta:
        model = Section
        fields = ["id", "slug", "name", "icon", "description", "courses"]

    def get_courses(self, obj):
        return CourseListSerializer(obj.courses.filter(is_published=True), many=True).data
