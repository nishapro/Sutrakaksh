"""Services for real student registration and bulk seat-code provisioning with capacity checks."""
from __future__ import annotations

import secrets
from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Classroom, StudentEnrollment


@dataclass(frozen=True)
class ProvisionedSeat:
    seat_code: str
    roll_number: int
    password: str


def _generate_pin(length: int = 6) -> str:
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def _next_available_seat_code(classroom: Classroom, start_roll: int | None = None) -> tuple[str, int]:
    User = get_user_model()
    existing_rolls = set(
        StudentEnrollment.objects.filter(classroom=classroom)
        .exclude(roll_number__isnull=True)
        .values_list("roll_number", flat=True)
    )
    roll = start_roll or (max(existing_rolls, default=0) + 1)
    prefix = f"{classroom.school.code.upper()}-{classroom.grade}{classroom.section.upper()}"
    while True:
        seat_code = f"{prefix}-{roll:02d}"
        if (
            not StudentEnrollment.objects.filter(seat_code=seat_code).exists()
            and not User.objects.filter(username=seat_code).exists()
        ):
            return seat_code, roll
        roll += 1


def _assert_enrollment_capacity(classroom: Classroom, seats_requested: int = 1) -> None:
    school = classroom.school
    if not school.has_active_access:
        raise ValidationError(
            f"School '{school.name}' does not have active access. Please contact your school administrator."
        )

    current_class_count = StudentEnrollment.objects.filter(classroom=classroom).count()
    class_limit = classroom.effective_max_students
    if current_class_count + seats_requested > class_limit:
        remaining = max(0, class_limit - current_class_count)
        raise ValidationError(
            f"Class {classroom.grade}{classroom.section} has reached its {class_limit}-student capacity "
            f"({remaining} seat(s) remaining). Ask your teacher/admin to increase class capacity."
        )

    if school.max_students is not None:
        current_school_count = StudentEnrollment.objects.filter(classroom__school=school).count()
        if current_school_count + seats_requested > school.max_students:
            raise ValidationError(
                f"School '{school.name}' has reached its total limit of {school.max_students} students."
            )


@transaction.atomic
def register_real_student(
    *,
    classroom: Classroom,
    username: str,
    email: str,
    password: str,
    first_name: str,
    last_name: str = "",
    roll_number: int | None = None,
):
    """
    Register a real student User and enroll them into `classroom`, enforcing school access
    and per-class student capacity (50 by default, configurable per class/school).
    """
    locked_classroom = Classroom.objects.select_for_update().select_related("school").get(pk=classroom.pk)
    _assert_enrollment_capacity(locked_classroom, seats_requested=1)

    User = get_user_model()
    user = User.objects.create_user(
        username=username,
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        role=User.Role.STUDENT,
        school=locked_classroom.school,
    )
    seat_code, assigned_roll = _next_available_seat_code(locked_classroom, start_roll=roll_number)
    enrollment = StudentEnrollment.objects.create(
        classroom=locked_classroom,
        student=user,
        seat_code=seat_code,
        roll_number=roll_number or assigned_roll,
    )
    return user, enrollment


@transaction.atomic
def bulk_provision_seat_codes(
    classroom: Classroom,
    count: int,
    start_roll: int | None = None,
) -> list[ProvisionedSeat]:
    """
    Create `count` pseudonymous student accounts and enrollments for `classroom`,
    respecting school active access and classroom capacity.
    """
    if count < 1 or count > 200:
        raise ValueError("Count must be between 1 and 200.")

    locked_classroom = Classroom.objects.select_for_update().select_related("school").get(pk=classroom.pk)
    _assert_enrollment_capacity(locked_classroom, seats_requested=count)

    User = get_user_model()
    created: list[ProvisionedSeat] = []
    next_roll = start_roll

    while len(created) < count:
        seat_code, roll = _next_available_seat_code(locked_classroom, start_roll=next_roll)
        raw_password = _generate_pin()
        user = User.objects.create_user(
            username=seat_code,
            password=raw_password,
            role=User.Role.STUDENT,
            school=locked_classroom.school,
        )
        StudentEnrollment.objects.create(
            classroom=locked_classroom,
            student=user,
            seat_code=seat_code,
            roll_number=roll,
        )
        created.append(ProvisionedSeat(seat_code=seat_code, roll_number=roll, password=raw_password))
        next_roll = roll + 1

    return created
