"""Student lab test views and multi-tenant Teacher dashboard & Excel export views."""
from __future__ import annotations

import csv
import re
from datetime import timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Avg, Count, Q
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.http import require_POST
from openpyxl import Workbook

from apps.accounts.mixins import RoleRequiredMixin, SchoolScopedMixin
from apps.assessments.models import LabTest, LabTestAttempt, LabTestProblem
from apps.curriculum.models import Course, LessonUnit, Module, Problem, TestCase
from apps.curriculum.views import render_markdown_safe
from apps.labs.models import Submission, UnitProgress
from apps.schools.models import Classroom, StudentEnrollment
from apps.schools.services import bulk_provision_seat_codes
from services.curriculum_workbook import build_master_curriculum_workbook


# ---------------------------------------------------------------------------
# Student Timed Lab Test Views
# ---------------------------------------------------------------------------


@login_required
def student_lab_test(request, test_id: int):
    lab_test = get_object_or_404(LabTest.objects.select_related("classroom"), pk=test_id)
    if not StudentEnrollment.objects.filter(classroom=lab_test.classroom, student=request.user).exists():
        raise PermissionDenied("You are not enrolled in this classroom.")

    attempt, _ = LabTestAttempt.objects.get_or_create(lab_test=lab_test, student=request.user)
    remaining_seconds = max(0, int((attempt.deadline - timezone.now()).total_seconds()))

    test_problems = list(
        LabTestProblem.objects.filter(lab_test=lab_test)
        .select_related("problem", "problem__lesson_unit", "problem__lesson_unit__module__course")
        .prefetch_related("problem__test_cases")
        .order_by("order")
    )

    active_idx = 0
    try:
        active_idx = max(0, min(len(test_problems) - 1, int(request.GET.get("q", 1)) - 1))
    except (TypeError, ValueError):
        active_idx = 0

    active_tp = test_problems[active_idx] if test_problems else None
    sample_cases = (
        [tc for tc in active_tp.problem.test_cases.order_by("order") if tc.is_sample]
        if active_tp
        else []
    )
    latest_sub = (
        Submission.objects.filter(
            student=request.user,
            problem=active_tp.problem,
            lab_test=lab_test,
        ).first()
        if active_tp
        else None
    )

    return render(
        request,
        "assessments/lab_test.html",
        {
            "lab_test": lab_test,
            "attempt": attempt,
            "remaining_seconds": remaining_seconds,
            "test_problems": test_problems,
            "active_tp": active_tp,
            "active_idx": active_idx + 1,
            "statement_html": render_markdown_safe(active_tp.problem.statement_md) if active_tp else "",
            "sample_cases": sample_cases,
            "initial_code": latest_sub.code if latest_sub else (active_tp.problem.starter_code if active_tp else ""),
            "latest_sub": latest_sub,
        },
    )


@login_required
@require_POST
def tab_switch_beacon(request, test_id: int):
    attempt = get_object_or_404(LabTestAttempt, lab_test_id=test_id, student=request.user)
    if not attempt.is_finalized and not attempt.is_expired:
        attempt.tab_switch_count += 1
        attempt.save(update_fields=["tab_switch_count"])
    return JsonResponse({"tab_switch_count": attempt.tab_switch_count})


@login_required
@require_POST
def finalize_lab_test(request, test_id: int):
    attempt = get_object_or_404(LabTestAttempt, lab_test_id=test_id, student=request.user)
    if not attempt.is_finalized:
        attempt.is_finalized = True
        attempt.submitted_at = timezone.now()
        attempt.save(update_fields=["is_finalized", "submitted_at"])
    return redirect("assessments_student:lab_test", test_id=test_id)


# ---------------------------------------------------------------------------
# Teacher Views (Multi-Tenant Scoped via SchoolScopedMixin)
# ---------------------------------------------------------------------------


