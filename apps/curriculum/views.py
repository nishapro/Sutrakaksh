"""Student curriculum views: Course list, Student Dashboard, and Learn / Analyse / Design views."""
from __future__ import annotations

import bleach
import markdown
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Prefetch, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.assessments.models import LabTest
from apps.curriculum.models import AnalyseQuestion, Classification, Course, LessonUnit, Module
from apps.labs.models import BrainstormResponse, Submission, UnitProgress
from apps.schools.models import Classroom, StudentEnrollment
from services.brainstorm_evaluator import evaluate_brainstorm_response

ALLOWED_MD_TAGS = list(bleach.sanitizer.ALLOWED_TAGS) + [
    "p",
    "pre",
    "code",
    "h1",
    "h2",
    "h3",
    "h4",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
    "hr",
    "br",
]


def render_markdown_safe(md_text: str) -> str:
    html = markdown.markdown(md_text or "", extensions=["fenced_code", "tables"])
    return bleach.clean(html, tags=ALLOWED_MD_TAGS, strip=True)


def explore_courses(request, grade_override: int | None = None):
    """
    Public read-only catalog of all published Class 6-12 courses & question counts.

    Supports both query filtering (/explore/?grade=9&subject_area=AI) and dedicated
    class SEO routes (/cbse-class-6/ .. /cbse-class-12/) without exposing secrets.
    """
    grade_filter = str(grade_override) if grade_override is not None else (request.GET.get("grade") or "").strip()
    class_filter = (request.GET.get("classification") or "").strip()
    subject_filter = (request.GET.get("subject_area") or "").strip()
    q = (request.GET.get("q") or "").strip()

    qs = (
        Course.objects.filter(is_published=True)
        .prefetch_related("modules__units__analyse_questions")
        .order_by("grade", "order", "title")
    )
    if grade_filter.isdigit():
        qs = qs.filter(grade=int(grade_filter))
    if class_filter in {c[0] for c in Classification.choices}:
        qs = qs.filter(classification=class_filter)
    if subject_filter in {s[0] for s in Course.SubjectArea.choices}:
        qs = qs.filter(subject_area=subject_filter)
    if q:
        qs = qs.filter(
            Q(title__icontains=q)
            | Q(subject_code__icontains=q)
            | Q(description__icontains=q)
            | Q(modules__title__icontains=q)
            | Q(modules__units__title__icontains=q)
        ).distinct()

    courses_data = []
    for course in qs:
        modules = list(course.modules.all())
        units = [u for m in modules for u in m.units.all()]
        units_count = len(units)
        questions_count = sum(u.analyse_questions.count() for u in units) + sum(
            1 for u in units if u.question_type == LessonUnit.QuestionType.CODING
        )
        has_coding_labs = any(u.question_type == LessonUnit.QuestionType.CODING for u in units)
        first_unit = units[0] if units else None
        courses_data.append(
            {
                "course": course,
                "modules_count": len(modules),
                "units_count": units_count,
                "questions_count": questions_count,
                "has_coding_labs": has_coding_labs,
                "first_unit": first_unit,
            }
        )

    if grade_override is not None:
        seo_title = f"CBSE Class {grade_override} Computer Science, Coding & AI (2026–27) · SutraKaksh"
        seo_description = (
            f"Explore CBSE 2026–27 Class {grade_override} syllabus, chapters, practice questions, "
            "and practical coding labs on SutraKaksh."
        )
        canonical_path = f"/cbse-class-{grade_override}/"
    else:
        seo_title = "Explore CBSE 2026–27 Courses (Classes 6–12) · SutraKaksh"
        seo_description = (
            "Browse CBSE 2026–27 Computer Science, IT, AI, IP, Data Science, and CT&AI courses "
            "for Classes 6–12 on SutraKaksh."
        )
        canonical_path = "/explore/"

    return render(
        request,
        "curriculum/explore.html",
        {
            "courses_data": courses_data,
            "grade_filter": grade_filter,
            "grade_override": grade_override,
            "class_filter": class_filter,
            "subject_filter": subject_filter,
            "q": q,
            "grades": list(range(6, 13)),
            "classifications": Classification.choices,
            "subject_areas": Course.SubjectArea.choices,
            "seo_title": seo_title,
            "seo_description": seo_description,
            "canonical_path": canonical_path,
        },
    )


