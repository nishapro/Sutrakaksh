"""Admin registration for schools app."""
from django.contrib import admin

from .models import Classroom, School, StudentEnrollment


class ClassroomInline(admin.TabularInline):
    model = Classroom
    extra = 0


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "board", "plan", "is_active", "default_class_capacity", "max_students", "active_until")
    list_filter = ("board", "plan", "is_active")
    search_fields = ("name", "code")
    inlines = [ClassroomInline]


@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ("school", "grade", "section", "academic_year", "max_students", "enrolled_count", "teacher")
    list_filter = ("school", "grade", "academic_year")
    filter_horizontal = ("courses",)

    @admin.display(description="Enrolled")
    def enrolled_count(self, obj: Classroom) -> int:
        return obj.enrollments.count()


@admin.register(StudentEnrollment)
class StudentEnrollmentAdmin(admin.ModelAdmin):
    list_display = ("seat_code", "student_full_name", "classroom", "roll_number", "student")
    list_filter = ("classroom__school", "classroom__grade")
    search_fields = ("seat_code", "student__username", "student__first_name", "student__last_name", "student__email")

    @admin.display(description="Name")
    def student_full_name(self, obj: StudentEnrollment) -> str:
        return obj.student.get_full_name() or "-"
