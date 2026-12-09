"""Admin registration for User."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "role", "school", "is_active", "is_staff")
    list_filter = ("role", "school", "is_active")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("SutraKaksh Role & School", {"fields": ("role", "school")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("SutraKaksh Role & School", {"fields": ("role", "school")}),
    )
