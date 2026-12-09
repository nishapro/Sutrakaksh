"""Generate the CBSE 2026-27 Master Curriculum Excel workbook using openpyxl."""
from __future__ import annotations

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from apps.curriculum.models import AnalyseQuestion, Course, LessonUnit, Module, Problem


def build_master_curriculum_workbook() -> Workbook:
    """Export the live CBSE 2026-27 curriculum, question bank, and rules to an Excel workbook."""
    wb = Workbook()

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1E1B4B", end_color="1E1B4B", fill_type="solid")

    def _style_header(ws, headers: list[str]) -> None:
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.font = header_font
            cell.fill = header_fill

    # Sheet 1: Read Me & Rules
    ws_readme = wb.active
    ws_readme.title = "Read Me & Rules"
    _style_header(ws_readme, ["Rule / Classification", "Meaning", "Platform Behaviour"])
    ws_readme.append([
        "Officially Prescribed",
        "Explicitly included in the applicable CBSE 2026-27 syllabus or CT&AI handbook.",
        "Badged in green; prioritized for board & school assessments.",
    ])
    ws_readme.append([
        "School-Selected",
        "Depends on the optional skill subject (IT 402, AI 417, DS 419, CS 083, IP 065, IT 802, AI 843, DS 844) or Kaushal Bodh project.",
        "Badged in amber; assigned per classroom or student pathway.",
    ])
    ws_readme.append([
        "Platform Enrichment",
        "Additional coding and practical skills (HTML, CSS, C, C++, MongoDB) not mandatory in CBSE exam syllabus.",
        "Clearly badged as Optional Enrichment so students never confuse it with board syllabus.",
    ])
    ws_readme.append([
        "Pending Validation",
        "Unit titles published without complete subtopic granularity in CBSE 2026-27 PDFs (e.g. Class 10 IT 402, Class 12 AI 843, DS 844).",
        "Flagged explicitly instead of inventing unverified subtopics.",
    ])

    # Sheet 2: Curriculum Map (Classes 6-12)
    ws_map = wb.create_sheet("Curriculum Map (6-12)")
    _style_header(
        ws_map,
        [
            "Board",
            "Year",
            "Class",
            "Subject Area",
            "Subject Code",
            "Course Title",
            "Language",
            "Chapter / Module",
            "Topic Group",
            "Classification",
            "Validation Status",
            "Units Count",
        ],
    )
    modules = (
        Module.objects.select_related("course")
        .prefetch_related("units")
        .order_by("course__grade", "course__order", "order")
    )
    for mod in modules:
        c = mod.course
        ws_map.append(
            [
                c.board,
                c.academic_year,
                f"Class {c.grade}",
                c.get_subject_area_display(),
                c.subject_code,
                c.title,
                c.language.upper(),
                mod.title,
                mod.topic_group,
                mod.get_classification_display(),
                mod.get_validation_status_display(),
                mod.units.count(),
            ]
        )

    # Sheet 3: Question Bank Blueprint
    ws_qb = wb.create_sheet("Question Bank Blueprint")
    _style_header(
        ws_qb,
        [
            "Question ID",
            "Class",
            "Subject Code",
            "Module",
            "Unit Title",
            "Topic",
            "Learning Outcome",
            "Question Format",
            "Classification",
            "Difficulty",
            "Marks",
            "Suggested Time (s)",
            "Prompt / Question",
            "Answer / Keywords",
            "Explanation",
            "Source Mapping",
            "Review Status",
        ],
    )
    for q in (
        AnalyseQuestion.objects.select_related("lesson_unit__module__course")
        .order_by("lesson_unit__module__course__grade", "lesson_unit__module__order", "lesson_unit__order", "order")
    ):
        u = q.lesson_unit
        c = u.module.course
        ans = (
            ", ".join(q.expected_keywords or [])
            if q.question_kind == AnalyseQuestion.QuestionKind.BRAINSTORMING
            else (q.options[q.correct_option] if 0 <= q.correct_option < len(q.options) else "")
        )
        ws_qb.append(
            [
                q.external_id,
                f"Class {c.grade}",
                c.subject_code,
                u.module.title,
                u.title,
                q.topic,
                q.learning_outcome,
                q.get_question_kind_display(),
                u.effective_classification_label,
                q.get_difficulty_display(),
                q.marks,
                q.suggested_time_secs,
                q.prompt_md,
                ans,
                q.explanation_md or q.sample_answer_md,
                q.source_mapping,
                q.review_status,
            ]
        )

    # Sheet 4: Coding Problem Schema
    ws_code = wb.create_sheet("Coding Problem Schema")
    _style_header(
        ws_code,
        [
            "Class",
            "Language",
            "Course",
            "Title",
            "Classification",
            "Difficulty",
            "Marks",
            "Time Limit (ms)",
            "Input Format",
            "Output Format",
            "Constraints",
            "Test Cases",
            "Has Teacher Video",
        ],
    )
    for prob in (
        Problem.objects.select_related("lesson_unit__module__course")
        .prefetch_related("test_cases")
        .order_by("lesson_unit__module__course__grade", "lesson_unit__order")
    ):
        u = prob.lesson_unit
        c = u.module.course
        ws_code.append(
            [
                f"Class {c.grade}",
                c.language.upper(),
                c.title,
                u.title,
                u.effective_classification_label,
                u.get_difficulty_display(),
                prob.marks,
                prob.time_limit_ms,
                prob.input_format_md,
                prob.output_format_md,
                prob.constraints_md,
                prob.test_cases.count(),
                "Yes" if prob.solution_video_url else "No",
            ]
        )

    # Sheet 5: CBSE Subject Mapping Rules
    ws_rules = wb.create_sheet("CBSE Subject Rules")
    _style_header(ws_rules, ["Stage", "Rule", "Codes / Pathways", "Enforcement"])
    ws_rules.append([
        "Classes 6-8 (Foundation)",
        "CT chapters are interdisciplinary companions to Maths; do not mislabel as standalone programming.",
        "CBSE-CTAI-6, CBSE-CTAI-7, CBSE-CTAI-8 + Kaushal Bodh",
        "Separate topic_group='CT Chapters (Interdisciplinary Maths Companion)' and classification='Officially Prescribed'.",
    ])
    ws_rules.append([
        "Classes 9-10 (Secondary)",
        "CT & AI module is compulsory (school-based assessment); IT 402, AI 417, DS 419 are optional skill subjects.",
        "CBSE-CTAI-9/10 vs IT-402, AI-417, DS-419",
        "CT&AI marked Officially Prescribed; Skill subjects marked School-Selected.",
    ])
    ws_rules.append([
        "Classes 11-12 (Senior Secondary)",
        "Students may choose only ONE of CS (083), IP (065), and IT (802).",
        "exclusivity_group='XI_XII_CORE_COMPUTING'",
        "Enforced via Course.validate_pathway_selection().",
    ])

    return wb
