"""Official CBSE 2026-27 Master Curriculum (Classes 6-12) & Class 6-7 CT&AI Question Bank."""
from __future__ import annotations

import csv
from pathlib import Path

from apps.curriculum.models import (
    AnalyseQuestion,
    Classification,
    Course,
    Difficulty,
    LessonUnit,
    Module,
    ValidationStatus,
)


def _upsert_course(**kwargs) -> Course:
    slug = kwargs.pop("slug")
    course, _ = Course.objects.update_or_create(slug=slug, defaults=kwargs)
    return course


def _upsert_module(course: Course, title: str, order: int, **kwargs) -> Module:
    mod, _ = Module.objects.update_or_create(
        course=course,
        title=title,
        defaults={"order": order, **kwargs},
    )
    return mod


def _upsert_unit(module: Module, title: str, order: int, **kwargs) -> LessonUnit:
    unit, _ = LessonUnit.objects.update_or_create(
        module=module,
        title=title,
        defaults={"order": order, **kwargs},
    )
    return unit


def _upsert_q(unit: LessonUnit, order: int, **kwargs) -> AnalyseQuestion:
    q, _ = AnalyseQuestion.objects.update_or_create(
        lesson_unit=unit,
        order=order,
        defaults=kwargs,
    )
    return q


def seed_cbse_2026_27_curriculum() -> dict[str, Course]:
    """
    Populate the complete CBSE 2026-27 curriculum hierarchy for Classes 6-12,
    including official CT&AI (6-8), Kaushal Bodh, Secondary (9-10), and Senior Secondary (11-12)
    pathways, plus rich chapter-wise question banks for Class 6 and Class 7 CT&AI.
    """
    courses: dict[str, Course] = {}

    # ======================================================================
    # CLASS 6 — CT & AI (Officially Prescribed) + Kaushal Bodh (School-Selected)
    # ======================================================================
    c6_ctai = _upsert_course(
        slug="cbse-2026-class-6-ct-ai",
        board=Course.Board.CBSE,
        academic_year="2026-27",
        subject_area=Course.SubjectArea.CT_AI,
        classification=Classification.OFFICIALLY_PRESCRIBED,
        validation_status=ValidationStatus.VALIDATED,
        title="Computational Thinking & AI (CT&AI) — Class 6",
        grade=6,
        subject_code="CBSE-CTAI-6",
        language=Course.Language.GENERAL,
        description=(
            "Official CBSE 2026-27 Class 6 CT&AI handbook. CT chapters are interdisciplinary "
            "companions to mathematics learning (not standalone programming chapters)."
        ),
        is_published=True,
        order=1,
    )
    courses["c6_ctai"] = c6_ctai

    class6_ct_chapters = [
        ("Patterns in Mathematics", "Identify number, visual, and growing sequences (triangular/square patterns) as step-by-step rules."),
        ("Lines and Angles", "Classify acute, right, obtuse, and straight angles using logical rule checks."),
        ("Number Play", "Explore palindromic numbers, Kaprekar-style digit puzzles, and estimation heuristics."),
        ("Data Handling and Presentation", "Organize raw observations into tally marks, frequency tables, pictographs, and bar graphs."),
        ("Prime Time", "Decompose composite numbers into prime factors using factor trees (algorithmic decomposition)."),
        ("Perimeter and Area", "Compare boundary length vs surface coverage using step-by-step formulas and grid decomposition."),
        ("Fractions", "Represent parts of a whole, equivalent fractions, and visual comparison strategies."),
        ("Playing with Constructions", "Follow precise ordered instructions (compass & ruler algorithms) to draw circles and squares."),
        ("Symmetry", "Detect reflection lines and rotational patterns by testing transformations."),
        ("The Other Side of Zero", "Model positive/negative integers on a number line for temperature, elevation, and credits/debits."),
    ]
    for idx, (chap_title, chap_desc) in enumerate(class6_ct_chapters, start=1):
        mod = _upsert_module(
            c6_ctai,
            f"CT {idx}: {chap_title}",
            idx,
            topic_group="CT Chapters (Interdisciplinary Maths Companion)",
            classification=Classification.OFFICIALLY_PRESCRIBED,
            description=chap_desc,
        )
        _upsert_unit(
            mod,
            f"Concept: {chap_title}",
            1,
            stage=LessonUnit.Stage.LEARN,
            question_type=LessonUnit.QuestionType.CONCEPT,
            difficulty=Difficulty.EASY,
            marks=0,
            content_md=f"## {chap_title}\n\n{chap_desc}\n\n*Note: Interdisciplinary CT&AI chapter aligned with CBSE 2026-27 handbook.*",
        )

    # Rich Class 6 CT Question Bank entries on key CT chapters
    m6_ct1 = Module.objects.get(course=c6_ctai, title="CT 1: Patterns in Mathematics")
    u6_ct1_mcq = _upsert_unit(
        m6_ct1,
        "Pattern Rule & Sequence Quiz",
        2,
        stage=LessonUnit.Stage.ANALYSE,
        question_type=LessonUnit.QuestionType.MCQ,
        difficulty=Difficulty.EASY,
        marks=2,
    )
    _upsert_q(
        u6_ct1_mcq,
        1,
        question_kind=AnalyseQuestion.QuestionKind.MCQ,
        difficulty=Difficulty.EASY,
        marks=1,
        prompt_md="Look at the sequence: `1, 3, 6, 10, 15, ?`. What is the next triangular number?",
        options=["18", "20", "21", "25"],
        correct_option=2,
        explanation_md="Each step adds the next counting number (+2, +3, +4, +5, so +6): `15 + 6 = 21`.",
    )
    _upsert_q(
        u6_ct1_mcq,
        2,
        question_kind=AnalyseQuestion.QuestionKind.OUTPUT_PREDICTION,
        difficulty=Difficulty.MEDIUM,
        marks=1,
        prompt_md="A rule starts at `2` and repeats `multiply by 2, then add 1`. What is the 3rd number after `2`?",
        options=["5", "11", "23", "47"],
        correct_option=2,
        explanation_md="Step 1: 2*2+1 = 5. Step 2: 5*2+1 = 11. Step 3: 11*2+1 = 23.",
    )

    m6_ct4 = Module.objects.get(course=c6_ctai, title="CT 4: Data Handling and Presentation")
    u6_ct4_flow = _upsert_unit(
        m6_ct4,
        "Bar Graph Data Pipeline Flow",
        2,
        stage=LessonUnit.Stage.ANALYSE,
        question_type=LessonUnit.QuestionType.FLOW_DIAGRAM,
        difficulty=Difficulty.MEDIUM,
        marks=2,
    )
    _upsert_q(
        u6_ct4_flow,
        1,
        question_kind=AnalyseQuestion.QuestionKind.FLOW_DIAGRAM,
        difficulty=Difficulty.MEDIUM,
        marks=2,
        prompt_md="In the data-handling pipeline below, if 1 smiley icon represents `4` students and Class 6 has `7` icons for Football, how many students chose Football?",
        diagram_mermaid="flowchart LR\n  RAW[Raw Survey Slips] --> TALLY[Tally Table] --> SCALE[Choose Scale: 1 Icon = 4] --> PICT[Draw Pictograph]",
        options=["11", "24", "28", "32"],
        correct_option=2,
        explanation_md="7 icons × 4 students per icon = 28 students.",
    )

    m6_ct5 = Module.objects.get(course=c6_ctai, title="CT 5: Prime Time")
    u6_ct5_brain = _upsert_unit(
        m6_ct5,
        "Brainstorm: Why Stop Testing Factors at Square Root?",
        2,
        stage=LessonUnit.Stage.ANALYSE,
        question_type=LessonUnit.QuestionType.BRAINSTORMING,
        difficulty=Difficulty.MEDIUM,
        marks=3,
    )
    _upsert_q(
        u6_ct5_brain,
        1,
        question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
        difficulty=Difficulty.MEDIUM,
        marks=3,
        prompt_md="To check if `49` or `97` is prime, why don't we need to test divisors bigger than its square root?",
        expected_keywords=["pair|two|multiply", "smaller|less|square root", "factor"],
        sample_answer_md="Factors always come in pairs (`a × b = n`). If one factor `b` is larger than the square root, its partner `a` must be smaller than the square root—so we would have already found `a`!",
        explanation_md="Testing up to √n cuts work dramatically while checking every possible factor pair.",
    )

    class6_ai_chapters = [
        ("Introduction to AI and everyday examples", "Recognize AI in voice assistants, photo tagging, and navigation vs normal rule-based machines."),
        ("Basic Data Concepts", "Distinguish numbers, text, images, and audio data, and understand clean vs noisy inputs."),
        ("Simple Pattern Recognition and Decision Making", "Trace how decision trees and rule tables classify objects using features."),
        ("Ethics and Digital Responsibility", "Practice safe data sharing, attribution, and respectful online behaviour."),
    ]
    for idx, (ai_title, ai_desc) in enumerate(class6_ai_chapters, start=1):
        mod = _upsert_module(
            c6_ctai,
            f"AI {idx}: {ai_title}",
            10 + idx,
            topic_group="AI Chapters",
            classification=Classification.OFFICIALLY_PRESCRIBED,
            description=ai_desc,
        )
        _upsert_unit(
            mod,
            f"Concept: {ai_title}",
            1,
            stage=LessonUnit.Stage.LEARN,
            question_type=LessonUnit.QuestionType.CONCEPT,
            difficulty=Difficulty.EASY,
            marks=0,
            content_md=f"## {ai_title}\n\n{ai_desc}",
        )

    m6_ai1 = Module.objects.get(course=c6_ctai, title="AI 1: Introduction to AI and everyday examples")
    u6_ai1_q = _upsert_unit(m6_ai1, "AI vs Rule-Based Machines Quiz", 2, stage=LessonUnit.Stage.ANALYSE, question_type=LessonUnit.QuestionType.MCQ, difficulty=Difficulty.EASY, marks=2)
    _upsert_q(
        u6_ai1_q,
        1,
        question_kind=AnalyseQuestion.QuestionKind.MCQ,
        difficulty=Difficulty.EASY,
        marks=1,
        prompt_md="Which of these is an example of **AI** rather than a simple fixed-timer machine?",
        options=["A toaster popping up after 2 minutes", "A voice assistant understanding spoken questions", "An electric ceiling fan switch", "A mechanical alarm bell"],
        correct_option=1,
        explanation_md="Voice assistants process speech patterns and learn language models; the others follow fixed mechanical/electrical rules.",
    )
    _upsert_q(
        u6_ai1_q,
        2,
        question_kind=AnalyseQuestion.QuestionKind.CASE_STUDY,
        difficulty=Difficulty.MEDIUM,
        marks=1,
        prompt_md="A school camera unlocks the gate only for recognized staff buses by learning from 500 bus photos. What makes this AI?",
        options=["It uses electricity", "It learns visual patterns from example data", "It has a metal lock", "It runs only at 8 AM"],
        correct_option=1,
        explanation_md="Learning patterns from training examples (photos) to recognize unseen buses is core AI behaviour.",
    )

    m6_ai3 = Module.objects.get(course=c6_ctai, title="AI 3: Simple Pattern Recognition and Decision Making")
    u6_ai3_flow = _upsert_unit(m6_ai3, "Fruit Classifier Decision Tree", 2, stage=LessonUnit.Stage.ANALYSE, question_type=LessonUnit.QuestionType.FLOW_DIAGRAM, difficulty=Difficulty.EASY, marks=2)
    _upsert_q(
        u6_ai3_flow,
        1,
        question_kind=AnalyseQuestion.QuestionKind.FLOW_DIAGRAM,
        difficulty=Difficulty.EASY,
        marks=2,
        prompt_md="Trace the decision tree for a fruit that is **Yellow** and **Long**. What does the classifier predict?",
        diagram_mermaid="flowchart TD\n  C{Color?} -- Red --> R[Apple]\n  C -- Yellow --> S{Shape?}\n  S -- Round --> L[Lemon]\n  S -- Long --> B[Banana]",
        options=["Apple", "Lemon", "Banana", "Orange"],
        correct_option=2,
        explanation_md="Color=Yellow branches to Shape?; Shape=Long outputs Banana.",
    )

    m6_ai4 = Module.objects.get(course=c6_ctai, title="AI 4: Ethics and Digital Responsibility")
    u6_ai4_brain = _upsert_unit(m6_ai4, "Brainstorm: Safe Data Sharing", 2, stage=LessonUnit.Stage.ANALYSE, question_type=LessonUnit.QuestionType.BRAINSTORMING, difficulty=Difficulty.EASY, marks=2)
    _upsert_q(
        u6_ai4_brain,
        1,
        question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
        difficulty=Difficulty.EASY,
        marks=2,
        prompt_md="Why should you avoid uploading classmates' personal photos or phone numbers into a random online AI website?",
        expected_keywords=["privacy|consent|permission", "personal|misuse|safe"],
        sample_answer_md="Uploading personal data without **consent** violates **privacy** and risks **misuse** because public websites may store or train on that data.",
    )

    c6_kb = _upsert_course(
        slug="cbse-2026-class-6-kaushal-bodh",
        board=Course.Board.CBSE,
        academic_year="2026-27",
        subject_area=Course.SubjectArea.KAUSHAL_BODH,
        classification=Classification.SCHOOL_SELECTED,
        title="Kaushal Bodh Projects — Class 6",
        grade=6,
        subject_code="CBSE-KB-6",
        language=Course.Language.GENERAL,
        description="Mandatory project-based vocational education (school selects project(s) from official options).",
        is_published=True,
        order=2,
    )
    courses["c6_kb"] = c6_kb
    m6_kb = _upsert_module(c6_kb, "Official Kaushal Bodh Project Options", 1, topic_group="Kaushal Bodh Projects", classification=Classification.SCHOOL_SELECTED)
    for idx, proj in enumerate(["School Kitchen Garden", "Biodiversity Register", "Maker Skills", "Animation and Games", "School Museum", "Cooking without Fire"], start=1):
        _upsert_unit(m6_kb, proj, idx, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## Kaushal Bodh Project: {proj}\n\nHands-on project-based vocational activity for Class 6.")

    # ======================================================================
    # CLASS 7 — CT & AI (Officially Prescribed) + Kaushal Bodh (School-Selected)
    # ======================================================================
    c7_ctai = _upsert_course(
        slug="cbse-2026-class-7-ct-ai",
        board=Course.Board.CBSE,
        academic_year="2026-27",
        subject_area=Course.SubjectArea.CT_AI,
        classification=Classification.OFFICIALLY_PRESCRIBED,
        validation_status=ValidationStatus.VALIDATED,
        title="Computational Thinking & AI (CT&AI) — Class 7",
        grade=7,
        subject_code="CBSE-CTAI-7",
        language=Course.Language.GENERAL,
        description="Official CBSE 2026-27 Class 7 CT&AI handbook (interdisciplinary CT chapters + AI modules).",
        is_published=True,
        order=1,
    )
    courses["c7_ctai"] = c7_ctai

    class7_ct_chapters = [
        ("Large Numbers Around Us", "Compare lakhs, crores, millions, and powers of 10 in real-world datasets."),
        ("Arithmetic Expressions", "Evaluate nested brackets and operator precedence cleanly."),
        ("A Peek Beyond the Point", "Reason with decimals, precision, and rounding errors."),
        ("Expressions using Letter-Numbers", "Introduce algebraic variables as reusable placeholders for rules and formulas."),
        ("Parallel and Intersecting Lines", "Analyze angle relationships with transversal rules."),
        ("Number Play", "Generalize parity, divisibility, and magic-square constraints."),
        ("A Tale of Three Intersecting Lines", "Explore triangle inequality and angle-sum invariants."),
        ("Working with Fractions", "Multiply and divide fractions using visual area models."),
    ]
    for idx, (chap_title, chap_desc) in enumerate(class7_ct_chapters, start=1):
        mod = _upsert_module(c7_ctai, f"CT {idx}: {chap_title}", idx, topic_group="CT Chapters (Interdisciplinary Maths Companion)", classification=Classification.OFFICIALLY_PRESCRIBED, description=chap_desc)
        _upsert_unit(mod, f"Concept: {chap_title}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {chap_title}\n\n{chap_desc}")

    m7_ct2 = Module.objects.get(course=c7_ctai, title="CT 2: Arithmetic Expressions")
    u7_ct2_q = _upsert_unit(m7_ct2, "Expression Precedence & Evaluation", 2, stage=LessonUnit.Stage.ANALYSE, question_type=LessonUnit.QuestionType.MCQ, difficulty=Difficulty.EASY, marks=2)
    _upsert_q(
        u7_ct2_q,
        1,
        question_kind=AnalyseQuestion.QuestionKind.OUTPUT_PREDICTION,
        difficulty=Difficulty.EASY,
        marks=2,
        prompt_md="Evaluate `24 - 6 * (3 - 1) + 4` using correct operator precedence:",
        options=["40", "16", "20", "12"],
        correct_option=1,
        explanation_md="Parentheses first: (3 - 1) = 2; multiply: 6 * 2 = 12; left-to-right: 24 - 12 + 4 = 16.",
    )

    m7_ct4 = Module.objects.get(course=c7_ctai, title="CT 4: Expressions using Letter-Numbers")
    u7_ct4_brain = _upsert_unit(m7_ct4, "Brainstorm: Variables as Reusable Formulas", 2, stage=LessonUnit.Stage.ANALYSE, question_type=LessonUnit.QuestionType.BRAINSTORMING, difficulty=Difficulty.MEDIUM, marks=3)
    _upsert_q(
        u7_ct4_brain,
        1,
        question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
        difficulty=Difficulty.MEDIUM,
        marks=3,
        prompt_md="Why is writing `total_cost = 15 * n + 50` using a letter-number `n` better than calculating separately for 10, 20, and 35 notebooks?",
        expected_keywords=["general|reusable|any", "variable|placeholder", "change|update|once"],
        sample_answer_md="Using a **variable** (`n`) creates one **general, reusable** formula that works for **any** quantity without rewriting the calculation.",
    )

    class7_ai_chapters = [
        ("AI Domains and Applications", "Categorize Data/Statistical AI, Computer Vision (CV), and Natural Language Processing (NLP)."),
        ("AI in Industries", "Explore healthcare diagnostics, precision agriculture, banking fraud alerts, and smart transport."),
        ("Data Visualization and Analysis", "Choose bar, line, or pie charts to uncover trends and outliers."),
        ("Ethics and AI Bias Awareness", "Understand how unbalanced training data produces unfair AI predictions."),
    ]
    for idx, (ai_title, ai_desc) in enumerate(class7_ai_chapters, start=1):
        mod = _upsert_module(c7_ctai, f"AI {idx}: {ai_title}", 8 + idx, topic_group="AI Chapters", classification=Classification.OFFICIALLY_PRESCRIBED, description=ai_desc)
        _upsert_unit(mod, f"Concept: {ai_title}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {ai_title}\n\n{ai_desc}")

    m7_ai1 = Module.objects.get(course=c7_ctai, title="AI 1: AI Domains and Applications")
    u7_ai1_q = _upsert_unit(m7_ai1, "Identify the AI Domain", 2, stage=LessonUnit.Stage.ANALYSE, question_type=LessonUnit.QuestionType.MCQ, difficulty=Difficulty.EASY, marks=2)
    _upsert_q(
        u7_ai1_q,
        1,
        question_kind=AnalyseQuestion.QuestionKind.MCQ,
        difficulty=Difficulty.EASY,
        marks=1,
        prompt_md="An app translates Hindi text on a signboard into English using the camera. Which two AI domains work together here?",
        options=["Only Robotics", "Computer Vision + Natural Language Processing", "Spreadsheet + Paint", "Hardware + BIOS"],
        correct_option=1,
        explanation_md="Computer Vision reads the image text, and NLP translates the language.",
    )

    m7_ai3 = Module.objects.get(course=c7_ctai, title="AI 3: Data Visualization and Analysis")
    u7_ai3_flow = _upsert_unit(m7_ai3, "Chart Selection Flowchart", 2, stage=LessonUnit.Stage.ANALYSE, question_type=LessonUnit.QuestionType.FLOW_DIAGRAM, difficulty=Difficulty.MEDIUM, marks=2)
    _upsert_q(
        u7_ai3_flow,
        1,
        question_kind=AnalyseQuestion.QuestionKind.FLOW_DIAGRAM,
        difficulty=Difficulty.MEDIUM,
        marks=2,
        prompt_md="You want to show how daily school electricity usage changed across **30 days**. Following the chart selection flow, which chart should you choose?",
        diagram_mermaid="flowchart TD\n  Q1{Data over time?} -- Yes --> LINE[Line Chart]\n  Q1 -- No --> Q2{Compare categories?}\n  Q2 -- Yes --> BAR[Bar Chart]\n  Q2 -- No --> PIE[Pie Chart]",
        options=["Line Chart", "Bar Chart", "Pie Chart", "Scatter Table"],
        correct_option=0,
        explanation_md="Trends over continuous time (30 days) are clearest on a Line Chart.",
    )

    m7_ai4 = Module.objects.get(course=c7_ctai, title="AI 4: Ethics and AI Bias Awareness")
    u7_ai4_brain = _upsert_unit(m7_ai4, "Brainstorm: Unfair Training Data", 2, stage=LessonUnit.Stage.ANALYSE, question_type=LessonUnit.QuestionType.BRAINSTORMING, difficulty=Difficulty.MEDIUM, marks=3)
    _upsert_q(
        u7_ai4_brain,
        1,
        question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
        difficulty=Difficulty.MEDIUM,
        marks=3,
        prompt_md="If a voice-recognition AI is trained only on adult voices from one city, what problem occurs for school students with regional accents, and how do we fix it?",
        expected_keywords=["bias|unfair|inaccurate", "diverse|representative|more data"],
        sample_answer_md="The model suffers from **data bias** and performs inaccurately on children's voices or regional accents. Fix it by collecting **diverse, representative** training samples across ages and regions.",
    )

    c7_kb = _upsert_course(
        slug="cbse-2026-class-7-kaushal-bodh",
        board=Course.Board.CBSE,
        academic_year="2026-27",
        subject_area=Course.SubjectArea.KAUSHAL_BODH,
        classification=Classification.SCHOOL_SELECTED,
        title="Kaushal Bodh Projects — Class 7",
        grade=7,
        subject_code="CBSE-KB-7",
        language=Course.Language.GENERAL,
        description="Mandatory project-based vocational education options for Class 7.",
        is_published=True,
        order=2,
    )
    courses["c7_kb"] = c7_kb
    m7_kb = _upsert_module(c7_kb, "Official Kaushal Bodh Project Options", 1, topic_group="Kaushal Bodh Projects", classification=Classification.SCHOOL_SELECTED)
    for idx, proj in enumerate(["Plant Nursery", "School Habitat Garden", "Tie and Dye", "AI Assistant", "Storytime with Puppets", "Family Health Handbook"], start=1):
        _upsert_unit(m7_kb, proj, idx, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## Kaushal Bodh Project: {proj}")

    # ======================================================================
    # CLASS 8 — CT & AI + Kaushal Bodh
    # ======================================================================
    c8_ctai = _upsert_course(
        slug="cbse-2026-class-8-ct-ai",
        board=Course.Board.CBSE,
        academic_year="2026-27",
        subject_area=Course.SubjectArea.CT_AI,
        classification=Classification.OFFICIALLY_PRESCRIBED,
        title="Computational Thinking & AI (CT&AI) — Class 8",
        grade=8,
        subject_code="CBSE-CTAI-8",
        language=Course.Language.GENERAL,
        description="Official CBSE 2026-27 Class 8 CT&AI handbook chapters + middle-stage Kaushal Bodh journey.",
        is_published=True,
        order=1,
    )
    courses["c8_ctai"] = c8_ctai
    for idx, ch in enumerate(["A Square and a Cube", "Power Play", "A Story of Numbers", "Quadrilaterals", "Number Play", "We Distribute Yet Things Multiply", "Proportional Reasoning"], start=1):
        m = _upsert_module(c8_ctai, f"CT {idx}: {ch}", idx, topic_group="CT Chapters (Interdisciplinary Maths Companion)", classification=Classification.OFFICIALLY_PRESCRIBED)
        _upsert_unit(m, f"Concept: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {ch}")
    for idx, ch in enumerate(["AI Project Lifecycle", "Artificial Intelligence and Its Applications", "Data and Fairness in AI", "Ethics and Responsible AI"], start=1):
        m = _upsert_module(c8_ctai, f"AI {idx}: {ch}", 7 + idx, topic_group="AI Chapters", classification=Classification.OFFICIALLY_PRESCRIBED)
        _upsert_unit(m, f"Concept: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {ch}")
    m8_kb = _upsert_module(c8_ctai, "Kaushal Bodh: Three Forms of Work Journey", 12, topic_group="Kaushal Bodh Projects", classification=Classification.SCHOOL_SELECTED)
    _upsert_unit(m8_kb, "Middle-Stage Project Journey (3 Forms of Work)", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md="Complete one project from each of the three Forms of Work.")

    # ======================================================================
    # CLASSES 9–10 — Secondary Stage (CT&AI Compulsory + IT 402, AI 417, DS 419)
    # ======================================================================
    c9_ctai = _upsert_course(
        slug="cbse-2026-class-9-ct-ai",
        board=Course.Board.CBSE,
        subject_area=Course.SubjectArea.CT_AI,
        classification=Classification.OFFICIALLY_PRESCRIBED,
        title="CT & AI Compulsory Module — Class 9",
        grade=9,
        subject_code="CBSE-CTAI-9",
        language=Course.Language.GENERAL,
        description="Compulsory 2026-27 Class IX CT & AI module with school-based assessment.",
        is_published=True,
        order=1,
    )
    courses["c9_ctai"] = c9_ctai
    m9_ct = _upsert_module(c9_ctai, "Compulsory CT & AI Module (School-Based Assessment)", 1, topic_group="Core Module", classification=Classification.OFFICIALLY_PRESCRIBED)
    _upsert_unit(m9_ct, "CT & AI Foundations & School Assessment", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md="Compulsory Class IX CT & AI module.")

    c9_it = _upsert_course(
        slug="cbse-2026-class-9-it-402",
        board=Course.Board.CBSE,
        subject_area=Course.SubjectArea.IT,
        classification=Classification.SCHOOL_SELECTED,
        title="Information Technology (IT 402) — Class 9",
        grade=9,
        subject_code="CBSE-IT-402",
        language=Course.Language.GENERAL,
        description="Official CBSE Class IX IT (402) skill subject units.",
        is_published=True,
        order=2,
    )
    courses["c9_it"] = c9_it
    for idx, unit_name in enumerate(["IT–ITeS Industry", "Data Entry and Keyboarding", "Digital Documentation", "Electronic Spreadsheet", "Digital Presentation"], start=1):
        m = _upsert_module(c9_it, f"Unit {idx}: {unit_name}", idx, topic_group="IT 402 Units", classification=Classification.SCHOOL_SELECTED)
        _upsert_unit(m, f"Notes: {unit_name}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {unit_name}")

    # Class 10
    c10_ctai = _upsert_course(
        slug="cbse-2026-class-10-ct-ai",
        board=Course.Board.CBSE,
        subject_area=Course.SubjectArea.CT_AI,
        classification=Classification.OFFICIALLY_PRESCRIBED,
        title="CT & AI Compulsory Module — Class 10",
        grade=10,
        subject_code="CBSE-CTAI-10",
        language=Course.Language.GENERAL,
        description="Compulsory 2026-27 Class X CT & AI module with school-based assessment.",
        is_published=True,
        order=1,
    )
    courses["c10_ctai"] = c10_ctai
    m10_ct = _upsert_module(c10_ctai, "Compulsory CT & AI Module (School-Based Assessment)", 1, topic_group="Core Module", classification=Classification.OFFICIALLY_PRESCRIBED)
    _upsert_unit(m10_ct, "Class X CT & AI Assessment Guide", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md="Compulsory Class X CT & AI module.")

    c10_it = _upsert_course(
        slug="cbse-2026-class-10-it-402",
        board=Course.Board.CBSE,
        academic_year="2026-27",
        subject_area=Course.SubjectArea.IT,
        classification=Classification.SCHOOL_SELECTED,
        validation_status=ValidationStatus.VALIDATED,
        title="Information Technology (IT 402) — Class 10",
        grade=10,
        subject_code="CBSE-IT-402",
        language=Course.Language.GENERAL,
        description="Official Class X IT (402): Digital Documentation (Advanced), Electronic Spreadsheet (Advanced), DBMS, and Workplace Safety.",
        is_published=True,
        order=2,
    )
    courses["c10_it"] = c10_it
    Module.objects.filter(course=c10_it, title="IT (402) Syllabus Mapping (Pending Validation)").delete()
    for idx, (ch_title, ch_desc) in enumerate(
        [
            ("Digital Documentation (Advanced)", "Styles, working with images, templates, Table of Contents, and reviewing changes in LibreOffice Writer."),
            ("Electronic Spreadsheet (Advanced)", "Scenarios, Goal Seek, Solver, macros, linking spreadsheet data, and workbook collaboration in Calc."),
            ("Database Management System (DBMS)", "Relational data model, primary/foreign keys, tables, queries, forms, and reports in LibreOffice Base."),
            ("Maintain Health, Safety and Secure Working Environment", "Workplace hazards, electrical safety, accident prevention, and emergency procedures."),
        ],
        start=1,
    ):
        m = _upsert_module(
            c10_it,
            f"Unit {idx}: {ch_title}",
            idx,
            topic_group="IT 402 Units",
            classification=Classification.SCHOOL_SELECTED,
            validation_status=ValidationStatus.VALIDATED,
            description=ch_desc,
        )
        _upsert_unit(
            m,
            f"Notes: {ch_title}",
            1,
            stage=LessonUnit.Stage.LEARN,
            question_type=LessonUnit.QuestionType.CONCEPT,
            validation_status=ValidationStatus.VALIDATED,
            marks=0,
            content_md=f"## {ch_title}\n\n{ch_desc}",
        )

    c10_ai = _upsert_course(
        slug="cbse-2026-class-10-ai-417",
        board=Course.Board.CBSE,
        subject_area=Course.SubjectArea.AI,
        classification=Classification.SCHOOL_SELECTED,
        title="Artificial Intelligence (AI 417) — Class 10",
        grade=10,
        subject_code="CBSE-AI-417",
        language=Course.Language.PYTHON,
        description="Official Class X AI (417) units including Advanced Python.",
        is_published=True,
        order=3,
    )
    courses["c10_ai"] = c10_ai
    for idx, ch in enumerate(["AI Project Cycle", "Ethical Frameworks", "Modelling", "Model Evaluation", "Statistical Data", "Computer Vision", "NLP", "Advanced Python"], start=1):
        m = _upsert_module(c10_ai, f"Unit {idx}: {ch}", idx, topic_group="AI 417 Units", classification=Classification.SCHOOL_SELECTED)
        _upsert_unit(m, f"Notes: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {ch}")

    c10_ds = _upsert_course(
        slug="cbse-2026-class-10-ds-419",
        board=Course.Board.CBSE,
        subject_area=Course.SubjectArea.DS,
        classification=Classification.SCHOOL_SELECTED,
        title="Data Science (419) — Class 10",
        grade=10,
        subject_code="CBSE-DS-419",
        language=Course.Language.PYTHON,
        description="Official Class X Data Science (419) curriculum units.",
        is_published=True,
        order=4,
    )
    courses["c10_ds"] = c10_ds
    for idx, ch in enumerate(["Statistics", "Distributions", "Identifying Patterns", "Data Merging", "Ethics in Data Science"], start=1):
        m = _upsert_module(c10_ds, f"Unit {idx}: {ch}", idx, topic_group="DS 419 Units", classification=Classification.SCHOOL_SELECTED)
        _upsert_unit(m, f"Notes: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {ch}")

    # ======================================================================
    # CLASSES 11–12 — Senior Secondary Specialized Pathways
    # ======================================================================
    c11_cs = _upsert_course(
        slug="cbse-2026-class-11-cs-083",
        board=Course.Board.CBSE,
        subject_area=Course.SubjectArea.CS,
        classification=Classification.SCHOOL_SELECTED,
        exclusivity_group="XI_XII_CORE_COMPUTING",
        title="Computer Science (083) — Class 11",
        grade=11,
        subject_code="CBSE-CS-083",
        language=Course.Language.PYTHON,
        description="Official Class XI Computer Science (083). Students choose one of CS (083), IP (065), or IT (802).",
        is_published=True,
        order=1,
    )
    courses["c11_cs"] = c11_cs
    for idx, ch in enumerate(["Computer Systems", "Python", "Computational Thinking", "Society and Ethics"], start=1):
        m = _upsert_module(c11_cs, f"Unit {idx}: {ch}", idx, topic_group="CS 083 Units", classification=Classification.SCHOOL_SELECTED)
        _upsert_unit(m, f"Notes: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {ch}")

    c11_ip = _upsert_course(
        slug="cbse-2026-class-11-ip-065",
        board=Course.Board.CBSE,
        subject_area=Course.SubjectArea.IP,
        classification=Classification.SCHOOL_SELECTED,
        exclusivity_group="XI_XII_CORE_COMPUTING",
        title="Informatics Practices (065) — Class 11",
        grade=11,
        subject_code="CBSE-IP-065",
        language=Course.Language.SQL,
        description="Official Class XI Informatics Practices (065): Computer Systems, Python, NumPy, SQL, Emerging Trends.",
        is_published=True,
        order=2,
    )
    courses["c11_ip"] = c11_ip
    for idx, ch in enumerate(["Computer Systems", "Python", "NumPy", "SQL", "Emerging Trends"], start=1):
        m = _upsert_module(c11_ip, f"Unit {idx}: {ch}", idx, topic_group="IP 065 Units", classification=Classification.SCHOOL_SELECTED)
        _upsert_unit(m, f"Notes: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {ch}")

    c11_it = _upsert_course(
        slug="cbse-2026-class-11-it-802",
        board=Course.Board.CBSE,
        subject_area=Course.SubjectArea.IT,
        classification=Classification.SCHOOL_SELECTED,
        exclusivity_group="XI_XII_CORE_COMPUTING",
        title="Information Technology (802) — Class 11",
        grade=11,
        subject_code="CBSE-IT-802",
        language=Course.Language.JAVA,
        description="Official Class XI IT (802): Computer Organization, Networking, Office Tools, RDBMS, Java.",
        is_published=True,
        order=3,
    )
    courses["c11_it"] = c11_it
    for idx, ch in enumerate(["Computer Organization", "Networking", "Office Tools", "RDBMS", "Java"], start=1):
        m = _upsert_module(c11_it, f"Unit {idx}: {ch}", idx, topic_group="IT 802 Units", classification=Classification.SCHOOL_SELECTED)
        _upsert_unit(m, f"Notes: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {ch}")

    c11_ai = _upsert_course(
        slug="cbse-2026-class-11-ai-843",
        board=Course.Board.CBSE,
        subject_area=Course.SubjectArea.AI,
        classification=Classification.SCHOOL_SELECTED,
        title="Artificial Intelligence (843) — Class 11",
        grade=11,
        subject_code="CBSE-AI-843",
        language=Course.Language.PYTHON,
        description="Official Class XI AI (843): AI Foundations, Python, Data Literacy, ML, NLP, Capstone.",
        is_published=True,
        order=4,
    )
    courses["c11_ai"] = c11_ai
    for idx, ch in enumerate(["AI Foundations", "Python", "Data Literacy", "ML", "NLP", "Capstone"], start=1):
        m = _upsert_module(c11_ai, f"Unit {idx}: {ch}", idx, topic_group="AI 843 Units", classification=Classification.SCHOOL_SELECTED)
        _upsert_unit(m, f"Notes: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {ch}")

    c11_ds = _upsert_course(
        slug="cbse-2026-class-11-ds-844",
        board=Course.Board.CBSE,
        academic_year="2026-27",
        subject_area=Course.SubjectArea.DS,
        classification=Classification.SCHOOL_SELECTED,
        validation_status=ValidationStatus.VALIDATED,
        title="Data Science (844) — Class 11",
        grade=11,
        subject_code="CBSE-DS-844",
        language=Course.Language.PYTHON,
        description="Official Class XI Data Science (844): Ethics, Assessing Data, Forecasting, Randomization, RStudio.",
        is_published=True,
        order=5,
    )
    courses["c11_ds"] = c11_ds
    for idx, ch in enumerate(["Ethics", "Assessing Data", "Forecasting", "Randomization", "RStudio"], start=1):
        m = _upsert_module(c11_ds, f"Unit {idx}: {ch}", idx, topic_group="DS 844 Units", classification=Classification.SCHOOL_SELECTED, validation_status=ValidationStatus.VALIDATED)
        _upsert_unit(m, f"Notes: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, validation_status=ValidationStatus.VALIDATED, marks=0, content_md=f"## {ch}")

    # Class 12 Specialized Subjects
    c12_ip = _upsert_course(
        slug="cbse-2026-class-12-ip-065",
        board=Course.Board.CBSE,
        subject_area=Course.SubjectArea.IP,
        classification=Classification.SCHOOL_SELECTED,
        exclusivity_group="XI_XII_CORE_COMPUTING",
        title="Informatics Practices (065) — Class 12",
        grade=12,
        subject_code="CBSE-IP-065",
        language=Course.Language.SQL,
        description="Official Class XII IP (065): Pandas, Data Visualization, SQL, Networks, Societal Impacts.",
        is_published=True,
        order=2,
    )
    courses["c12_ip"] = c12_ip
    for idx, ch in enumerate(["Pandas", "Data Visualization", "SQL", "Networks", "Societal Impacts"], start=1):
        m = _upsert_module(c12_ip, f"Unit {idx}: {ch}", idx, topic_group="IP 065 Units", classification=Classification.SCHOOL_SELECTED)
        _upsert_unit(m, f"Notes: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {ch}")

    c12_it = _upsert_course(
        slug="cbse-2026-class-12-it-802",
        board=Course.Board.CBSE,
        subject_area=Course.SubjectArea.IT,
        classification=Classification.SCHOOL_SELECTED,
        exclusivity_group="XI_XII_CORE_COMPUTING",
        title="Information Technology (802) — Class 12",
        grade=12,
        subject_code="CBSE-IT-802",
        language=Course.Language.JAVA,
        description="Official Class XII IT (802): RDBMS, Web Applications, Java, Work Integrated Learning.",
        is_published=True,
        order=3,
    )
    courses["c12_it"] = c12_it
    for idx, ch in enumerate(["RDBMS", "Web Applications", "Java", "Work Integrated Learning"], start=1):
        m = _upsert_module(c12_it, f"Unit {idx}: {ch}", idx, topic_group="IT 802 Units", classification=Classification.SCHOOL_SELECTED)
        _upsert_unit(m, f"Notes: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, marks=0, content_md=f"## {ch}")

    c12_ai = _upsert_course(
        slug="cbse-2026-class-12-ai-843",
        board=Course.Board.CBSE,
        academic_year="2026-27",
        subject_area=Course.SubjectArea.AI,
        classification=Classification.SCHOOL_SELECTED,
        validation_status=ValidationStatus.VALIDATED,
        title="Artificial Intelligence (843) — Class 12",
        grade=12,
        subject_code="CBSE-AI-843",
        language=Course.Language.PYTHON,
        description="Official Class XII AI (843): Capstone Project, Model Lifecycle, and Storytelling Through Data.",
        is_published=True,
        order=4,
    )
    courses["c12_ai"] = c12_ai
    Module.objects.filter(course=c12_ai, title="Class XII AI (843) Handbook Mapping (Pending Validation)").delete()
    for idx, (ch_title, ch_desc) in enumerate(
        [
            ("Capstone Project", "Problem decomposition via Design Thinking, SDG alignment, data acquisition, and analytic approach."),
            ("Model Lifecycle", "Training, testing, overfitting/underfitting, bias-variance tradeoff, cross-validation, RMSE, and deployment."),
            ("Storytelling Through Data", "Data cleaning, visual exploration, and structured ethical narratives to communicate insights."),
        ],
        start=1,
    ):
        m = _upsert_module(
            c12_ai,
            f"Unit {idx}: {ch_title}",
            idx,
            topic_group="AI 843 Units",
            classification=Classification.SCHOOL_SELECTED,
            validation_status=ValidationStatus.VALIDATED,
            description=ch_desc,
        )
        _upsert_unit(
            m,
            f"Notes: {ch_title}",
            1,
            stage=LessonUnit.Stage.LEARN,
            question_type=LessonUnit.QuestionType.CONCEPT,
            validation_status=ValidationStatus.VALIDATED,
            marks=0,
            content_md=f"## {ch_title}\n\n{ch_desc}",
        )

    c12_ds = _upsert_course(
        slug="cbse-2026-class-12-ds-844",
        board=Course.Board.CBSE,
        academic_year="2026-27",
        subject_area=Course.SubjectArea.DS,
        classification=Classification.SCHOOL_SELECTED,
        validation_status=ValidationStatus.VALIDATED,
        title="Data Science (844) — Class 12",
        grade=12,
        subject_code="CBSE-DS-844",
        language=Course.Language.PYTHON,
        description="Official Class XII DS (844): Data Governance, EDA, Classification, Regression, Unsupervised Learning.",
        is_published=True,
        order=5,
    )
    courses["c12_ds"] = c12_ds
    for idx, ch in enumerate(["Data Governance", "EDA", "Classification", "Regression & Unsupervised Learning"], start=1):
        m = _upsert_module(c12_ds, f"Unit {idx}: {ch}", idx, topic_group="DS 844 Units", classification=Classification.SCHOOL_SELECTED, validation_status=ValidationStatus.VALIDATED)
        _upsert_unit(m, f"Notes: {ch}", 1, stage=LessonUnit.Stage.LEARN, question_type=LessonUnit.QuestionType.CONCEPT, validation_status=ValidationStatus.VALIDATED, marks=0, content_md=f"## {ch}")

    import_class6_ct_ai_bank(c6_ctai)

    return courses


CLASS6_CHAPTER_MODULE_MAP = {
    "Patterns in Mathematics": "CT 1: Patterns in Mathematics",
    "Lines and Angles": "CT 2: Lines and Angles",
    "Number Play": "CT 3: Number Play",
    "Data Handling and Presentation": "CT 4: Data Handling and Presentation",
    "Prime Time": "CT 5: Prime Time",
    "Perimeter and Area": "CT 6: Perimeter and Area",
    "Fractions": "CT 7: Fractions",
    "Playing with Constructions": "CT 8: Playing with Constructions",
    "Symmetry": "CT 9: Symmetry",
    "The Other Side of Zero": "CT 10: The Other Side of Zero",
    "Introduction to Artificial Intelligence and Everyday Examples": "AI 1: Introduction to AI and everyday examples",
    "Basic Data Concepts": "AI 2: Basic Data Concepts",
    "Simple Pattern Recognition and Decision Making": "AI 3: Simple Pattern Recognition and Decision Making",
    "Ethics and Digital Responsibility": "AI 4: Ethics and Digital Responsibility",
}


def import_class6_ct_ai_bank(c6_ctai: Course | None = None) -> int:
    """Import all 200 validated Class 6 CT&AI questions from CSV into chapter practice units."""
    csv_path = Path(__file__).resolve().parent / "data" / "cbse_2026_27_class6_ct_ai.csv"
    if not csv_path.exists():
        return 0

    if c6_ctai is None:
        c6_ctai = Course.objects.get(slug="cbse-2026-class-6-ct-ai")

    modules_by_title = {m.title: m for m in Module.objects.filter(course=c6_ctai)}
    grouped_rows: dict[str, list[dict]] = {}
    with open(csv_path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            grouped_rows.setdefault(row["Chapter"].strip(), []).append(row)

    kind_map = {
        "MCQ": AnalyseQuestion.QuestionKind.MCQ,
        "True/False": AnalyseQuestion.QuestionKind.TRUE_FALSE,
        "Scenario": AnalyseQuestion.QuestionKind.SCENARIO,
    }
    diff_map = {
        "Easy": Difficulty.EASY,
        "Medium": Difficulty.MEDIUM,
        "Hard": Difficulty.HARD,
    }
    letter_idx = {"A": 0, "B": 1, "C": 2, "D": 3}

    imported = 0
    for chapter_name, rows in grouped_rows.items():
        mod_title = CLASS6_CHAPTER_MODULE_MAP.get(chapter_name)
        mod = modules_by_title.get(mod_title) if mod_title else None
        if not mod:
            continue

        section = rows[0]["Section"].strip()
        unit_title = (
            f"{chapter_name} — Practice Quiz ({len(rows)} Qs)"
            if section == "Computational Thinking"
            else f"{chapter_name} — AI Practice Quiz ({len(rows)} Qs)"
        )
        total_marks = sum(int(r["Marks"] or 1) for r in rows)
        unit = _upsert_unit(
            mod,
            unit_title,
            5,
            stage=LessonUnit.Stage.ANALYSE,
            question_type=LessonUnit.QuestionType.MCQ,
            classification=Classification.OFFICIALLY_PRESCRIBED,
            difficulty=Difficulty.MEDIUM,
            marks=total_marks,
        )

        for order_idx, row in enumerate(rows, start=1):
            raw_opts = [row[f"Option {c}"].strip() for c in ("A", "B", "C", "D")]
            raw_ans_idx = letter_idx[row["Correct Answer"].strip()]
            options: list[str] = []
            mapped_correct = 0
            for idx, opt_text in enumerate(raw_opts):
                if opt_text:
                    if idx == raw_ans_idx:
                        mapped_correct = len(options)
                    options.append(opt_text)

            AnalyseQuestion.objects.update_or_create(
                external_id=row["Question ID"].strip(),
                defaults={
                    "lesson_unit": unit,
                    "order": order_idx,
                    "topic": row["Topic"].strip(),
                    "learning_outcome": row["Learning Outcome"].strip(),
                    "question_kind": kind_map.get(row["Question Type"].strip(), AnalyseQuestion.QuestionKind.MCQ),
                    "difficulty": diff_map.get(row["Difficulty"].strip(), Difficulty.EASY),
                    "marks": int(row["Marks"] or 1),
                    "suggested_time_secs": int(row["Suggested Time (seconds)"] or 60),
                    "prompt_md": row["Question"].strip(),
                    "options": options,
                    "correct_option": mapped_correct,
                    "explanation_md": row["Explanation"].strip(),
                    "source_mapping": row["Source Mapping"].strip(),
                    "review_status": row["Review Status"].strip(),
                },
            )
            imported += 1

    return imported
