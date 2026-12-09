"""Timed school lab tests and attempt proctoring models."""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class LabTest(models.Model):
    classroom = models.ForeignKey(
        "schools.Classroom",
        on_delete=models.CASCADE,
        related_name="lab_tests",
    )
    title = models.CharField(max_length=200)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    duration_mins = models.PositiveIntegerField(default=40)
    problems = models.ManyToManyField(
        "curriculum.Problem",
        through="LabTestProblem",
        related_name="lab_tests",
    )
    lock_copy_paste = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="created_lab_tests",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-starts_at"]

    @property
    def is_live(self) -> bool:
        now = timezone.now()
        return self.starts_at <= now <= self.ends_at

    def __str__(self) -> str:
        return f"{self.title} ({self.classroom})"


class LabTestProblem(models.Model):
    lab_test = models.ForeignKey(LabTest, on_delete=models.CASCADE, related_name="test_problems")
    problem = models.ForeignKey("curriculum.Problem", on_delete=models.CASCADE)
    max_marks = models.PositiveIntegerField(default=10)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ("lab_test", "problem")
        ordering = ["order"]

    def __str__(self) -> str:
        return f"{self.lab_test.title} · Q{self.order}"


class LabTestAttempt(models.Model):
    lab_test = models.ForeignKey(LabTest, on_delete=models.CASCADE, related_name="attempts")
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="lab_test_attempts",
    )
    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    tab_switch_count = models.PositiveIntegerField(default=0)
    total_score = models.FloatField(default=0.0)
    is_finalized = models.BooleanField(default=False)

    class Meta:
        unique_together = ("lab_test", "student")

    @property
    def deadline(self):
        return min(
            self.started_at + timedelta(minutes=self.lab_test.duration_mins),
            self.lab_test.ends_at,
        )

    @property
    def is_expired(self) -> bool:
        return timezone.now() > self.deadline

    def __str__(self) -> str:
        return f"{self.student.username} · {self.lab_test.title} ({self.total_score:.1f})"
