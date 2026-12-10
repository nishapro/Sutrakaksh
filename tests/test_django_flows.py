"""Django integration tests for multi-tenancy, seat codes, all 4 question types, and dashboards."""
from __future__ import annotations

import json
from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.assessments.models import LabTest, LabTestAttempt, LabTestProblem
from apps.curriculum.cbse_2026_27 import seed_cbse_2026_27_curriculum
from apps.curriculum.models import (
    AnalyseQuestion,
    Classification,
    Course,
    LessonUnit,
    Module,
    Problem,
    TestCase as ProblemTestCase,
    ValidationStatus,
)
from apps.labs.models import BrainstormResponse, Submission, UnitProgress
from apps.labs.views import _sanitize_case_results
from apps.schools.models import Classroom, School, StudentEnrollment
from apps.schools.services import bulk_provision_seat_codes, register_real_student


@override_settings(Q_CLUSTER={"name": "test", "orm": "default", "sync": True}, RUNNER_BACKEND="local")
class SutraKakshFlowTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.school_a = School.objects.create(name="School A", code="scha")
        self.school_b = School.objects.create(name="School B", code="schb")

        self.teacher_a = User.objects.create_user(
            username="teacher_a", password="pw", role=User.Role.TEACHER, school=self.school_a
        )
        self.teacher_b = User.objects.create_user(
            username="teacher_b", password="pw", role=User.Role.TEACHER, school=self.school_b
        )

        self.cls_a = Classroom.objects.create(school=self.school_a, grade=9, section="A", teacher=self.teacher_a)
        self.cls_b = Classroom.objects.create(school=self.school_b, grade=9, section="A", teacher=self.teacher_b)

        self.seats_a = bulk_provision_seat_codes(self.cls_a, count=2)
        self.student_a = User.objects.get(username=self.seats_a[0].seat_code)

        self.course = Course.objects.create(title="Py 9", slug="py-9", grade=9, is_published=True)
        self.cls_a.courses.add(self.course)
        self.module = Module.objects.create(course=self.course, title="Mod 1", order=1)
        self.unit = LessonUnit.objects.create(
            module=self.module,
            title="Double It",
            stage=LessonUnit.Stage.DESIGN,
            question_type=LessonUnit.QuestionType.CODING,
            order=1,
        )
        self.problem = Problem.objects.create(lesson_unit=self.unit, statement_md="Print 2*n")
        ProblemTestCase.objects.create(problem=self.problem, input_data="3", expected_output="6", is_sample=True, order=1)
        ProblemTestCase.objects.create(problem=self.problem, input_data="99", expected_output="198", is_sample=False, order=2)

    def test_bulk_provision_seat_codes_zero_pii(self):
        self.assertEqual(len(self.seats_a), 2)
        self.assertEqual(self.seats_a[0].seat_code, "SCHA-9A-01")
        self.assertEqual(self.student_a.email, "")

    def test_cross_school_teacher_isolation(self):
        client = Client()
        client.force_login(self.teacher_b)
        resp = client.get(reverse("teacher:classroom_analytics", args=[self.cls_a.id]))
        self.assertEqual(resp.status_code, 403)

    def test_submit_evaluates_and_redacts_hidden_test_cases(self):
        client = Client()
        client.force_login(self.student_a)
        resp = client.post(
            reverse("labs:submit_code", args=[self.problem.id]),
            {"code": "n = int(input())\nprint(n * 2)"},
        )
        self.assertEqual(resp.status_code, 200)

        sub = Submission.objects.get(student=self.student_a, problem=self.problem)
        self.assertEqual(sub.status, Submission.Status.PASSED)
        self.assertEqual(sub.score, 100.0)

        progress = UnitProgress.objects.get(student=self.student_a, lesson_unit=self.unit)
        self.assertTrue(progress.is_completed)

        sanitized = _sanitize_case_results(sub)
        self.assertEqual(sanitized[0]["input_data"], "3")
        self.assertIsNone(sanitized[1]["input_data"])
        self.assertIsNone(sanitized[1]["expected_output"])
        self.assertIsNone(sanitized[1]["actual_output"])

    def test_flow_diagram_and_brainstorm_scoring_and_dashboard(self):
        flow_unit = LessonUnit.objects.create(
            module=self.module,
            title="Flow Trace",
            stage=LessonUnit.Stage.ANALYSE,
            question_type=LessonUnit.QuestionType.FLOW_DIAGRAM,
            order=2,
        )
        flow_q = AnalyseQuestion.objects.create(
            lesson_unit=flow_unit,
            question_kind=AnalyseQuestion.QuestionKind.FLOW_DIAGRAM,
            prompt_md="Trace flow",
            diagram_mermaid="flowchart TD\nA-->B",
            options=["1", "2"],
            correct_option=1,
            order=1,
        )
        brain_unit = LessonUnit.objects.create(
            module=self.module,
            title="Brainstorm",
            stage=LessonUnit.Stage.ANALYSE,
            question_type=LessonUnit.QuestionType.BRAINSTORMING,
            order=3,
        )
        brain_q = AnalyseQuestion.objects.create(
            lesson_unit=brain_unit,
            question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
            prompt_md="Why use binary search?",
            expected_keywords=["sorted", "half|log"],
            order=1,
        )

        client = Client()
        client.force_login(self.student_a)

        resp1 = client.post(reverse("curriculum:check_analyse", args=[flow_unit.id]), {f"q_{flow_q.id}": "1"})
        self.assertEqual(resp1.status_code, 200)
        self.assertTrue(UnitProgress.objects.get(student=self.student_a, lesson_unit=flow_unit).is_completed)

        resp2 = client.post(
            reverse("curriculum:check_analyse", args=[brain_unit.id]),
            {f"b_{brain_q.id}": "Binary search requires a sorted array and cuts the search space in half each step."},
        )
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(BrainstormResponse.objects.filter(student=self.student_a, question=brain_q).count(), 1)
        self.assertEqual(UnitProgress.objects.get(student=self.student_a, lesson_unit=brain_unit).best_score, 100.0)

        dash_resp = client.get(reverse("curriculum:student_dashboard"))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, "SCHA-9A-01")
        self.assertContains(dash_resp, "2 / 3")

    def test_lab_test_xlsx_export(self):
        now = timezone.now()
        test = LabTest.objects.create(
            classroom=self.cls_a,
            title="Unit Test",
            starts_at=now - timedelta(minutes=5),
            ends_at=now + timedelta(hours=1),
            duration_mins=40,
            created_by=self.teacher_a,
        )
        LabTestProblem.objects.create(lab_test=test, problem=self.problem, max_marks=10, order=1)
        LabTestAttempt.objects.create(lab_test=test, student=self.student_a, total_score=10.0, is_finalized=True)

        client = Client()
        client.force_login(self.teacher_a)
        resp = client.get(reverse("teacher:export_test_xlsx", args=[test.id]))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("spreadsheetml.sheet", resp["Content-Type"])

    def test_real_student_registration_and_class_capacity_of_50(self):
        # Default classroom capacity is 50
        self.assertEqual(self.cls_a.max_students, 50)
        client = Client()

        # Real user registers via /accounts/register/ using separate Class & Section
        resp = client.post(
            reverse("accounts:register"),
            {
                "first_name": "Ananya",
                "last_name": "Sharma",
                "email": "ananya@example.com",
                "username": "ananya_9a",
                "school_code": "scha",
                "grade": 9,
                "section": "A",
                "roll_number": 15,
                "password": "StrongPassword!123",
                "confirm_password": "StrongPassword!123",
            },
        )
        self.assertEqual(resp.status_code, 302)
        User = get_user_model()
        real_user = User.objects.get(username="ananya_9a")
        self.assertEqual(real_user.get_full_name(), "Ananya Sharma")
        self.assertTrue(StudentEnrollment.objects.filter(classroom=self.cls_a, student=real_user).exists())

        # Inactive school blocks registration (new anonymous client)
        self.school_b.is_active = False
        self.school_b.save(update_fields=["is_active"])
        inactive_resp = Client().post(
            reverse("accounts:register"),
            {
                "first_name": "Rohan",
                "email": "rohan@example.com",
                "username": "rohan_9a",
                "school_code": "schb",
                "grade": 9,
                "section": "A",
                "password": "StrongPassword!123",
                "confirm_password": "StrongPassword!123",
            },
        )
        self.assertEqual(inactive_resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="rohan_9a").exists())

        # Fill cls_a up to 50 students (already has 2 bulk + 1 real = 3 -> add 47)
        bulk_provision_seat_codes(self.cls_a, count=47)
        self.assertEqual(self.cls_a.enrollments.count(), 50)
        self.assertEqual(self.cls_a.remaining_seats, 0)

        # 51st student is blocked until teacher increases capacity
        full_resp = Client().post(
            reverse("accounts:register"),
            {
                "first_name": "Vikram",
                "email": "vikram@example.com",
                "username": "vikram_9a",
                "school_code": "scha",
                "grade": 9,
                "section": "A",
                "password": "StrongPassword!123",
                "confirm_password": "StrongPassword!123",
            },
        )
        self.assertEqual(full_resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="vikram_9a").exists())

        # Teacher increases capacity to 60, then 51st student succeeds
        teacher_client = Client()
        teacher_client.force_login(self.teacher_a)
        cap_resp = teacher_client.post(
            reverse("teacher:update_capacity", args=[self.cls_a.id]),
            {"max_students": 60},
        )
        self.assertEqual(cap_resp.status_code, 302)
        register_real_student(
            classroom=self.cls_a,
            username="vikram_9a",
            email="vikram@example.com",
            password="StrongPassword!123",
            first_name="Vikram",
        )
        self.assertEqual(self.cls_a.enrollments.count(), 51)

    def test_teacher_can_add_custom_coding_question(self):
        client = Client()
        client.force_login(self.teacher_a)
        resp = client.post(
            reverse("teacher:create_question"),
            {
                "course_id": self.course.id,
                "module_title": "Custom Module",
                "title": "Square Number",
                "statement_md": "Print n*n",
                "starter_code": "n = int(input())",
                "sample_input": "4",
                "sample_output": "16",
                "hidden_input": "5",
                "hidden_output": "25",
            },
        )
        self.assertEqual(resp.status_code, 302)
        created_prob = Problem.objects.get(lesson_unit__title="Square Number")
        self.assertEqual(created_prob.test_cases.count(), 2)

    def test_teacher_only_solution_video_blocked_for_students(self):
        self.problem.editorial_code = "print(int(input()) * 2)"
        self.problem.solution_video_url = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        self.problem.save()

        # Student must get 403 on teacher question bank & solution video pages
        stu_client = Client()
        stu_client.force_login(self.student_a)
        self.assertEqual(stu_client.get(reverse("teacher:question_list")).status_code, 403)
        self.assertEqual(
            stu_client.get(reverse("teacher:question_solution", args=[self.problem.id])).status_code,
            403,
        )
        # Student IDE page must NOT contain teacher video URL
        ws_resp = stu_client.get(reverse("curriculum:unit_detail", args=[self.unit.id]))
        self.assertEqual(ws_resp.status_code, 200)
        self.assertNotContains(ws_resp, "dQw4w9WgXcQ")

        # Teacher can view embedded video, editorial code, and hidden test cases
        t_client = Client()
        t_client.force_login(self.teacher_a)
        sol_resp = t_client.get(reverse("teacher:question_solution", args=[self.problem.id]))
        self.assertEqual(sol_resp.status_code, 200)
        self.assertContains(sol_resp, "https://www.youtube.com/embed/dQw4w9WgXcQ")
        self.assertContains(sol_resp, "print(int(input()) * 2)")
        self.assertContains(sol_resp, "198")  # Hidden test case visible to teacher

    def test_cbse_2026_27_curriculum_rules_and_workbook_export(self):
        seeded = seed_cbse_2026_27_curriculum()
        self.assertEqual(seeded["c6_ctai"].classification, Classification.OFFICIALLY_PRESCRIBED)
        self.assertEqual(seeded["c10_it"].validation_status, ValidationStatus.VALIDATED)
        self.assertEqual(seeded["c12_ai"].validation_status, ValidationStatus.VALIDATED)

        # Verify all 200 Class 6 CT&AI CSV questions imported with metadata
        imported_c6_qs = AnalyseQuestion.objects.filter(
            lesson_unit__module__course=seeded["c6_ctai"],
            external_id__startswith="CBSE26-27-06-",
        )
        self.assertEqual(imported_c6_qs.count(), 200)
        q_first = imported_c6_qs.get(external_id="CBSE26-27-06-001")
        self.assertEqual(q_first.options[q_first.correct_option], "15")
        q_tf = imported_c6_qs.get(external_id="CBSE26-27-06-105")
        self.assertEqual(q_tf.options, ["True", "False"])
        self.assertEqual(q_tf.question_kind, AnalyseQuestion.QuestionKind.TRUE_FALSE)

        # Verify CBSE Class 11-12 pathway exclusivity: cannot select both CS (083) and IP (065)
        with self.assertRaises(ValidationError):
            Course.validate_pathway_selection([seeded["c11_cs"], seeded["c11_ip"]])

        # Valid pathway: CS (083) + AI (843)
        Course.validate_pathway_selection([seeded["c11_cs"], seeded["c11_ai"]])

        # Teacher can download CBSE 2026-27 Master Curriculum .xlsx workbook
        t_client = Client()
        t_client.force_login(self.teacher_a)
        xlsx_resp = t_client.get(reverse("teacher:export_curriculum_xlsx"))
        self.assertEqual(xlsx_resp.status_code, 200)
        self.assertIn("spreadsheetml.sheet", xlsx_resp["Content-Type"])

    def test_public_landing_page_renders(self):
        resp = Client().get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "SutraKaksh")
        self.assertContains(resp, reverse("accounts:register"))
        self.assertContains(resp, reverse("explore_courses"))
        self.assertContains(resp, reverse("schools_page"))
        self.assertContains(resp, "CBSE 2026–27 Aligned")
        self.assertNotContains(resp, "2027–28")
        self.assertNotContains(resp, "2027-28")
        self.assertContains(resp, "Built for Indian Schools (Classes 6–12)")
        self.assertContains(resp, "Transform Your School's Computer Lab")
        self.assertContains(resp, "tel:+916200734054")
        self.assertContains(resp, "+91 62007 34054")

    def test_schools_legal_seo_and_unit_preview(self):
        self.problem.editorial_code = "SECRET_EDITORIAL_SOLUTION"
        self.problem.solution_video_url = "https://secret.example.com/teacher-only.mp4"
        self.problem.save()

        anon = Client()

        schools_resp = anon.get(reverse("schools_page"))
        self.assertEqual(schools_resp.status_code, 200)
        self.assertContains(schools_resp, "Book a Free School Demo")
        self.assertContains(schools_resp, "+91 62007 34054")

        self.assertEqual(anon.get(reverse("privacy_page")).status_code, 200)
        self.assertEqual(anon.get(reverse("terms_page")).status_code, 200)

        robots_resp = anon.get(reverse("robots_txt"))
        self.assertEqual(robots_resp.status_code, 200)
        self.assertContains(robots_resp, "Sitemap:")

        sitemap_resp = anon.get(reverse("sitemap_xml"))
        self.assertEqual(sitemap_resp.status_code, 200)
        self.assertContains(sitemap_resp, "/schools/")
        self.assertContains(sitemap_resp, "/cbse-class-9/")
        self.assertContains(sitemap_resp, reverse("explore_course_detail", args=[self.course.slug]))

        cls9_resp = anon.get(reverse("cbse_class_9"))
        self.assertEqual(cls9_resp.status_code, 200)
        self.assertContains(cls9_resp, "CBSE Class 9 Syllabus")
        self.assertContains(cls9_resp, "Py 9")

        subj_resp = anon.get(reverse("explore_courses"), {"subject_area": Course.SubjectArea.CS})
        self.assertEqual(subj_resp.status_code, 200)
        self.assertContains(subj_resp, "Py 9")
        self.assertNotContains(subj_resp, "Pending Validation")

        preview_resp = anon.get(reverse("explore_unit_preview", args=[self.course.slug, self.unit.id]))
        self.assertEqual(preview_resp.status_code, 200)
        self.assertContains(preview_resp, "Print 2*n")
        self.assertContains(preview_resp, "Expected Output:")
        self.assertNotContains(preview_resp, "SECRET_EDITORIAL_SOLUTION")
        self.assertNotContains(preview_resp, "teacher-only.mp4")
        self.assertNotContains(preview_resp, "198")

    def test_public_explore_courses_without_login(self):
        self.problem.editorial_code = "SECRET_EDITORIAL_SOLUTION"
        self.problem.solution_video_url = "https://secret.example.com/teacher-only.mp4"
        self.problem.save()
        draft = Course.objects.create(title="Draft Secret", slug="draft-secret", grade=9, is_published=False)

        anon = Client()
        list_resp = anon.get(reverse("explore_courses"))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, "Py 9")
        self.assertNotContains(list_resp, draft.title)

        filtered_resp = anon.get(reverse("explore_courses"), {"grade": "9"})
        self.assertEqual(filtered_resp.status_code, 200)
        self.assertContains(filtered_resp, "Py 9")

        detail_resp = anon.get(reverse("explore_course_detail", args=[self.course.slug]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "Mod 1")
        self.assertContains(detail_resp, "Double It")
        self.assertNotContains(detail_resp, "SECRET_EDITORIAL_SOLUTION")
        self.assertNotContains(detail_resp, "teacher-only.mp4")
        self.assertNotContains(detail_resp, "198")

        draft_resp = anon.get(reverse("explore_course_detail", args=[draft.slug]))
        self.assertEqual(draft_resp.status_code, 404)

        search_resp = anon.get(reverse("explore_courses"), {"q": "Double It"})
        self.assertEqual(search_resp.status_code, 200)
        self.assertContains(search_resp, "Py 9")

    def test_teacher_dashboard_class_section_and_search_filters(self):
        cls_9b = Classroom.objects.create(school=self.school_a, grade=9, section="B", teacher=self.teacher_a)
        cls_10b = Classroom.objects.create(school=self.school_a, grade=10, section="B", teacher=self.teacher_a)
        # Ensure school_b classroom never leaks into school_a teacher search
        cls_b_10b = Classroom.objects.create(school=self.school_b, grade=10, section="B", teacher=self.teacher_b)
        bulk_provision_seat_codes(cls_b_10b, count=1)

        t_client = Client()
        t_client.force_login(self.teacher_a)

        # 1) Filter by specific Class + Section
        sec_resp = t_client.get(reverse("teacher:dashboard"), {"grade": "9", "section": "B"})
        self.assertEqual(sec_resp.status_code, 200)
        self.assertContains(sec_resp, "Class 9B")
        self.assertNotContains(sec_resp, "Class 9A")
        self.assertNotContains(sec_resp, "Class 10B")

        # 2) Shorthand search '10B' matches Class 10B in teacher's school only
        shorthand_resp = t_client.get(reverse("teacher:dashboard"), {"q": "10B"})
        self.assertEqual(shorthand_resp.status_code, 200)
        self.assertContains(shorthand_resp, "Class 10B")
        self.assertNotContains(shorthand_resp, "Class 9A")
        self.assertNotContains(shorthand_resp, "School B")

        # 3) Student seat-code search surfaces Matching Students table
        stu_resp = t_client.get(reverse("teacher:dashboard"), {"q": "SCHA-9A-01"})
        self.assertEqual(stu_resp.status_code, 200)
        self.assertContains(stu_resp, "Matching Students")
        self.assertContains(stu_resp, "SCHA-9A-01")
        self.assertContains(stu_resp, "Class 9A")

        # 4) Classroom analytics student search filters student rows
        analytics_resp = t_client.get(
            reverse("teacher:classroom_analytics", args=[self.cls_a.id]),
            {"q": "SCHA-9A-02"},
        )
        self.assertEqual(analytics_resp.status_code, 200)
        self.assertContains(analytics_resp, "SCHA-9A-02")
        self.assertNotContains(analytics_resp, "SCHA-9A-01")

        # 5) Teacher question bank search by text and question_type
        q_resp = t_client.get(
            reverse("teacher:question_list"),
            {"q": "Double It", "question_type": LessonUnit.QuestionType.CODING},
        )
        self.assertEqual(q_resp.status_code, 200)
        self.assertContains(q_resp, "Double It")

    def test_optional_section_visibility_student_isolation_and_limit_redirect(self):
        # Single-section school does NOT show multi-section filter on Teacher Dashboard
        t_client = Client()
        t_client.force_login(self.teacher_a)
        single_sec_dash = t_client.get(reverse("teacher:dashboard"))
        self.assertEqual(single_sec_dash.status_code, 200)
        self.assertNotContains(single_sec_dash, "All Sections")

        # Teacher adds a Class 10 with NO section (optional section left blank)
        add_cls = t_client.post(reverse("teacher:create_classroom"), {"grade": 10, "section": ""})
        self.assertEqual(add_cls.status_code, 302)
        cls_10_nosec = Classroom.objects.get(school=self.school_a, grade=10)
        self.assertEqual(cls_10_nosec.section, "")

        # Registration section options for Class 10 shows single/no-section option without forcing multiple sections
        sec_opt = Client().get(reverse("accounts:section_options"), {"school_code": "scha", "grade": "10"})
        self.assertEqual(sec_opt.status_code, 200)
        self.assertContains(sec_opt, "No Section (Default)")

        # Student registers into Class 10 with empty section -> succeeds cleanly
        reg_resp = Client().post(
            reverse("accounts:register"),
            {
                "first_name": "Karan",
                "email": "karan@example.com",
                "username": "karan_10",
                "school_code": "scha",
                "grade": 10,
                "section": "",
                "password": "StrongPassword!123",
                "confirm_password": "StrongPassword!123",
            },
        )
        self.assertEqual(reg_resp.status_code, 302)
        self.assertTrue(StudentEnrollment.objects.filter(classroom=cls_10_nosec, student__username="karan_10").exists())

        # Once school registers a second section (9B), multi-section filter appears ONLY for Teacher
        t_client.post(reverse("teacher:create_classroom"), {"grade": 9, "section": "B"})
        multi_sec_dash = t_client.get(reverse("teacher:dashboard"))
        self.assertContains(multi_sec_dash, "All Sections")

        # Student only sees their own section info (no other sections & no Explore Syllabus nav)
        s_client = Client()
        s_client.force_login(self.student_a)
        s_courses = s_client.get(reverse("curriculum:course_list"))
        self.assertEqual(s_courses.status_code, 200)
        self.assertContains(s_courses, "Class 9A")
        self.assertNotContains(s_courses, "Class 9B")
        self.assertNotContains(s_courses, "Explore Syllabus")

        s_dash = s_client.get(reverse("curriculum:student_dashboard"))
        self.assertEqual(s_dash.status_code, 200)
        self.assertContains(s_dash, "Class 9A")
        self.assertNotContains(s_dash, "Class 9B")

        # Update Limit preserves active class/section filter and does not dump all classes
        upd_resp = t_client.post(
            reverse("teacher:update_capacity", args=[self.cls_a.id]),
            {
                "max_students": 65,
                "filter_grade": "9",
                "filter_section": "A",
                "filter_q": "",
            },
            follow=True,
        )
        self.assertEqual(upd_resp.status_code, 200)
        self.assertContains(upd_resp, "Updated Class 9A seat limit to 65 students.")
        self.assertContains(upd_resp, "Class 9A")
        self.assertNotContains(upd_resp, "Class 9B")
        self.assertNotContains(upd_resp, "Class 10 (")

    def test_seed_sutrakaksh_safe_defaults_and_demo_guard(self):
        User = get_user_model()
        out = StringIO()
        # Default run seeds curriculum only without creating weak demo users
        call_command("seed_sutrakaksh", stdout=out)
        self.assertIn("no user accounts created", out.getvalue())
        self.assertTrue(Course.objects.filter(grade=6).exists())
        self.assertFalse(User.objects.filter(username="admin").exists())
        self.assertFalse(User.objects.filter(username="teacher_dps").exists())

        # --with-demo-users is blocked when DEBUG=False
        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError):
                call_command("seed_sutrakaksh", with_demo_users=True, stdout=StringIO())

        # --with-demo-users works in DEBUG=True and generates non-hardcoded passwords
        demo_out = StringIO()
        with override_settings(DEBUG=True):
            call_command("seed_sutrakaksh", with_demo_users=True, stdout=demo_out)
        output_text = demo_out.getvalue()
        self.assertNotIn("admin1234", output_text)
        self.assertNotIn("teach1234", output_text)
        self.assertNotIn("pilot123", output_text)
        admin_u = User.objects.get(username="admin")
        self.assertFalse(admin_u.check_password("admin1234"))
        self.assertTrue(User.objects.filter(username="teacher_dps").exists())
        self.assertTrue(User.objects.filter(username="DPS-9A-01").exists())
