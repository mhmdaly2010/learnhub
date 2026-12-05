from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("s/<slug:section_slug>/", views.section, name="section"),
    path("s/<slug:section_slug>/<slug:course_slug>/", views.course, name="course"),
    path("s/<slug:section_slug>/<slug:course_slug>/<slug:lesson_slug>/", views.lesson, name="lesson"),
]
