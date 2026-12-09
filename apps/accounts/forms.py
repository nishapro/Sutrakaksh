"""Forms for real student registration with separate Class and Section selection."""
from __future__ import annotations

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from apps.schools.models import Classroom, School


class StudentRegistrationForm(forms.Form):
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField()
    username = forms.SlugField(
        max_length=150,
        help_text="Letters, numbers, underscores, or hyphens.",
    )
    school_code = forms.SlugField(
        max_length=50,
        help_text="Ask your teacher for your school code (e.g. dps).",
    )
    grade = forms.IntegerField(min_value=6, max_value=12)
    section = forms.CharField(max_length=10, required=False)
    roll_number = forms.IntegerField(min_value=1, max_value=500, required=False)
    password = forms.CharField(widget=forms.PasswordInput)
    confirm_password = forms.CharField(widget=forms.PasswordInput)

    def clean_username(self) -> str:
        username = self.cleaned_data["username"].strip()
        User = get_user_model()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean_email(self) -> str:
        email = self.cleaned_data["email"].strip().lower()
        User = get_user_model()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get("password")
        confirm = cleaned.get("confirm_password")
        if password and confirm and password != confirm:
            self.add_error("confirm_password", "Passwords do not match.")
        elif password:
            try:
                validate_password(password)
            except forms.ValidationError as exc:
                self.add_error("password", exc)

        school_code = (cleaned.get("school_code") or "").strip().lower()
        grade = cleaned.get("grade")
        section = (cleaned.get("section") or "").strip().upper()

        if school_code:
            school = School.objects.filter(code__iexact=school_code).first()
            if not school:
                self.add_error("school_code", f"No school found with code '{school_code}'.")
                return cleaned
            if not school.has_active_access:
                self.add_error(
                    "school_code",
                    f"School '{school.name}' does not have active access right now.",
                )
                return cleaned
            cleaned["school"] = school

            if grade:
                grade_classrooms = list(
                    Classroom.objects.filter(school=school, grade=grade).order_by("section")
                )
                if not grade_classrooms:
                    self.add_error("grade", "This class is not configured for this school yet.")
                elif section:
                    classroom = next(
                        (c for c in grade_classrooms if c.section.upper() == section),
                        None,
                    )
                    if not classroom:
                        self.add_error("section", "Please select a valid Section for this class.")
                    else:
                        cleaned["classroom"] = classroom
                else:
                    sectionless = next((c for c in grade_classrooms if not c.section), None)
                    if sectionless:
                        cleaned["classroom"] = sectionless
                    elif len(grade_classrooms) == 1:
                        cleaned["classroom"] = grade_classrooms[0]
                    else:
                        self.add_error("section", "Please select your Section for this class.")

        return cleaned
