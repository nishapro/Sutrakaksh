"""URL routes for accounts."""
from django.urls import path

from .views import (
    SutraLoginView,
    SutraLogoutView,
    classroom_options_partial,
    post_login_redirect,
    register_student_view,
    section_options_partial,
)

app_name = "accounts"

urlpatterns = [
    path("login/", SutraLoginView.as_view(), name="login"),
    path("logout/", SutraLogoutView.as_view(), name="logout"),
    path("register/", register_student_view, name="register"),
    path("classrooms/", classroom_options_partial, name="classroom_options"),
    path("sections/", section_options_partial, name="section_options"),
    path("redirect/", post_login_redirect, name="post_login"),
]