def _classroom_search_q(query: str) -> Q:
    """Build a Q filter matching classroom name/shorthand (e.g. '9A', 'Class 10'), school, or enrolled students."""
    cond = (
        Q(school__name__icontains=query)
        | Q(school__code__icontains=query)
        | Q(section__icontains=query)
        | Q(enrollments__seat_code__icontains=query)
        | Q(enrollments__student__username__icontains=query)
        | Q(enrollments__student__first_name__icontains=query)
        | Q(enrollments__student__last_name__icontains=query)
    )
    match = re.fullmatch(r"(?:class\s*)?(\d{1,2})\s*([a-zA-Z]{1,10})?", query.strip(), flags=re.IGNORECASE)
    if match:
        g_val = int(match.group(1))
        sec_val = match.group(2)
        if sec_val:
            cond |= Q(grade=g_val, section__iexact=sec_val)
        else:
            cond |= Q(grade=g_val)
    return cond


class TeacherDashboardView(SchoolScopedMixin, View):
    school_lookup = "school"

    def get(self, request):
        grade_filter = (request.GET.get("grade") or "").strip()
        section_filter = (request.GET.get("section") or "").strip().upper()
        q = (request.GET.get("q") or "").strip()

        base_classrooms = (
            self.scope_queryset(Classroom.objects.select_related("school", "teacher"))
            .annotate(student_count=Count("enrollments", distinct=True))
            .order_by("grade", "section")
        )
        available_grades = sorted(set(base_classrooms.values_list("grade", flat=True)))
        available_sections = sorted(
            {s for s in base_classrooms.values_list("section", flat=True) if s}
        )

        classrooms = base_classrooms
        if grade_filter.isdigit():
            classrooms = classrooms.filter(grade=int(grade_filter))
        if section_filter:
            classrooms = classrooms.filter(section__iexact=section_filter)
        if q:
            classrooms = classrooms.filter(_classroom_search_q(q)).distinct()

        matching_students = []
        if q:
            stu_qs = StudentEnrollment.objects.filter(classroom__in=base_classrooms).select_related(
                "student", "classroom"
            )
            if grade_filter.isdigit():
                stu_qs = stu_qs.filter(classroom__grade=int(grade_filter))
            if section_filter:
                stu_qs = stu_qs.filter(classroom__section__iexact=section_filter)
            stu_qs = stu_qs.filter(
                Q(seat_code__icontains=q)
                | Q(student__username__icontains=q)
                | Q(student__first_name__icontains=q)
                | Q(student__last_name__icontains=q)
            ).order_by("classroom__grade", "classroom__section", "roll_number", "seat_code")
            matching_students = list(stu_qs[:50])

        lab_tests = (
            LabTest.objects.filter(classroom__in=classrooms)
            .select_related("classroom")
            .annotate(attempt_count=Count("attempts", distinct=True))
            .order_by("-starts_at")[:10]
        )
        return render(
            request,
            "teacher/dashboard.html",
            {
                "classrooms": classrooms,
                "total_classrooms_count": base_classrooms.count(),
                "lab_tests": lab_tests,
                "grade_filter": grade_filter,
                "section_filter": section_filter,
                "q": q,
                "available_grades": available_grades,
                "available_sections": available_sections,
                "has_multiple_sections": len(available_sections) > 1,
                "matching_students": matching_students,
            },
        )