def explore_course_detail(request, slug: str):
    """Public read-only syllabus & unit breakdown for a single published course."""
    course = get_object_or_404(
        Course.objects.prefetch_related(
            Prefetch("modules", queryset=Module.objects.prefetch_related("units__analyse_questions").order_by("order"))
        ),
        slug=slug,
        is_published=True,
    )
    modules_data = []
    sample_coding_unit = None
    sample_lesson_unit = None
    for mod in course.modules.all():
        units = list(mod.units.all())
        for u in units:
            if not sample_coding_unit and u.question_type == LessonUnit.QuestionType.CODING:
                sample_coding_unit = u
            if not sample_lesson_unit and u.question_type != LessonUnit.QuestionType.CODING:
                sample_lesson_unit = u
        modules_data.append(
            {
                "module": mod,
                "units": units,
                "question_total": sum(u.analyse_questions.count() for u in units)
                + sum(1 for u in units if u.question_type == LessonUnit.QuestionType.CODING),
            }
        )

    return render(
        request,
        "curriculum/explore_detail.html",
        {
            "course": course,
            "modules_data": modules_data,
            "sample_coding_unit": sample_coding_unit,
            "sample_lesson_unit": sample_lesson_unit,
        },
    )


def explore_unit_preview(request, slug: str, unit_id: int):
    """
    Public read-only sample preview of a lesson or coding unit without requiring login.

    Strictly omits answer keys (correct_option, expected_keywords, editorial_code,
    solution_video_url) and hidden test cases (is_sample=False).
    """
    unit = get_object_or_404(
        LessonUnit.objects.select_related("module", "module__course"),
        pk=unit_id,
        module__course__slug=slug,
        module__course__is_published=True,
    )
    course = unit.module.course

    problem = getattr(unit, "problem", None) if unit.question_type == LessonUnit.QuestionType.CODING else None
    sample_cases = list(problem.test_cases.filter(is_sample=True).order_by("order")) if problem else []
    analyse_items = [
        {
            "prompt_html": render_markdown_safe(q.prompt_md),
            "diagram_mermaid": q.diagram_mermaid,
            "options": q.options,
            "difficulty": q.get_difficulty_display(),
            "marks": q.marks,
        }
        for q in unit.analyse_questions.order_by("order")[:3]
    ]

    return render(
        request,
        "curriculum/explore_unit_preview.html",
        {
            "course": course,
            "unit": unit,
            "content_html": render_markdown_safe(unit.content_md),
            "problem": problem,
            "statement_html": render_markdown_safe(problem.statement_md) if problem else "",
            "sample_cases": sample_cases,
            "analyse_items": analyse_items,
        },
    )


def _visible_courses_for_user(user):
    enrollments = list(
        StudentEnrollment.objects.select_related("classroom", "classroom__school")
        .filter(student=user)
    )
    classroom_ids = [e.classroom_id for e in enrollments]

    if classroom_ids:
        assigned_courses = Course.objects.filter(
            classrooms__id__in=classroom_ids,
            is_published=True,
        ).distinct()
        if assigned_courses.exists():
            return assigned_courses, enrollments, classroom_ids
        grades = [e.classroom.grade for e in enrollments]
        return Course.objects.filter(grade__in=grades, is_published=True), enrollments, classroom_ids

    if user.is_student:
        return Course.objects.none(), enrollments, classroom_ids
    return Course.objects.filter(is_published=True), enrollments, classroom_ids


