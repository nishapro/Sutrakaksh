"""URL routes for curriculum."""
from django.urls import path

from . import views

app_name = "curriculum"

urlpatterns = [
    path("", views.course_list, name="course_list"),
    path("dashboard/", views.student_dashboard, name="student_dashboard"),
    path("unit/<int:unit_id>/", views.lesson_unit_detail, name="unit_detail"),
    path("unit/<int:unit_id>/complete/", views.mark_learn_complete, name="mark_learn_complete"),
    path("unit/<int:unit_id>/analyse/", views.check_analyse_answers, name="check_analyse"),
]
