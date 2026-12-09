"""Curriculum models implementing CBSE 2026-27 classification, pathways, and E-Box Learn->Analyse->Design."""
from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import models


class Classification(models.TextChoices):
    OFFICIALLY_PRESCRIBED = "OFFICIALLY_PRESCRIBED", "Officially Prescribed (CBSE)"
    SCHOOL_SELECTED = "SCHOOL_SELECTED", "School-Selected"
    PLATFORM_ENRICHMENT = "PLATFORM_ENRICHMENT", "Platform Enrichment (Optional)"


class ValidationStatus(models.TextChoices):
    VALIDATED = "VALIDATED", "Validated"
    PENDING_VALIDATION = "PENDING_VALIDATION", "Pending Validation"


class Difficulty(models.TextChoices):
    EASY = "EASY", "Easy"
    MEDIUM = "MEDIUM", "Medium"
    HARD = "HARD", "Hard"


class Course(models.Model):
    class Board(models.TextChoices):
        CBSE = "CBSE", "CBSE"
        ICSE = "ICSE", "ICSE"
        ISC = "ISC", "ISC"
        STATE = "STATE", "State Board"

    class SubjectArea(models.TextChoices):
        CT_AI = "CT_AI", "Computational Thinking & AI (CT&AI)"
        CS = "CS", "Computer Science"
        IT = "IT", "Information Technology"
        AI = "AI", "Artificial Intelligence"
        IP = "IP", "Informatics Practices"
        DS = "DS", "Data Science"
        KAUSHAL_BODH = "KAUSHAL_BODH", "Kaushal Bodh (Vocational)"
        ENRICHMENT = "ENRICHMENT", "Platform Enrichment"

    class Language(models.TextChoices):
        GENERAL = "general", "Conceptual / CT&AI"
        PYTHON = "python", "Python 3"
        SQL = "sql", "SQL (SQLite/ANSI)"
        JAVA = "java", "Java"
        C = "c", "C (GCC)"
        CPP = "cpp", "C++ (G++)"
        HTML = "html", "HTML5"
        CSS = "css", "CSS3"
        MONGODB = "mongodb", "MongoDB (MQL)"

    board = models.CharField(max_length=20, choices=Board.choices, default=Board.CBSE, db_index=True)
    academic_year = models.CharField(max_length=20, default="2026-27")
    subject_area = models.CharField(
        max_length=20,
        choices=SubjectArea.choices,
        default=SubjectArea.CS,
        db_index=True,
    )
    classification = models.CharField(
        max_length=30,
        choices=Classification.choices,
        default=Classification.OFFICIALLY_PRESCRIBED,
        db_index=True,
    )
    validation_status = models.CharField(
        max_length=25,
        choices=ValidationStatus.choices,
        default=ValidationStatus.VALIDATED,
    )
    exclusivity_group = models.CharField(
        max_length=40,
        blank=True,
        help_text="e.g. XI_XII_CORE_COMPUTING (CBSE allows only one of CS 083, IP 065, IT 802).",
    )
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=120, unique=True)
    grade = models.PositiveSmallIntegerField(
        choices=[(g, f"Class {g}") for g in range(6, 13)],
        db_index=True,
    )
    subject_code = models.CharField(
        max_length=40,
        blank=True,
        help_text="e.g. CBSE-AI-417, CBSE-CS-083, CBSE-IP-065, CBSE-IT-402, CBSE-IT-802",
    )
    language = models.CharField(max_length=20, choices=Language.choices, default=Language.PYTHON)
    description = models.TextField(blank=True)
    is_published = models.BooleanField(default=False, db_index=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["grade", "order", "title"]

    @staticmethod
    def validate_pathway_selection(courses) -> None:
        """Enforce CBSE rule: Classes 11-12 students choose at most one of CS (083), IP (065), IT (802)."""
        groups: dict[str, list[Course]] = {}
        for c in courses:
            if c.exclusivity_group:
                groups.setdefault(c.exclusivity_group, []).append(c)
        for grp, items in groups.items():
            if len(items) > 1:
                names = ", ".join(f"{i.title} ({i.subject_code})" for i in items)
                raise ValidationError(
                    f"CBSE pathway rule ({grp}): choose only one of {names}."
                )

    def __str__(self) -> str:
        return f"Class {self.grade} · {self.title}"


class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules")
    title = models.CharField(max_length=200)
    topic_group = models.CharField(
        max_length=80,
        blank=True,
        help_text="e.g. CT Chapters, AI Chapters, Kaushal Bodh Projects, Core Unit",
    )
    classification = models.CharField(
        max_length=30,
        choices=Classification.choices,
        default=Classification.OFFICIALLY_PRESCRIBED,
    )
    validation_status = models.CharField(
        max_length=25,
        choices=ValidationStatus.choices,
        default=ValidationStatus.VALIDATED,
    )
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["course", "order"]

    def __str__(self) -> str:
        return f"{self.course.title} → {self.title}"


class LessonUnit(models.Model):
    class Stage(models.TextChoices):
        LEARN = "LEARN", "i-Learn (Concept)"
        ANALYSE = "ANALYSE", "i-Analyse (Trace & Debug)"
        DESIGN = "DESIGN", "i-Design (Code & Evaluate)"

    class QuestionType(models.TextChoices):
        CONCEPT = "CONCEPT", "Concept Notes"
        MCQ = "MCQ", "MCQ"
        FLOW_DIAGRAM = "FLOW_DIAGRAM", "Flow Diagram"
        CODING = "CODING", "Coding Question"
        BRAINSTORMING = "BRAINSTORMING", "Brainstorming"

    module = models.ForeignKey(Module, on_delete=models.CASCADE, related_name="units")
    title = models.CharField(max_length=200)
    stage = models.CharField(max_length=15, choices=Stage.choices, db_index=True)
    question_type = models.CharField(
        max_length=20,
        choices=QuestionType.choices,
        default=QuestionType.CONCEPT,
        db_index=True,
    )
    classification = models.CharField(
        max_length=30,
        choices=Classification.choices,
        blank=True,
        help_text="Leave blank to inherit from Module.",
    )
    validation_status = models.CharField(
        max_length=25,
        choices=ValidationStatus.choices,
        default=ValidationStatus.VALIDATED,
    )
    difficulty = models.CharField(
        max_length=15,
        choices=Difficulty.choices,
        default=Difficulty.EASY,
    )
    marks = models.PositiveSmallIntegerField(default=1)
    order = models.PositiveIntegerField(default=1)
    content_md = models.TextField(
        blank=True,
        help_text="Markdown explanation for LEARN stage (or supplementary notes).",
    )

    class Meta:
        ordering = ["module", "order"]

    @property
    def effective_classification(self) -> str:
        return self.classification or self.module.classification

    @property
    def effective_classification_label(self) -> str:
        return Classification(self.effective_classification).label

    def __str__(self) -> str:
        return f"[{self.question_type}] {self.title}"


class AnalyseQuestion(models.Model):
    """MCQ, True/False, Scenario, Output Prediction, Debugging, Flow-Diagram, or Brainstorming question."""

    class QuestionKind(models.TextChoices):
        MCQ = "MCQ", "Multiple Choice (MCQ)"
        TRUE_FALSE = "TRUE_FALSE", "True / False"
        SCENARIO = "SCENARIO", "Scenario"
        OUTPUT_PREDICTION = "OUTPUT_PREDICTION", "Output Prediction"
        DEBUGGING = "DEBUGGING", "Debugging"
        FLOW_DIAGRAM = "FLOW_DIAGRAM", "Flow-Diagram Question"
        CASE_STUDY = "CASE_STUDY", "Case Study / Reasoning"
        BRAINSTORMING = "BRAINSTORMING", "Brainstorming Question"

    lesson_unit = models.ForeignKey(
        LessonUnit,
        on_delete=models.CASCADE,
        related_name="analyse_questions",
    )
    external_id = models.CharField(
        max_length=40,
        blank=True,
        db_index=True,
        help_text="Optional catalog ID, e.g. CBSE26-27-06-001",
    )
    topic = models.CharField(max_length=150, blank=True)
    learning_outcome = models.CharField(max_length=250, blank=True)
    question_kind = models.CharField(
        max_length=25,
        choices=QuestionKind.choices,
        default=QuestionKind.MCQ,
    )
    difficulty = models.CharField(
        max_length=15,
        choices=Difficulty.choices,
        default=Difficulty.EASY,
    )
    marks = models.PositiveSmallIntegerField(default=1)
    suggested_time_secs = models.PositiveSmallIntegerField(default=60)
    source_mapping = models.CharField(max_length=150, blank=True)
    review_status = models.CharField(max_length=80, blank=True)
    prompt_md = models.TextField()
    code_snippet = models.TextField(blank=True)
    diagram_mermaid = models.TextField(
        blank=True,
        help_text="Mermaid flowchart syntax (e.g. flowchart TD; A[Start]-->B{n>0};).",
    )
    options = models.JSONField(
        default=list,
        blank=True,
        help_text='JSON list of answer strings for MCQ/Flow-Diagram, e.g. ["10", "20", "Error"]',
    )
    correct_option = models.PositiveSmallIntegerField(
        default=0,
        help_text="0-based index into options list (for MCQ / Flow-Diagram).",
    )
    expected_keywords = models.JSONField(
        default=list,
        blank=True,
        help_text='Key concepts/terms expected in Brainstorming answers, e.g. ["index", "O(1)", "hash"].',
    )
    sample_answer_md = models.TextField(
        blank=True,
        help_text="Model answer shown after submitting a Brainstorming response.",
    )
    explanation_md = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["lesson_unit", "order"]

    def __str__(self) -> str:
        return f"{self.question_kind} Q{self.order} ({self.lesson_unit.title})"


class Problem(models.Model):
    """Coding, SQL, MongoDB, or HTML/CSS problem attached to an i-Design LessonUnit."""

    lesson_unit = models.OneToOneField(
        LessonUnit,
        on_delete=models.CASCADE,
        related_name="problem",
    )
    statement_md = models.TextField()
    input_format_md = models.TextField(blank=True, help_text="Input format specification.")
    output_format_md = models.TextField(blank=True, help_text="Output format specification.")
    constraints_md = models.TextField(blank=True, help_text="Constraints (e.g. 1 <= N <= 10^5).")
    marks = models.PositiveSmallIntegerField(default=5)
    starter_code = models.TextField(blank=True)
    setup_sql = models.TextField(
        blank=True,
        help_text="DDL/INSERT statements for SQL labs, OR JSON seed dataset for MongoDB labs, OR companion HTML/CSS.",
    )
    time_limit_ms = models.PositiveIntegerField(default=2000)
    memory_limit_kb = models.PositiveIntegerField(default=131072)
    editorial_code = models.TextField(blank=True)
    solution_video_url = models.URLField(
        blank=True,
        help_text="Teacher-only explanation video URL (YouTube, Vimeo, or direct .mp4). Never shown to students.",
    )

    @property
    def language(self) -> str:
        return self.lesson_unit.module.course.language

    def __str__(self) -> str:
        return f"Problem: {self.lesson_unit.title}"


class TestCase(models.Model):
    """Sample or hidden test case for auto-evaluation."""

    problem = models.ForeignKey(Problem, on_delete=models.CASCADE, related_name="test_cases")
    input_data = models.TextField(blank=True)
    expected_output = models.TextField(
        help_text="Expected stdout (Python/C/C++), or JSON assertion spec (SQL/MongoDB/HTML/CSS).",
    )
    is_sample = models.BooleanField(
        default=False,
        help_text="Sample cases are visible to students; hidden cases never leak inputs/outputs.",
    )
    marks_weight = models.PositiveIntegerField(default=1)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["problem", "order"]

    def __str__(self) -> str:
        kind = "Sample" if self.is_sample else "Hidden"
        return f"{kind} Case #{self.order} ({self.problem.lesson_unit.title})"