class ClassroomAnalyticsView(SchoolScopedMixin, View):
    def get(self, request, classroom_id: int):
        classroom = get_object_or_404(Classroom.objects.select_related("school"), pk=classroom_id)
        self.assert_same_school(classroom.school_id)

        q = (request.GET.get("q") or "").strip()
        enrollments_qs = (
            StudentEnrollment.objects.filter(classroom=classroom)
            .select_related("student")
            .order_by("roll_number", "seat_code")
        )
        total_enrolled_count = enrollments_qs.count()
        if q:
            stu_cond = (
                Q(seat_code__icontains=q)
                | Q(student__username__icontains=q)
                | Q(student__first_name__icontains=q)
                | Q(student__last_name__icontains=q)
            )
            if q.isdigit():
                stu_cond |= Q(roll_number=int(q))
            enrollments_qs = enrollments_qs.filter(stu_cond)
        enrollments = list(enrollments_qs)
        courses = list(classroom.courses.prefetch_related("modules__units").order_by("order"))
        modules = [mod for c in courses for mod in c.modules.all()]

        student_ids = [e.student_id for e in enrollments]
        all_units = [u for mod in modules for u in mod.units.all()]
        unit_ids = [u.id for u in all_units]
        question_units = [u for u in all_units if u.question_type != LessonUnit.QuestionType.CONCEPT]
        question_unit_ids = [u.id for u in question_units]

        progress_rows = UnitProgress.objects.filter(
            student_id__in=student_ids,
            lesson_unit_id__in=unit_ids,
        )
        progress_lookup = {(p.student_id, p.lesson_unit_id): p for p in progress_rows}

        matrix = []
        active_students = 0
        for enr in enrollments:
            mod_cells = []
            for mod in modules:
                units = list(mod.units.all())
                done = sum(
                    1
                    for u in units
                    if progress_lookup.get((enr.student_id, u.id))
                    and progress_lookup[(enr.student_id, u.id)].is_completed
                )
                pct = int((done / len(units)) * 100) if units else 0
                mod_cells.append({"done": done, "total": len(units), "pct": pct})

            q_attempted = [
                progress_lookup[(enr.student_id, qid)]
                for qid in question_unit_ids
                if (enr.student_id, qid) in progress_lookup and progress_lookup[(enr.student_id, qid)].attempts > 0
            ]
            if q_attempted:
                active_students += 1
            q_completed = sum(1 for p in q_attempted if p.is_completed)
            total_score = round(sum(p.best_score for p in q_attempted), 1)
            avg_score = round(total_score / len(q_attempted), 1) if q_attempted else 0.0

            matrix.append(
                {
                    "enrollment": enr,
                    "cells": mod_cells,
                    "attempted": len(q_attempted),
                    "total_questions": len(question_unit_ids),
                    "completed": q_completed,
                    "total_score": total_score,
                    "avg_score": avg_score,
                }
            )

        weak_units = (
            LessonUnit.objects.filter(id__in=unit_ids)
            .annotate(
                avg_score=Avg(
                    "progress_records__best_score",
                    filter=Q(progress_records__student_id__in=student_ids),
                ),
                completed_count=Count(
                    "progress_records",
                    filter=Q(
                        progress_records__student_id__in=student_ids,
                        progress_records__is_completed=True,
                    ),
                ),
            )
            .order_by("avg_score")[:5]
        )

        return render(
            request,
            "teacher/classroom_analytics.html",
            {
                "classroom": classroom,
                "enrollments": enrollments,
                "total_enrolled_count": total_enrolled_count,
                "q": q,
                "modules": modules,
                "matrix": matrix,
                "weak_units": weak_units,
                "active_students": active_students,
                "total_questions": len(question_unit_ids),
            },
        )


class GenerateSeatsView(SchoolScopedMixin, View):
    def post(self, request, classroom_id: int):
        classroom = get_object_or_404(Classroom.objects.select_related("school"), pk=classroom_id)
        self.assert_same_school(classroom.school_id)

        try:
            count = int(request.POST.get("count", 10))
        except (TypeError, ValueError):
            count = 10
        count = max(1, min(100, count))

        try:
            seats = bulk_provision_seat_codes(classroom=classroom, count=count)
        except ValidationError as exc:
            return HttpResponseBadRequest("; ".join(exc.messages))
        response = HttpResponse(content_type="text/csv")
        filename = f"seat_codes_{classroom.school.code}_{classroom.grade}{classroom.section}.csv"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'

        writer = csv.writer(response)
        writer.writerow(["Seat Code (Username)", "Roll Number", "Temporary PIN", "Classroom"])
        for seat in seats:
            writer.writerow([seat.seat_code, seat.roll_number, seat.password, str(classroom)])
        return response


def _teacher_dashboard_redirect(request):
    """Redirect back to Teacher Dashboard while preserving active Class/Section/Search filters."""
    params = {}
    for key, post_key in (("grade", "filter_grade"), ("section", "filter_section"), ("q", "filter_q")):
        val = (request.POST.get(post_key) or "").strip()
        if val:
            params[key] = val
    url = reverse("teacher:dashboard")
    if params:
        return redirect(f"{url}?{urlencode(params)}")
    return redirect(url)


