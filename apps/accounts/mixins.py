"""Role and multi-tenant school-scoping mixins for views."""
from __future__ import annotations

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet


class RoleRequiredMixin(LoginRequiredMixin):
    """Restrict view access to users holding one of `allowed_roles`."""

    allowed_roles: tuple[str, ...] = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.user.is_superadmin:
            return super().dispatch(request, *args, **kwargs)
        if self.allowed_roles and request.user.role not in self.allowed_roles:
            raise PermissionDenied("You do not have permission to access this resource.")
        return super().dispatch(request, *args, **kwargs)


class SchoolScopedMixin(RoleRequiredMixin):
    """
    Enforces strict school-level tenant isolation on queries and object lookups.

    Teachers and School Admins can only access records belonging to `request.user.school`.
    """

    allowed_roles = ("SCHOOL_ADMIN", "TEACHER")
    school_lookup = "school"

    def scope_queryset(self, queryset: QuerySet) -> QuerySet:
        user = self.request.user
        if user.is_superadmin:
            return queryset
        if not user.school_id:
            return queryset.none()
        return queryset.filter(**{self.school_lookup: user.school})

    def assert_same_school(self, school_id: int | None) -> None:
        user = self.request.user
        if user.is_superadmin:
            return
        if not user.school_id or user.school_id != school_id:
            raise PermissionDenied("Cross-school access is not permitted.")
