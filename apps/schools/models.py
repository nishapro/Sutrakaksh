"""Multi-tenant school, classroom, and student enrollment models."""
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class School(models.Model):
    class Board(models.TextChoices):
        CBSE = "CBSE", "CBSE"
        ICSE = "ICSE", "ICSE"
        STATE = "STATE", "State Board"

    class Plan(models.TextChoices):
        PILOT = "PILOT", "Pilot (Free)"
        STANDARD = "STANDARD", "Standard"
        PRO = "PRO", "Pro"

    name = models.CharField(max_length=200)
    code = models.SlugField(max_length=50, unique=True, help_text="Short unique code, e.g. dps-noida")
    board = models.CharField(max_length=20, choices=Board.choices, default=Board.CBSE)
    plan = models.CharField(max_length=20, choices=Plan.choices, default=Plan.PILOT)
    is_active = models.BooleanField(
        default=True,
        help_text="Enable or revoke access for this school.",
    )
    active_until = models.DateField(null=True, blank=True)
    default_class_capacity = models.PositiveIntegerField(
        default=50,
        help_text="Default student seats allowed per class once the school has access (at least 50 by default).",
    )
    max_students = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Optional total school-wide student cap; leave blank to govern capacity per class.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    @property
    def has_active_access(self) -> bool:
        if not self.is_active:
            return False
        if self.active_until and self.active_until < timezone.localdate():
            return False
        return True

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class Classroom(models.Model):
    class Grade(models.IntegerChoices):
        CLASS_6 = 6, "Class 6"
        CLASS_7 = 7, "Class 7"
        CLASS_8 = 8, "Class 8"
        CLASS_9 = 9, "Class 9"
        CLASS_10 = 10, "Class 10"
        CLASS_11 = 11, "Class 11"
        CLASS_12 = 12, "Class 12"

    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name="classrooms")
    grade = models.PositiveSmallIntegerField(choices=Grade.choices)
    section = models.CharField(max_length=10, blank=True, default="")
    academic_year = models.CharField(max_length=20, default="2026-27")
    max_students = models.PositiveIntegerField(
        default=50,
        help_text="Maximum students allowed in this class (defaults to 50; editable anytime).",
    )
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="teaching_classrooms",
    )
    courses = models.ManyToManyField(
        "curriculum.Course",
        blank=True,
        related_name="classrooms",
        help_text="Courses assigned to this classroom.",
    )

    class Meta:
        unique_together = ("school", "grade", "section", "academic_year")
        ordering = ["school", "grade", "section"]

    @property
    def effective_max_students(self) -> int:
        return max(self.max_students, self.school.default_class_capacity) if self.max_students == 50 and self.school.default_class_capacity > 50 else self.max_students

    @property
    def remaining_seats(self) -> int:
        return max(0, self.effective_max_students - self.enrollments.count())

    def __str__(self) -> str:
        return f"{self.school.code.upper()} · Class {self.grade}{self.section} ({self.academic_year})"


class StudentEnrollment(models.Model):
    """
    Links a student User (either real registered account or seat-code pilot account) to a Classroom.
    """

    classroom = models.ForeignKey(Classroom, on_delete=models.CASCADE, related_name="enrollments")
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="enrollments",
    )
    seat_code = models.CharField(max_length=40, unique=True, db_index=True)
    roll_number = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("classroom", "student")
        ordering = ["seat_code"]

    def __str__(self) -> str:
        return f"{self.seat_code} ({self.classroom})"