class UpdateClassroomCapacityView(SchoolScopedMixin, View):
    """Allow teachers or school admins to adjust per-class student capacity anytime."""

    def post(self, request, classroom_id: int):
        classroom = get_object_or_404(Classroom.objects.select_related("school"), pk=classroom_id)
        self.assert_same_school(classroom.school_id)

        try:
            new_cap = int(request.POST.get("max_students", 50))
        except (TypeError, ValueError):
            return HttpResponseBadRequest("Invalid capacity value.")
        new_cap = max(1, min(500, new_cap))

        classroom.max_students = new_cap
        classroom.save(update_fields=["max_students"])
        messages.success(
            request,
            f"Updated Class {classroom.grade}{classroom.section} seat limit to {new_cap} students.",
        )
        return _teacher_dashboard_redirect(request)


class CreateClassroomView(SchoolScopedMixin, View):
    """Allow teachers or school admins to add a new Class & optional Section."""

    def post(self, request):
        school = request.user.school
        if not school:
            return HttpResponseBadRequest("Your account is not linked to a school.")

        try:
            grade = int(request.POST.get("grade", 9))
        except (TypeError, ValueError):
            return HttpResponseBadRequest("Invalid grade.")
        if grade < 6 or grade > 12:
            return HttpResponseBadRequest("Grade must be between 6 and 12.")

        section = (request.POST.get("section") or "").strip().upper()[:10]
        academic_year = (request.POST.get("academic_year") or "2026-27").strip()[:20]

        classroom, created = Classroom.objects.get_or_create(
            school=school,
            grade=grade,
            section=section,
            academic_year=academic_year,
            defaults={
                "max_students": school.default_class_capacity,
                "teacher": request.user,
            },
        )
        if created:
            grade_courses = Course.objects.filter(grade=grade, is_published=True)
            if grade_courses.exists():
                classroom.courses.set(grade_courses)
            messages.success(request, f"Added Class {classroom.grade}{classroom.section}.")
        else:
            messages.info(request, f"Class {classroom.grade}{classroom.section} already exists.")
        return _teacher_dashboard_redirect(request)


class LabTestCreateView(SchoolScopedMixin, View):
    def get(self, request):
        classrooms = self.scope_queryset(Classroom.objects.select_related("school")).order_by("grade", "section")
        problems = Problem.objects.select_related("lesson_unit__module__course").order_by(
            "lesson_unit__module__course__grade",
            "lesson_unit__order",
        )
        return render(
            request,
            "teacher/lab_test_form.html",
            {
                "classrooms": classrooms,
                "problems": problems,
            },
        )

    def post(self, request):
        classroom = get_object_or_404(Classroom, pk=request.POST.get("classroom_id"))
        self.assert_same_school(classroom.school_id)

        title = (request.POST.get("title") or "").strip() or "Practical Lab Test"
        duration_mins = max(10, min(180, int(request.POST.get("duration_mins") or 40)))
        problem_ids = request.POST.getlist("problem_ids")

        now = timezone.now()
        lab_test = LabTest.objects.create(
            classroom=classroom,
            title=title,
            starts_at=now,
            ends_at=now + timedelta(days=1),
            duration_mins=duration_mins,
            lock_copy_paste=bool(request.POST.get("lock_copy_paste")),
            created_by=request.user,
        )
        for order_idx, pid in enumerate(problem_ids, start=1):
            problem = Problem.objects.filter(pk=pid).first()
            if problem:
                LabTestProblem.objects.create(
                    lab_test=lab_test,
                    problem=problem,
                    max_marks=10,
                    order=order_idx,
                )
        return redirect("teacher:dashboard")


