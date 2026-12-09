"""Lab submission, HTMX status polling, and Socratic hint views."""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from django_q.tasks import async_task

from apps.assessments.models import LabTest, LabTestAttempt
from apps.curriculum.models import Problem
from apps.labs.models import Submission
from apps.schools.models import StudentEnrollment
from services.ai_hint import generate_socratic_hint


def _sanitize_case_results(submission: Submission) -> list[dict]:
    """
    Return test case results with hidden inputs/outputs strictly redacted.

    Security invariant: never expose `input_data`, `expected_output`, or `actual_output`
    for hidden test cases (`is_sample=False`).
    """
    rows = []
    for idx, res in enumerate(submission.case_results.select_related("test_case").order_by("test_case__order"), start=1):
        tc = res.test_case
        rows.append(
            {
                "index": idx,
                "is_sample": tc.is_sample,
                "passed": res.passed,
                "status_desc": res.status_desc,
                "exec_time_ms": res.exec_time_ms,
                "input_data": tc.input_data if tc.is_sample else None,
                "expected_output": tc.expected_output if tc.is_sample else None,
                "actual_output": res.actual_output if tc.is_sample else None,
            }
        )
    return rows


@login_required
@require_POST
def submit_code(request, problem_id: int):
    problem = get_object_or_404(
        Problem.objects.select_related("lesson_unit__module__course"),
        pk=problem_id,
    )
    code = request.POST.get("code", "")
    if not code.strip():
        return HttpResponseBadRequest("Cannot submit empty code.")

    # Duplicate-submission guard: block rapid re-submits while one is still PENDING/RUNNING
    recent_cutoff = timezone.now() - timedelta(seconds=3)
    if Submission.objects.filter(
        student=request.user,
        problem=problem,
        status__in=[Submission.Status.PENDING, Submission.Status.RUNNING],
        created_at__gte=recent_cutoff,
    ).exists():
        return HttpResponseBadRequest("Previous submission is still running. Please wait.")

    lab_test = None
    lab_test_id = request.POST.get("lab_test_id")
    if lab_test_id:
        lab_test = get_object_or_404(LabTest, pk=lab_test_id)
        if not StudentEnrollment.objects.filter(classroom=lab_test.classroom, student=request.user).exists():
            raise PermissionDenied("You are not enrolled in this classroom.")
        if not lab_test.is_live:
            return HttpResponseBadRequest("This lab test is not currently active.")
        attempt = LabTestAttempt.objects.filter(lab_test=lab_test, student=request.user).first()
        if not attempt or attempt.is_finalized or attempt.is_expired:
            return HttpResponseBadRequest("Your test attempt has expired or is already finalized.")

    submission = Submission.objects.create(
        student=request.user,
        problem=problem,
        lab_test=lab_test,
        code=code,
        language=problem.language,
        status=Submission.Status.PENDING,
        total_cases=problem.test_cases.count(),
    )
    async_task("apps.labs.tasks.evaluate_submission", submission.id)

    return render(
        request,
        "student/partials/submission_result.html",
        {
            "submission": submission,
            "case_results": [],
        },
    )


@login_required
@require_GET
def submission_status(request, submission_id: int):
    submission = get_object_or_404(
        Submission.objects.select_related("student", "problem"),
        pk=submission_id,
    )
    is_owner = submission.student_id == request.user.id
    same_school_educator = (
        request.user.is_educator
        and (request.user.is_superadmin or request.user.school_id == submission.student.school_id)
    )
    if not (is_owner or same_school_educator):
        raise PermissionDenied("Not authorized to view this submission.")

    return render(
        request,
        "student/partials/submission_result.html",
        {
            "submission": submission,
            "case_results": _sanitize_case_results(submission) if submission.is_terminal else [],
        },
    )


@login_required
@require_POST
def submission_hint(request, submission_id: int):
    submission = get_object_or_404(
        Submission.objects.select_related("problem"),
        pk=submission_id,
        student=request.user,
    )
    sample_fail = (
        submission.case_results.select_related("test_case")
        .filter(test_case__is_sample=True, passed=False)
        .first()
    )
    hint = generate_socratic_hint(
        problem_statement=submission.problem.statement_md,
        student_code=submission.code,
        error_message=submission.error_message,
        sample_expected=sample_fail.test_case.expected_output if sample_fail else "",
        sample_actual=sample_fail.actual_output if sample_fail else "",
        provider=getattr(settings, "AI_HINT_PROVIDER", ""),
        api_key=(
            getattr(settings, "OPENAI_API_KEY", "")
            or getattr(settings, "GEMINI_API_KEY", "")
        ),
    )
    return render(request, "student/partials/hint_box.html", {"hint": hint})
