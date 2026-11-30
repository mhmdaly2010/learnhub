from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "لوحة تحكم منصة التعلّم"
admin.site.site_title = "لوحة التحكم"
admin.site.index_title = "إدارة الأقسام والكورسات والدروس"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("courses.api_urls")),
    path("", include("courses.urls")),
]
