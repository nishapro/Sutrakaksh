"""Root URL configuration for SutraKaksh."""
from django.contrib import admin
from django.urls import include, path

from apps.accounts.views import landing_page
from apps.curriculum.views import explore_course_detail, explore_courses

admin.site.site_header = "SutraKaksh Admin CMS"
admin.site.site_title = "SutraKaksh"
admin.site.index_title = "Curriculum, Schools & Assessments"

urlpatterns = [
    path("", landing_page, name="home"),
    path("explore/", explore_courses, name="explore_courses"),
    path("explore/<slug:slug>/", explore_course_detail, name="explore_course_detail"),
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("courses/", include("apps.curriculum.urls")),
    path("labs/", include("apps.labs.urls")),
    path("tests/", include("apps.assessments.student_urls")),
    path("teacher/", include("apps.assessments.teacher_urls")),
]