@login_required
def course_list(request):
    user = request.user
    courses, enrollments, classroom_ids = _visible_courses_for_user(user)
    courses = courses.prefetch_related(
        Prefetch("modules", queryset=Module.objects.prefetch_related("units").order_by("order"))
    )

    progress_map = {
        p.lesson_unit_id: p
        for p in UnitProgress.objects.filter(student=user)
    }

    course_cards = []
    for course in courses:
        total_units = 0
        completed_units = 0
        modules_data = []
        for mod in course.modules.all():
            units = list(mod.units.all())
            mod_done = sum(1 for u in units if progress_map.get(u.id) and progress_map[u.id].is_completed)
            total_units += len(units)
            completed_units += mod_done
            modules_data.append(
                {
                    "module": mod,
                    "units": [
                        {"unit": u, "progress": progress_map.get(u.id)}
                        for u in units
                    ],
                    "completed": mod_done,
                    "total": len(units),
                }
            )
        pct = int((completed_units / total_units) * 100) if total_units else 0
        course_cards.append(
            {
                "course": course,
                "modules": modules_data,
                "completed_units": completed_units,
                "total_units": total_units,
                "percent": pct,
            }
        )

    now = timezone.now()
    live_tests = LabTest.objects.filter(
        classroom_id__in=classroom_ids,
        starts_at__lte=now,
        ends_at__gte=now,
    ).select_related("classroom")

    return render(
        request,
        "student/courses.html",
        {
            "course_cards": course_cards,
            "live_tests": live_tests,
            "enrollments": enrollments,
            "active_classroom": enrollments[0].classroom if enrollments else None,
        },
    )


@login_required
def student_dashboard(request):
    """
    Personal progress & classroom scoreboard for students (and educators previewing).

    Shows questions attempted, completed, total & average score, breakdown by
    syllabus track (HTML/CSS/SQL/MongoDB/Python/C/C++) and question type
    (MCQ/Flow-Diagram/Coding/Brainstorming), plus a pseudonymous classroom scoreboard.
    """
    user = request.user
    courses, enrollments, classroom_ids = _visible_courses_for_user(user)
    courses = courses.prefetch_related("modules__units")

    question_units = [
        u
        for c in courses
        for m in c.modules.all()
        for u in m.units.all()
        if u.question_type != LessonUnit.QuestionType.CONCEPT
    ]
    all_units = [u for c in courses for m in c.modules.all() for u in m.units.all()]
    question_unit_ids = [u.id for u in question_units]

    progress_map = {
        p.lesson_unit_id: p
        for p in UnitProgress.objects.filter(student=user, lesson_unit_id__in=[u.id for u in all_units])
    }

    attempted_questions = [u for u in question_units if u.id in progress_map and progress_map[u.id].attempts > 0]
    completed_questions = [u for u in question_units if u.id in progress_map and progress_map[u.id].is_completed]
    total_score = round(sum(progress_map[u.id].best_score for u in attempted_questions), 1)
    avg_score = round(total_score / len(attempted_questions), 1) if attempted_questions else 0.0

    # Breakdown by Question Type (MCQ, Flow-Diagram, Coding, Brainstorming)
    type_stats = []
    for q_val, q_label in LessonUnit.QuestionType.choices:
        if q_val == LessonUnit.QuestionType.CONCEPT:
            continue
        units_of_type = [u for u in question_units if u.question_type == q_val]
        att = [u for u in units_of_type if u.id in progress_map and progress_map[u.id].attempts > 0]
        comp = [u for u in units_of_type if u.id in progress_map and progress_map[u.id].is_completed]
        avg = round(sum(progress_map[u.id].best_score for u in att) / len(att), 1) if att else 0.0
        type_stats.append(
            {
                "code": q_val,
                "label": q_label,
                "total": len(units_of_type),
                "attempted": len(att),
                "completed": len(comp),
                "avg_score": avg,
            }
        )

    # Breakdown by Syllabus Language / Track (HTML, CSS, SQL, MongoDB, Python, C, C++)
    track_stats = []
    for c in courses:
        c_units = [
            u
            for m in c.modules.all()
            for u in m.units.all()
            if u.question_type != LessonUnit.QuestionType.CONCEPT
        ]
        att = [u for u in c_units if u.id in progress_map and progress_map[u.id].attempts > 0]
        comp = [u for u in c_units if u.id in progress_map and progress_map[u.id].is_completed]
        score_sum = round(sum(progress_map[u.id].best_score for u in att), 1)
        avg = round(score_sum / len(att), 1) if att else 0.0
        track_stats.append(
            {
                "course": c,
                "total": len(c_units),
                "attempted": len(att),
                "completed": len(comp),
                "score_sum": score_sum,
                "avg_score": avg,
            }
        )

    # Pseudonymous Classroom Scoreboard (how many students attempted how many questions & scores)
    classroom_board = []
    active_classroom = enrollments[0].classroom if enrollments else None
    if not active_classroom and user.school_id and not user.is_student:
        active_classroom = Classroom.objects.filter(school=user.school).first()

    if active_classroom:
        cls_enrollments = list(
            StudentEnrollment.objects.filter(classroom=active_classroom)
            .select_related("student")
            .order_by("roll_number", "seat_code")
        )
        cls_unit_ids = list(
            LessonUnit.objects.filter(
                module__course__in=active_classroom.courses.filter(is_published=True)
            )
            .exclude(question_type=LessonUnit.QuestionType.CONCEPT)
            .values_list("id", flat=True)
        ) or question_unit_ids
        cls_total_q = len(cls_unit_ids)

        cls_progress = UnitProgress.objects.filter(
            student_id__in=[e.student_id for e in cls_enrollments],
            lesson_unit_id__in=cls_unit_ids,
        )
        by_student: dict[int, list[UnitProgress]] = {}
        for p in cls_progress:
            by_student.setdefault(p.student_id, []).append(p)

        for enr in cls_enrollments:
            rows = [p for p in by_student.get(enr.student_id, []) if p.attempts > 0]
            s_total = round(sum(p.best_score for p in rows), 1)
            s_avg = round(s_total / len(rows), 1) if rows else 0.0
            s_comp = sum(1 for p in rows if p.is_completed)
            classroom_board.append(
                {
                    "seat_code": enr.seat_code,
                    "display_name": enr.student.get_full_name() or enr.seat_code,
                    "is_me": enr.student_id == user.id,
                    "attempted": len(rows),
                    "completed": s_comp,
                    "total_questions": cls_total_q,
                    "total_score": s_total,
                    "avg_score": s_avg,
                }
            )
        classroom_board.sort(key=lambda r: (-r["total_score"], -r["attempted"], r["seat_code"]))

    students_who_attempted = sum(1 for r in classroom_board if r["attempted"] > 0)

    return render(
        request,
        "student/dashboard.html",
        {
            "total_questions": len(question_units),
            "attempted_count": len(attempted_questions),
            "completed_count": len(completed_questions),
            "total_score": total_score,
            "avg_score": avg_score,
            "type_stats": type_stats,
            "track_stats": track_stats,
            "active_classroom": active_classroom,
            "classroom_board": classroom_board,
            "students_who_attempted": students_who_attempted,
        },
    )


