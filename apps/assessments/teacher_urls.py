"""Teacher URL routes for classroom analytics, seat provisioning, and marksheet exports."""
from django.urls import path

from . import views

app_name = "teacher"

urlpatterns = [
    path("", views.TeacherDashboardView.as_view(), name="dashboard"),
    path("classrooms/new/", views.CreateClassroomView.as_view(), name="create_classroom"),
    path("classroom/<int:classroom_id>/analytics/", views.ClassroomAnalyticsView.as_view(), name="classroom_analytics"),
    path("classroom/<int:classroom_id>/generate-seats/", views.GenerateSeatsView.as_view(), name="generate_seats"),
    path("classroom/<int:classroom_id>/capacity/", views.UpdateClassroomCapacityView.as_view(), name="update_capacity"),
    path("lab-tests/new/", views.LabTestCreateView.as_view(), name="create_lab_test"),
    path("questions/", views.TeacherQuestionListView.as_view(), name="question_list"),
    path("questions/new/", views.CreateCodingQuestionView.as_view(), name="create_question"),
    path("questions/<int:problem_id>/solution/", views.TeacherSolutionDetailView.as_view(), name="question_solution"),
    path("test/<int:test_id>/export/", views.ExportLabTestXlsxView.as_view(), name="export_test_xlsx"),
    path("curriculum/export/", views.ExportMasterCurriculumXlsxView.as_view(), name="export_curriculum_xlsx"),
]
