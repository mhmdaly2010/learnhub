from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("lang/<str:code>/", views.set_lang, name="set_lang"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.profile_view, name="profile"),
    path("exercises/", views.exercises, name="exercises"),
    path("review/", views.review, name="review"),
    path("summaries/", views.summaries, name="summaries"),
    path("s/<slug:section_slug>/", views.section, name="section"),
    path("s/<slug:section_slug>/<slug:course_slug>/", views.course, name="course"),
    path("s/<slug:section_slug>/<slug:course_slug>/<slug:lesson_slug>/", views.lesson, name="lesson"),
]
