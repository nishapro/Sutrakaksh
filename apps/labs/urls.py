"""URL routes for labs."""
from django.urls import path

from . import views

app_name = "labs"

urlpatterns = [
    path("problem/<int:problem_id>/submit/", views.submit_code, name="submit_code"),
    path("submission/<int:submission_id>/status/", views.submission_status, name="submission_status"),
    path("submission/<int:submission_id>/hint/", views.submission_hint, name="submission_hint"),
]
