"""Admin registration for labs app."""
from django.contrib import admin

from .models import BrainstormResponse, Submission, TestCaseResult, UnitProgress


class TestCaseResultInline(admin.TabularInline):
    model = TestCaseResult
    extra = 0
    readonly_fields = ("test_case", "passed", "status_desc", "exec_time_ms")


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("id", "student", "problem", "language", "status", "score", "created_at")
    list_filter = ("status", "language")
    search_fields = ("student__username", "problem__lesson_unit__title")
    inlines = [TestCaseResultInline]


@admin.register(BrainstormResponse)
class BrainstormResponseAdmin(admin.ModelAdmin):
    list_display = ("id", "student", "question", "score", "created_at")
    search_fields = ("student__username", "response_text")


@admin.register(UnitProgress)
class UnitProgressAdmin(admin.ModelAdmin):
    list_display = ("student", "lesson_unit", "is_completed", "best_score", "attempts")
    list_filter = ("is_completed",)
