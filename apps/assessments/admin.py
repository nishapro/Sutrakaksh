"""Admin registration for assessments app."""
from django.contrib import admin

from .models import LabTest, LabTestAttempt, LabTestProblem


class LabTestProblemInline(admin.TabularInline):
    model = LabTestProblem
    extra = 1


@admin.register(LabTest)
class LabTestAdmin(admin.ModelAdmin):
    list_display = ("title", "classroom", "starts_at", "ends_at", "duration_mins", "lock_copy_paste")
    list_filter = ("classroom__school", "classroom__grade")
    inlines = [LabTestProblemInline]


@admin.register(LabTestAttempt)
class LabTestAttemptAdmin(admin.ModelAdmin):
    list_display = ("lab_test", "student", "total_score", "tab_switch_count", "is_finalized")
    list_filter = ("is_finalized", "lab_test")