class CreateCodingQuestionView(SchoolScopedMixin, View):
    """Simple teacher-facing form to add a new Coding Question + sample/hidden TestCases."""

    def get(self, request):
        courses = Course.objects.filter(is_published=True).prefetch_related("modules").order_by("grade", "title")
        return render(
            request,
            "teacher/question_form.html",
            {"courses": courses},
        )

    def post(self, request):
        course = get_object_or_404(Course, pk=request.POST.get("course_id"))
        module_title = (request.POST.get("module_title") or "").strip() or "Custom Practice Questions"
        module, _ = Module.objects.get_or_create(
            course=course,
            title=module_title,
            defaults={"order": course.modules.count() + 1},
        )

        title = (request.POST.get("title") or "").strip() or "New Coding Problem"
        statement_md = (request.POST.get("statement_md") or "").strip()
        starter_code = request.POST.get("starter_code") or ""
        setup_sql = request.POST.get("setup_sql") or ""
        editorial_code = request.POST.get("editorial_code") or ""
        solution_video_url = (request.POST.get("solution_video_url") or "").strip()

        unit = LessonUnit.objects.create(
            module=module,
            title=title,
            stage=LessonUnit.Stage.DESIGN,
            question_type=LessonUnit.QuestionType.CODING,
            order=module.units.count() + 1,
        )
        problem = Problem.objects.create(
            lesson_unit=unit,
            statement_md=statement_md,
            starter_code=starter_code,
            setup_sql=setup_sql,
            editorial_code=editorial_code,
            solution_video_url=solution_video_url,
        )

        sample_out = (request.POST.get("sample_output") or "").strip()
        if sample_out:
            TestCase.objects.create(
                problem=problem,
                input_data=request.POST.get("sample_input") or "",
                expected_output=sample_out,
                is_sample=True,
                order=1,
            )

        hidden_out = (request.POST.get("hidden_output") or "").strip()
        if hidden_out:
            TestCase.objects.create(
                problem=problem,
                input_data=request.POST.get("hidden_input") or "",
                expected_output=hidden_out,
                is_sample=False,
                order=2,
            )

        # Ensure classrooms of this school/grade also have this course attached
        if request.user.school_id:
            for cls in Classroom.objects.filter(school_id=request.user.school_id, grade=course.grade):
                cls.courses.add(course)

        return redirect("teacher:question_list")


def _resolve_video_embed(url: str) -> tuple[str, str]:
    """Convert a YouTube/Vimeo/MP4 URL into a safe embed type and URL for teachers."""
    raw = (url or "").strip()
    if not raw:
        return ("none", "")
    lower = raw.lower()
    if "youtube.com/watch" in lower and "v=" in raw:
        vid = raw.split("v=", 1)[1].split("&", 1)[0]
        return ("iframe", f"https://www.youtube.com/embed/{vid}")
    if "youtu.be/" in lower:
        vid = raw.split("youtu.be/", 1)[1].split("?", 1)[0].strip("/")
        return ("iframe", f"https://www.youtube.com/embed/{vid}")
    if "youtube.com/embed/" in lower:
        return ("iframe", raw)
    if "vimeo.com/" in lower and "player.vimeo.com" not in lower:
        vid = raw.rstrip("/").rsplit("/", 1)[-1]
        if vid.isdigit():
            return ("iframe", f"https://player.vimeo.com/video/{vid}")
    if any(lower.split("?")[0].endswith(ext) for ext in (".mp4", ".webm", ".ogg")):
        return ("video", raw)
    return ("link", raw)


class TeacherQuestionListView(RoleRequiredMixin, View):
    """Table view of all questions in the curriculum DB with teacher-only solution access."""

    allowed_roles = ("SCHOOL_ADMIN", "TEACHER")

    def get(self, request):
        grade_filter = (request.GET.get("grade") or "").strip()
        lang_filter = (request.GET.get("language") or "").strip()
        type_filter = (request.GET.get("question_type") or "").strip()
        q = (request.GET.get("q") or "").strip()

        units = (
            LessonUnit.objects.exclude(question_type=LessonUnit.QuestionType.CONCEPT)
            .select_related("module", "module__course", "problem")
            .prefetch_related("problem__test_cases", "analyse_questions")
            .order_by("module__course__grade", "module__order", "order")
        )
        if grade_filter.isdigit():
            units = units.filter(module__course__grade=int(grade_filter))
        if lang_filter:
            units = units.filter(module__course__language=lang_filter)
        if type_filter:
            units = units.filter(question_type=type_filter)
        if q:
            units = units.filter(
                Q(title__icontains=q)
                | Q(module__title__icontains=q)
                | Q(module__course__title__icontains=q)
                | Q(module__course__subject_code__icontains=q)
            )

        question_types = [
            (val, label)
            for val, label in LessonUnit.QuestionType.choices
            if val != LessonUnit.QuestionType.CONCEPT
        ]

        return render(
            request,
            "teacher/question_list.html",
            {
                "units": units,
                "grade_filter": grade_filter,
                "lang_filter": lang_filter,
                "type_filter": type_filter,
                "q": q,
                "grades": list(range(6, 13)),
                "languages": Course.Language.choices,
                "question_types": question_types,
            },
        )


