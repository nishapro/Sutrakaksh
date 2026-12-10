"""Root URL configuration for SutraKaksh."""
from django.contrib import admin
from django.urls import include, path

from apps.accounts.public_views import privacy_page, robots_txt, schools_page, sitemap_xml, terms_page
from apps.accounts.views import landing_page
from apps.curriculum.views import explore_course_detail, explore_courses, explore_unit_preview

admin.site.site_header = "SutraKaksh Admin CMS"
admin.site.site_title = "SutraKaksh"
admin.site.index_title = "Curriculum, Schools & Assessments"

urlpatterns = [
    path("", landing_page, name="home"),
    path("schools/", schools_page, name="schools_page"),
    path("privacy/", privacy_page, name="privacy_page"),
    path("terms/", terms_page, name="terms_page"),
    path("robots.txt", robots_txt, name="robots_txt"),
    path("sitemap.xml", sitemap_xml, name="sitemap_xml"),
    path("explore/", explore_courses, name="explore_courses"),
    path("explore/<slug:slug>/", explore_course_detail, name="explore_course_detail"),
    path("explore/<slug:slug>/unit/<int:unit_id>/", explore_unit_preview, name="explore_unit_preview"),
    *[
        path(f"cbse-class-{g}/", explore_courses, {"grade_override": g}, name=f"cbse_class_{g}")
        for g in range(6, 13)
    ],
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("courses/", include("apps.curriculum.urls")),
    path("labs/", include("apps.labs.urls")),
    path("tests/", include("apps.assessments.student_urls")),
    path("teacher/", include("apps.assessments.teacher_urls")),
]
