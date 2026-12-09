"""Submission, test-case result, brainstorming response, and unit progress models."""
from __future__ import annotations

from django.conf import settings
from django.db import models


class Submission(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        RUNNING = "RUNNING", "Running"
        PASSED = "PASSED", "Passed"
        PARTIAL = "PARTIAL", "Partial Pass"
        FAILED = "FAILED", "Wrong Answer"
        COMPILE_ERROR = "COMPILE_ERROR", "Syntax / Compile Error"
        RUNTIME_ERROR = "RUNTIME_ERROR", "Runtime Error"
        TLE = "TLE", "Time Limit Exceeded"

    TERMINAL_STATUSES = {
        Status.PASSED,
        Status.PARTIAL,
        Status.FAILED,
        Status.COMPILE_ERROR,
        Status.RUNTIME_ERROR,
        Status.TLE,
    }

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="submissions",
    )
    problem = models.ForeignKey(
        "curriculum.Problem",
        on_delete=models.CASCADE,
        related_name="submissions",
    )
    lab_test = models.ForeignKey(
        "assessments.LabTest",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="submissions",
    )
    code = models.TextField()
    language = models.CharField(max_length=20, default="python")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    passed_cases = models.PositiveIntegerField(default=0)
    total_cases = models.PositiveIntegerField(default=0)
    score = models.FloatField(default=0.0)
    exec_time_ms = models.PositiveIntegerField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["student", "problem", "-created_at"]),
        ]
        ordering = ["-created_at"]

    @property
    def is_terminal(self) -> bool:
        return self.status in self.TERMINAL_STATUSES

    def __str__(self) -> str:
        return f"Submission #{self.pk} by {self.student.username} [{self.status}]"


class TestCaseResult(models.Model):
    submission = models.ForeignKey(
        Submission,
        on_delete=models.CASCADE,
        related_name="case_results",
    )
    test_case = models.ForeignKey(
        "curriculum.TestCase",
        on_delete=models.CASCADE,
        related_name="results",
    )
    passed = models.BooleanField(default=False)
    actual_output = models.TextField(blank=True)
    status_desc = models.CharField(max_length=100, blank=True)
    exec_time_ms = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["test_case__order"]

    def __str__(self) -> str:
        return f"Result #{self.pk} ({'PASS' if self.passed else 'FAIL'})"


class BrainstormResponse(models.Model):
    """Stores student answers and concept-rubric scores for Brainstorming questions."""

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="brainstorm_responses",
    )
    question = models.ForeignKey(
        "curriculum.AnalyseQuestion",
        on_delete=models.CASCADE,
        related_name="brainstorm_responses",
    )
    response_text = models.TextField()
    matched_keywords = models.JSONField(default=list)
    score = models.FloatField(default=0.0)
    feedback = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Brainstorm #{self.pk} by {self.student.username} ({self.score:.0f}%)"


class UnitProgress(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="unit_progress",
    )
    lesson_unit = models.ForeignKey(
        "curriculum.LessonUnit",
        on_delete=models.CASCADE,
        related_name="progress_records",
    )
    is_completed = models.BooleanField(default=False)
    best_score = models.FloatField(default=0.0)
    attempts = models.PositiveIntegerField(default=0)
    last_activity_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("student", "lesson_unit")

    def __str__(self) -> str:
        return f"{self.student.username} · {self.lesson_unit.title} ({self.best_score:.0f}%)"
