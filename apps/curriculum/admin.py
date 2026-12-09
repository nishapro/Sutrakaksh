"""Django Admin CMS configuration for SutraKaksh CBSE 2026-27 curriculum."""
from django.contrib import admin

from .models import AnalyseQuestion, Course, LessonUnit, Module, Problem, TestCase


class ModuleInline(admin.TabularInline):
    model = Module
    extra = 1


class LessonUnitInline(admin.TabularInline):
    model = LessonUnit
    extra = 1


class AnalyseQuestionInline(admin.StackedInline):
    model = AnalyseQuestion
    extra = 1


class TestCaseInline(admin.TabularInline):
    model = TestCase
    extra = 2


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "board",
        "grade",
        "subject_area",
        "subject_code",
        "classification",
        "validation_status",
        "language",
        "is_published",
    )
    list_filter = ("board", "grade", "subject_area", "classification", "validation_status", "language", "is_published")
    search_fields = ("title", "subject_code", "description")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [ModuleInline]


@admin.register(Module)
class ModuleAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "topic_group", "classification", "validation_status", "order")
    list_filter = ("classification", "validation_status", "course__grade", "course")
    search_fields = ("title", "topic_group")
    inlines = [LessonUnitInline]


@admin.register(LessonUnit)
class LessonUnitAdmin(admin.ModelAdmin):
    list_display = ("title", "module", "stage", "question_type", "difficulty", "marks", "validation_status", "order")
    list_filter = ("stage", "question_type", "difficulty", "validation_status", "module__course__grade")
    search_fields = ("title", "content_md")
    inlines = [AnalyseQuestionInline]


@admin.register(Problem)
class ProblemAdmin(admin.ModelAdmin):
    list_display = ("lesson_unit", "marks", "time_limit_ms", "memory_limit_kb", "has_solution_video")
    search_fields = ("lesson_unit__title", "statement_md")
    inlines = [TestCaseInline]

    @admin.display(boolean=True, description="Teacher Video")
    def has_solution_video(self, obj: Problem) -> bool:
        return bool(obj.solution_video_url)


@admin.register(AnalyseQuestion)
class AnalyseQuestionAdmin(admin.ModelAdmin):
    list_display = ("external_id", "lesson_unit", "question_kind", "difficulty", "marks", "review_status", "order", "correct_option")
    list_filter = ("question_kind", "difficulty", "review_status", "lesson_unit__module__course__grade")
    search_fields = ("external_id", "prompt_md", "topic")
