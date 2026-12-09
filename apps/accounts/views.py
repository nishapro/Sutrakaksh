"""Authentication and real student registration views for SutraKaksh."""
from __future__ import annotations

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render

from apps.accounts.forms import StudentRegistrationForm
from apps.curriculum.models import AnalyseQuestion, Course, Problem
from apps.schools.models import Classroom, School
from apps.schools.services import register_real_student


def landing_page(request):
    """Public homepage at / showcasing SutraKaksh for schools, principals, and students."""
    course_count = Course.objects.filter(is_published=True).count()
    question_count = AnalyseQuestion.objects.count() + Problem.objects.count()
    return render(
        request,
        "landing.html",
        {
            "course_count": course_count,
            "question_count": question_count,
        },
    )


class SutraLoginView(LoginView):
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


class SutraLogoutView(LogoutView):
    pass


@login_required
def post_login_redirect(request):
    """Send each role to its primary workspace."""
    user = request.user
    if user.is_superadmin:
        return redirect("admin:index")
    if user.is_teacher or user.is_school_admin:
        return redirect("teacher:dashboard")
    return redirect("curriculum:course_list")


def _grades_for_school_code(school_code: str) -> tuple[School | None, list[int]]:
    code = (school_code or "").strip().lower()
    if not code:
        return None, []
    school = School.objects.filter(code__iexact=code).first()
    if not school:
        return None, []
    grades = list(
        Classroom.objects.filter(school=school)
        .values_list("grade", flat=True)
        .distinct()
        .order_by("grade")
    )
    return school, grades


def _sections_for_school_grade(school_code: str, grade_raw: str | int | None) -> tuple[School | None, list[Classroom]]:
    code = (school_code or "").strip().lower()
    if not code:
        return None, []
    school = School.objects.filter(code__iexact=code).first()
    if not school:
        return None, []
    try:
        grade = int(grade_raw) if grade_raw not in (None, "") else None
    except (TypeError, ValueError):
        grade = None
    if grade is None:
        return school, []
    sections = list(Classroom.objects.filter(school=school, grade=grade).order_by("section"))
    return school, sections


def classroom_options_partial(request):
    """HTMX partial returning distinct Class (6-12) <option>s for a school_code."""
    school_code = request.GET.get("school_code", "")
    school, grades = _grades_for_school_code(school_code)
    selected_grade = request.GET.get("grade")
    try:
        selected_grade_int = int(selected_grade) if selected_grade else (grades[0] if grades else None)
    except (TypeError, ValueError):
        selected_grade_int = grades[0] if grades else None

    return render(
        request,
        "accounts/partials/grade_options.html",
        {
            "school": school,
            "school_code": school_code,
            "grades": grades,
            "selected_grade": selected_grade_int,
        },
    )


def section_options_partial(request):
    """HTMX partial returning Section <option>s for a school_code + grade."""
    school_code = request.GET.get("school_code", "")
    grade_raw = request.GET.get("grade")
    school, sections = _sections_for_school_grade(school_code, grade_raw)
    if school and not sections and not grade_raw:
        _, grades = _grades_for_school_code(school_code)
        if grades:
            _, sections = _sections_for_school_grade(school_code, grades[0])
    return render(
        request,
        "accounts/partials/section_options.html",
        {
            "school": school,
            "school_code": school_code,
            "sections": sections,
            "multiple_sections": len(sections) > 1,
            "selected_section": (request.GET.get("section") or "").strip().upper(),
        },
    )


def register_student_view(request):
    """Allow real students to register under an active school, Class (6-12), and Section."""
    if request.user.is_authenticated:
        return redirect("accounts:post_login")

    active_schools = list(School.objects.filter(is_active=True).order_by("name"))
    initial_code = request.GET.get("school_code") or (active_schools[0].code if len(active_schools) == 1 else "")

    if request.method == "POST":
        form = StudentRegistrationForm(request.POST)
        school_code = request.POST.get("school_code", initial_code)
        selected_school, grades = _grades_for_school_code(school_code)
        selected_grade_raw = request.POST.get("grade")
        try:
            selected_grade = int(selected_grade_raw) if selected_grade_raw else (grades[0] if grades else None)
        except (TypeError, ValueError):
            selected_grade = None
        _, sections = _sections_for_school_grade(school_code, selected_grade)
        selected_section = (request.POST.get("section") or "").strip().upper()

        if form.is_valid():
            try:
                user, _ = register_real_student(
                    classroom=form.cleaned_data["classroom"],
                    username=form.cleaned_data["username"],
                    email=form.cleaned_data["email"],
                    password=form.cleaned_data["password"],
                    first_name=form.cleaned_data["first_name"],
                    last_name=form.cleaned_data.get("last_name", ""),
                    roll_number=form.cleaned_data.get("roll_number"),
                )
            except ValidationError as exc:
                form.add_error(None, "; ".join(exc.messages))
            else:
                login(request, user)
                return redirect("curriculum:course_list")
    else:
        selected_school, grades = _grades_for_school_code(initial_code)
        selected_grade = grades[0] if grades else None
        _, sections = _sections_for_school_grade(initial_code, selected_grade)
        selected_section = sections[0].section.upper() if sections else ""
        form = StudentRegistrationForm(
            initial={"school_code": initial_code, "grade": selected_grade, "section": selected_section}
        )

    return render(
        request,
        "accounts/register.html",
        {
            "form": form,
            "active_schools": active_schools,
            "selected_school": selected_school,
            "grades": grades,
            "selected_grade": selected_grade,
            "sections": sections,
            "selected_section": selected_section,
        },
    )
