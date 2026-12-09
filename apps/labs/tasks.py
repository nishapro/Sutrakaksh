"""Async evaluation tasks executed by django-q2 (or synchronously in Q_SYNC mode)."""
from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings
from django.db import transaction

from apps.assessments.models import LabTestAttempt, LabTestProblem
from apps.labs.models import Submission, TestCaseResult, UnitProgress
from services.judge0_client import TestCaseSpec, get_runner_backend
from services.mongo_evaluator import MongoEvaluator
from services.sql_evaluator import SQLEvaluator
from services.web_evaluator import WebEvaluator


@dataclass(frozen=True)
class _CaseOutcome:
    test_case: object
    passed: bool
    actual_output: str
    status_desc: str
    exec_time_ms: int | None
    error_text: str
    error_status: str | None


def _recompute_lab_test_score(submission: Submission) -> None:
    """Update the student's best score on a LabTestAttempt after grading."""
    if not submission.lab_test_id:
        return
    attempt = LabTestAttempt.objects.filter(
        lab_test_id=submission.lab_test_id,
        student_id=submission.student_id,
    ).first()
    if not attempt:
        return

    test_problems = LabTestProblem.objects.filter(lab_test_id=submission.lab_test_id)
    total = 0.0
    for tp in test_problems:
        best_pct = (
            Submission.objects.filter(
                lab_test_id=submission.lab_test_id,
                student_id=submission.student_id,
                problem_id=tp.problem_id,
            )
            .order_by("-score")
            .values_list("score", flat=True)
            .first()
            or 0.0
        )
        total += (best_pct / 100.0) * tp.max_marks

    attempt.total_score = round(total, 2)
    attempt.save(update_fields=["total_score"])


def _update_unit_progress(submission: Submission, score: float, is_passed: bool) -> None:
    progress, _ = UnitProgress.objects.get_or_create(
        student=submission.student,
        lesson_unit=submission.problem.lesson_unit,
    )
    progress.attempts += 1
    progress.best_score = max(progress.best_score, score)
    if is_passed:
        progress.is_completed = True
    progress.save()


def _persist_evaluation_results(submission: Submission, outcomes: list[_CaseOutcome]) -> None:
    total_weight = sum(o.test_case.marks_weight for o in outcomes) or len(outcomes)
    earned_weight = sum(o.test_case.marks_weight for o in outcomes if o.passed)
    passed_cases = sum(1 for o in outcomes if o.passed)
    max_time_ms = max((o.exec_time_ms for o in outcomes if o.exec_time_ms), default=0)
    first_error = next((o.error_text for o in outcomes if not o.passed and o.error_text), "")
    terminal_error_status = next(
        (o.error_status for o in outcomes if o.error_status in {"COMPILE_ERROR", "RUNTIME_ERROR", "TLE"}),
        None,
    )

    with transaction.atomic():
        TestCaseResult.objects.filter(submission=submission).delete()
        TestCaseResult.objects.bulk_create(
            [
                TestCaseResult(
                    submission=submission,
                    test_case=o.test_case,
                    passed=o.passed,
                    actual_output=o.actual_output[:2000],
                    status_desc=o.status_desc[:100],
                    exec_time_ms=o.exec_time_ms,
                )
                for o in outcomes
            ]
        )

        score = round((earned_weight / total_weight) * 100.0, 2)
        if passed_cases == len(outcomes):
            final_status = Submission.Status.PASSED
        elif passed_cases > 0:
            final_status = Submission.Status.PARTIAL
        elif terminal_error_status:
            final_status = terminal_error_status
        else:
            final_status = Submission.Status.FAILED

        submission.status = final_status
        submission.passed_cases = passed_cases
        submission.total_cases = len(outcomes)
        submission.score = score
        submission.exec_time_ms = max_time_ms or None
        submission.error_message = first_error[:2000]
        submission.save()

        _update_unit_progress(submission, score, final_status == Submission.Status.PASSED)
        _recompute_lab_test_score(submission)


def evaluate_submission(submission_id: int) -> None:
    """Evaluate a pending Submission against all TestCases for its Problem."""
    submission = (
        Submission.objects.select_related(
            "problem",
            "problem__lesson_unit",
            "problem__lesson_unit__module__course",
        )
        .filter(pk=submission_id)
        .first()
    )
    if not submission:
        return

    submission.status = Submission.Status.RUNNING
    submission.save(update_fields=["status"])

    problem = submission.problem
    test_cases = list(problem.test_cases.order_by("order"))
    if not test_cases:
        submission.status = Submission.Status.FAILED
        submission.error_message = "No test cases configured for this problem."
        submission.save(update_fields=["status", "error_message"])
        return

    lang = submission.language
    if lang == "sql":
        evaluator = SQLEvaluator(timeout_ms=min(problem.time_limit_ms, 1000))
        outcomes = [
            _CaseOutcome(
                test_case=tc,
                passed=res.passed,
                actual_output=res.formatted_output,
                status_desc=res.status,
                exec_time_ms=res.exec_time_ms,
                error_text=res.error_message,
                error_status=res.status if not res.passed else None,
            )
            for tc in test_cases
            for res in [
                evaluator.evaluate(
                    setup_sql="\n".join(p for p in [problem.setup_sql, tc.input_data] if p.strip()),
                    student_sql=submission.code,
                    expected_output_json=tc.expected_output,
                )
            ]
        ]
    elif lang == "mongodb":
        evaluator = MongoEvaluator()
        outcomes = [
            _CaseOutcome(
                test_case=tc,
                passed=res.passed,
                actual_output=res.formatted_output,
                status_desc=res.status,
                exec_time_ms=None,
                error_text=res.error_message,
                error_status=res.status if not res.passed else None,
            )
            for tc in test_cases
            for res in [
                evaluator.evaluate(
                    setup_json=tc.input_data or problem.setup_sql,
                    student_query=submission.code,
                    expected_output_json=tc.expected_output,
                )
            ]
        ]
    elif lang in {"html", "css"}:
        evaluator = WebEvaluator()
        outcomes = [
            _CaseOutcome(
                test_case=tc,
                passed=res.passed,
                actual_output=res.actual_summary,
                status_desc=res.status,
                exec_time_ms=None,
                error_text=res.error_message,
                error_status=res.status if not res.passed else None,
            )
            for tc in test_cases
            for res in [
                evaluator.evaluate(
                    student_code=submission.code,
                    expected_spec_json=tc.expected_output,
                    language=lang,
                    companion_code=tc.input_data or problem.setup_sql,
                )
            ]
        ]
    else:
        backend = get_runner_backend(
            backend_name=getattr(settings, "RUNNER_BACKEND", "local"),
            judge0_url=getattr(settings, "JUDGE0_URL", ""),
            judge0_api_key=getattr(settings, "JUDGE0_API_KEY", ""),
        )
        specs = [
            TestCaseSpec(
                case_id=tc.id,
                stdin=tc.input_data,
                expected_output=tc.expected_output,
                time_limit_ms=problem.time_limit_ms,
                memory_limit_kb=problem.memory_limit_kb,
            )
            for tc in test_cases
        ]
        result_by_id = {r.case_id: r for r in backend.evaluate_batch(submission.code, specs, language=lang)}
        outcomes = [
            _CaseOutcome(
                test_case=tc,
                passed=res.passed,
                actual_output=res.stdout,
                status_desc=res.status_desc,
                exec_time_ms=res.exec_time_ms,
                error_text=res.stderr,
                error_status=res.status if not res.passed else None,
            )
            for tc in test_cases
            for res in [result_by_id[tc.id]]
        ]

    _persist_evaluation_results(submission, outcomes)