@login_required
def lesson_unit_detail(request, unit_id: int):
    unit = get_object_or_404(
        LessonUnit.objects.select_related("module", "module__course"),
        pk=unit_id,
    )
    siblings = list(unit.module.units.order_by("order"))
    idx = next((i for i, u in enumerate(siblings) if u.id == unit.id), 0)
    prev_unit = siblings[idx - 1] if idx > 0 else None
    next_unit = siblings[idx + 1] if idx + 1 < len(siblings) else None

    progress = UnitProgress.objects.filter(student=request.user, lesson_unit=unit).first()

    base_ctx = {
        "unit": unit,
        "course": unit.module.course,
        "prev_unit": prev_unit,
        "next_unit": next_unit,
        "progress": progress,
    }

    if unit.stage == LessonUnit.Stage.LEARN:
        base_ctx["content_html"] = render_markdown_safe(unit.content_md)
        return render(request, "student/learn.html", base_ctx)

    if unit.stage == LessonUnit.Stage.ANALYSE:
        questions = list(unit.analyse_questions.order_by("order"))
        prior_brainstorms = {
            b.question_id: b
            for b in BrainstormResponse.objects.filter(student=request.user, question__in=questions)
        }
        base_ctx["questions"] = [
            {
                "obj": q,
                "prompt_html": render_markdown_safe(q.prompt_md),
                "prior_response": prior_brainstorms.get(q.id),
            }
            for q in questions
        ]
        return render(request, "student/analyse.html", base_ctx)

    # DESIGN stage: split-pane coding IDE
    problem = get_object_or_404(unit.problem.__class__.objects.prefetch_related("test_cases"), lesson_unit=unit)
    sample_cases = [tc for tc in problem.test_cases.order_by("order") if tc.is_sample]
    recent_submissions = list(
        Submission.objects.filter(student=request.user, problem=problem)[:5]
    )
    latest_code = recent_submissions[0].code if recent_submissions else problem.starter_code

    base_ctx.update(
        {
            "problem": problem,
            "statement_html": render_markdown_safe(problem.statement_md),
            "input_format_html": render_markdown_safe(problem.input_format_md),
            "output_format_html": render_markdown_safe(problem.output_format_md),
            "constraints_html": render_markdown_safe(problem.constraints_md),
            "sample_cases": sample_cases,
            "recent_submissions": recent_submissions,
            "initial_code": latest_code,
        }
    )
    return render(request, "student/workspace.html", base_ctx)