class TeacherSolutionDetailView(RoleRequiredMixin, View):
    """Teacher-only view displaying solution explanation video, editorial code, and all test cases."""

    allowed_roles = ("SCHOOL_ADMIN", "TEACHER")

    def get(self, request, problem_id: int):
        problem = get_object_or_404(
            Problem.objects.select_related("lesson_unit__module__course").prefetch_related("test_cases"),
            pk=problem_id,
        )
        embed_kind, embed_url = _resolve_video_embed(problem.solution_video_url)
        return render(
            request,
            "teacher/question_solution.html",
            {
                "problem": problem,
                "unit": problem.lesson_unit,
                "statement_html": render_markdown_safe(problem.statement_md),
                "embed_kind": embed_kind,
                "embed_url": embed_url,
                "test_cases": problem.test_cases.order_by("order"),
            },
        )

    def post(self, request, problem_id: int):
        problem = get_object_or_404(Problem, pk=problem_id)
        problem.solution_video_url = (request.POST.get("solution_video_url") or "").strip()
        if "editorial_code" in request.POST:
            problem.editorial_code = request.POST.get("editorial_code") or ""
        problem.save(update_fields=["solution_video_url", "editorial_code"])
        return redirect("teacher:question_solution", problem_id=problem.id)


class ExportLabTestXlsxView(SchoolScopedMixin, View):
    def get(self, request, test_id: int):
        lab_test = get_object_or_404(LabTest.objects.select_related("classroom__school"), pk=test_id)
        self.assert_same_school(lab_test.classroom.school_id)

        enrollments = (
            StudentEnrollment.objects.filter(classroom=lab_test.classroom)
            .select_related("student")
            .order_by("roll_number", "seat_code")
        )
        attempts_by_student = {
            a.student_id: a for a in LabTestAttempt.objects.filter(lab_test=lab_test)
        }
        max_possible = sum(tp.max_marks for tp in lab_test.test_problems.all())

        wb = Workbook()
        ws = wb.active
        ws.title = "Lab Test Marksheet"
        ws.append(
            [
                "Seat Code",
                "Student Name",
                "Roll Number",
                "Classroom",
                "Score",
                "Max Marks",
                "Tab Switches",
                "Status",
                "Submitted At",
            ]
        )

        for enr in enrollments:
            att = attempts_by_student.get(enr.student_id)
            full_name = enr.student.get_full_name() or enr.student.username
            if att:
                status = "Finalized" if att.is_finalized else "In Progress"
                ws.append(
                    [
                        enr.seat_code,
                        full_name,
                        enr.roll_number or "",
                        str(lab_test.classroom),
                        att.total_score,
                        max_possible,
                        att.tab_switch_count,
                        status,
                        att.submitted_at.strftime("%Y-%m-%d %H:%M") if att.submitted_at else "",
                    ]
                )
            else:
                ws.append(
                    [
                        enr.seat_code,
                        full_name,
                        enr.roll_number or "",
                        str(lab_test.classroom),
                        0,
                        max_possible,
                        0,
                        "Not Started",
                        "",
                    ]
                )

        response = HttpResponse(
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        response["Content-Disposition"] = f'attachment; filename="lab_test_{lab_test.id}_marksheet.xlsx"'
        wb.save(response)
        return response


class ExportMasterCurriculumXlsxView(RoleRequiredMixin, View):
    """Download the CBSE 2026-27 Master Curriculum workbook (.xlsx) from Teacher Dashboard."""

    allowed_roles = ("SCHOOL_ADMIN", "TEACHER")

    def get(self, request):
        wb = build_master_curriculum_workbook()
        response = HttpResponse(
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        response["Content-Disposition"] = 'attachment; filename="CBSE_2026_27_Master_Curriculum.xlsx"'
        wb.save(response)
        return response
