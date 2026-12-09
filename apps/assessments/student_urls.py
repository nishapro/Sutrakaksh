"""Student URL routes for timed lab tests."""
from django.urls import path

from . import views

app_name = "assessments_student"

urlpatterns = [
    path("<int:test_id>/", views.student_lab_test, name="lab_test"),
    path("<int:test_id>/beacon/", views.tab_switch_beacon, name="tab_beacon"),
    path("<int:test_id>/submit/", views.finalize_lab_test, name="finalize_test"),
]