@login_required
@require_POST
def mark_learn_complete(request, unit_id: int):
    unit = get_object_or_404(LessonUnit, pk=unit_id, stage=LessonUnit.Stage.LEARN)
    progress, _ = UnitProgress.objects.get_or_create(student=request.user, lesson_unit=unit)
    progress.is_completed = True
    progress.best_score = 100.0
    progress.attempts += 1
    progress.save()

    siblings = list(unit.module.units.order_by("order"))
    idx = next((i for i, u in enumerate(siblings) if u.id == unit.id), 0)
    if idx + 1 < len(siblings):
        return redirect("curriculum:unit_detail", unit_id=siblings[idx + 1].id)
    return redirect("curriculum:unit_detail", unit_id=unit.id)


@login_required
@require_POST
def check_analyse_answers(request, unit_id: int):
    unit = get_object_or_404(LessonUnit, pk=unit_id, stage=LessonUnit.Stage.ANALYSE)
    questions = list(unit.analyse_questions.order_by("order"))

    results = []
    score_sum = 0.0
    passed_count = 0

    for q in questions:
        if q.question_kind == AnalyseQuestion.QuestionKind.BRAINSTORMING:
            resp_text = (request.POST.get(f"b_{q.id}") or "").strip()
            eval_res = evaluate_brainstorm_response(resp_text, q.expected_keywords or [])
            BrainstormResponse.objects.create(
                student=request.user,
                question=q,
                response_text=resp_text,
                matched_keywords=eval_res.matched_keywords,
                score=eval_res.score,
                feedback=eval_res.feedback,
            )
            is_correct = eval_res.score >= 60.0
            if is_correct:
                passed_count += 1
            score_sum += eval_res.score
            results.append(
                {
                    "question": q,
                    "is_brainstorm": True,
                    "is_correct": is_correct,
                    "q_score": eval_res.score,
                    "feedback": eval_res.feedback,
                    "matched_keywords": [k.split("|")[0] for k in eval_res.matched_keywords],
                    "sample_answer_html": render_markdown_safe(q.sample_answer_md),
                    "explanation_html": render_markdown_safe(q.explanation_md),
                }
            )
        else:
            raw_val = request.POST.get(f"q_{q.id}")
            try:
                selected = int(raw_val) if raw_val is not None else None
            except ValueError:
                selected = None

            is_correct = selected == q.correct_option
            q_score = 100.0 if is_correct else 0.0
            if is_correct:
                passed_count += 1
            score_sum += q_score
            results.append(
                {
                    "question": q,
                    "is_brainstorm": False,
                    "selected": selected,
                    "is_correct": is_correct,
                    "q_score": q_score,
                    "correct_text": q.options[q.correct_option] if 0 <= q.correct_option < len(q.options) else "",
                    "explanation_html": render_markdown_safe(q.explanation_md),
                }
            )

    total = len(questions)
    score = round(score_sum / total, 2) if total else 0.0
    progress, _ = UnitProgress.objects.get_or_create(student=request.user, lesson_unit=unit)
    progress.attempts += 1
    progress.best_score = max(progress.best_score, score)
    if total > 0 and passed_count == total:
        progress.is_completed = True
    progress.save()

    return render(
        request,
        "student/partials/analyse_result.html",
        {
            "unit": unit,
            "results": results,
            "correct_count": passed_count,
            "total": total,
            "score": score,
        },
    )
