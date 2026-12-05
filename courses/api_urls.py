from django.urls import path
from rest_framework import routers, viewsets

from . import views
from .models import Course, Lesson, Section
from .serializers import (CourseDetailSerializer, CourseListSerializer, LessonDetailSerializer, SectionSerializer)


class SectionViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/sections/  و  /api/sections/<slug>/"""
    queryset = Section.objects.filter(is_published=True)
    serializer_class = SectionSerializer
    lookup_field = "slug"


class CourseViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/courses/ (فلتر: ?section=<slug>)  و  /api/courses/<id>/ (فيه الوحدات والدروس)"""
    serializer_class = CourseListSerializer

    def get_queryset(self):
        qs = Course.objects.filter(is_published=True, section__is_published=True).select_related("section")
        sec = self.request.query_params.get("section")
        return qs.filter(section__slug=sec) if sec else qs

    def get_serializer_class(self):
        return CourseDetailSerializer if self.action == "retrieve" else CourseListSerializer


class LessonViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/lessons/<id>/ : الدرس بكل خطوات التشغيل."""
    serializer_class = LessonDetailSerializer

    def get_queryset(self):
        return Lesson.objects.filter(is_published=True, unit__course__is_published=True).select_related("unit__course__section")

    def list(self, request, *a, **kw):
        from rest_framework.response import Response
        from rest_framework.exceptions import MethodNotAllowed
        raise MethodNotAllowed("GET", detail="استخدم /api/courses/<id>/ لعرض دروس الكورس.")


router = routers.DefaultRouter()
router.register("sections", SectionViewSet, basename="api-section")
router.register("courses", CourseViewSet, basename="api-course")
router.register("lessons", LessonViewSet, basename="api-lesson")
urlpatterns = router.urls + [
    path("search/", views.search, name="api-search"),
    path("search-index/", views.search_index, name="api-search-index"),
    path("progress/", views.user_progress, name="api-progress"),
]
