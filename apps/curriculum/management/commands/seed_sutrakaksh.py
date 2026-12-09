"""Seed comprehensive Class 6-12 syllabus courses, question types, and classrooms."""
from __future__ import annotations

import json
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.assessments.models import LabTest, LabTestProblem
from apps.curriculum.cbse_2026_27 import seed_cbse_2026_27_curriculum
from apps.curriculum.models import (
    AnalyseQuestion,
    Classification,
    Course,
    LessonUnit,
    Module,
    Problem,
    TestCase,
)
from apps.schools.models import Classroom, School, StudentEnrollment


def _upsert_unit(
    module: Module,
    title: str,
    stage: str,
    question_type: str,
    order: int,
    content_md: str = "",
) -> LessonUnit:
    unit, _ = LessonUnit.objects.update_or_create(
        module=module,
        title=title,
        defaults={
            "stage": stage,
            "question_type": question_type,
            "order": order,
            "content_md": content_md,
        },
    )
    return unit


def _upsert_analyse_q(unit: LessonUnit, order: int, **defaults) -> AnalyseQuestion:
    q, _ = AnalyseQuestion.objects.update_or_create(
        lesson_unit=unit,
        order=order,
        defaults=defaults,
    )
    return q


def _upsert_problem(unit: LessonUnit, cases: list[dict], **defaults) -> Problem:
    prob, _ = Problem.objects.update_or_create(lesson_unit=unit, defaults=defaults)
    prob.test_cases.all().delete()
    for idx, tc in enumerate(cases, start=1):
        TestCase.objects.create(problem=prob, order=idx, **tc)
    return prob


class Command(BaseCommand):
    help = (
        "Seed Class 6-12 CBSE & enrichment courses and question banks. "
        "Pass --with-demo-users in local DEBUG mode to also create pilot accounts with generated passwords."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--with-demo-users",
            action="store_true",
            help="Create local pilot school and demo accounts with random generated passwords (DEBUG=True only).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        with_demo_users = bool(options.get("with_demo_users"))
        if with_demo_users and not settings.DEBUG:
            raise CommandError(
                "Refusing to create demo users when DEBUG=False. Create production users with createsuperuser."
            )

        User = get_user_model()

        # Seed official CBSE 2026-27 Master Curriculum (Classes 6-12) first
        cbse_courses = seed_cbse_2026_27_curriculum()

        # ------------------------------------------------------------------
        # Platform Enrichment & Practical Coding Tracks
        # ------------------------------------------------------------------
        c_html, _ = Course.objects.update_or_create(
            slug="class-6-html5-web",
            defaults={
                "title": "HTML5 Web Page Foundations (Enrichment)",
                "grade": 6,
                "subject_area": Course.SubjectArea.ENRICHMENT,
                "classification": Classification.PLATFORM_ENRICHMENT,
                "subject_code": "ENRICH-WEB-6",
                "language": Course.Language.HTML,
                "description": "Optional platform enrichment: build structured web pages (not mandatory CBSE exam syllabus).",
                "is_published": True,
                "order": 10,
            },
        )
        m_html, _ = Module.objects.update_or_create(
            course=c_html,
            title="Module 1: Document Structure & Tags",
            defaults={"order": 1, "classification": Classification.PLATFORM_ENRICHMENT, "topic_group": "Platform Enrichment"},
        )
        _upsert_unit(
            m_html,
            "HTML Tags & Headings",
            LessonUnit.Stage.LEARN,
            LessonUnit.QuestionType.CONCEPT,
            1,
            "## Building Blocks of HTML5\n\nUse `<h1>` for main titles, `<p>` for paragraphs, and `<a href=\"...\">` for hyperlinks.",
        )
        u_html_mcq = _upsert_unit(m_html, "HTML Tag Quiz", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.MCQ, 2)
        _upsert_analyse_q(
            u_html_mcq,
            1,
            question_kind=AnalyseQuestion.QuestionKind.MCQ,
            prompt_md="Which HTML tag creates a clickable hyperlink?",
            options=["<link>", "<a>", "<href>", "<url>"],
            correct_option=1,
            explanation_md="The anchor tag `<a href=\"...\">Text</a>` defines a hyperlink.",
        )
        u_html_flow = _upsert_unit(m_html, "DOM Tree Flow Diagram", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.FLOW_DIAGRAM, 3)
        _upsert_analyse_q(
            u_html_flow,
            1,
            question_kind=AnalyseQuestion.QuestionKind.FLOW_DIAGRAM,
            prompt_md="In this HTML DOM tree, which element is the **direct parent** of `<li>`?",
            diagram_mermaid="flowchart TD\n  HTML[html] --> BODY[body]\n  BODY --> H1[h1]\n  BODY --> UL[ul]\n  UL --> LI1[li: Python]\n  UL --> LI2[li: SQL]",
            options=["html", "body", "ul", "h1"],
            correct_option=2,
            explanation_md="List items (`<li>`) sit directly inside `<ul>` or `<ol>`.",
        )
        u_html_brain = _upsert_unit(m_html, "Brainstorm: Semantic HTML", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.BRAINSTORMING, 4)
        _upsert_analyse_q(
            u_html_brain,
            1,
            question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
            prompt_md="Why should a school website use semantic tags like `<header>`, `<nav>`, and `<main>` instead of only `<div>` tags?",
            expected_keywords=["accessibility|screen reader", "seo|search", "readability|structure|meaning"],
            sample_answer_md="Semantic tags improve **accessibility** for screen readers, help **SEO** search engines index sections accurately, and make code easier for developers to read.",
        )
        u_html_code = _upsert_unit(m_html, "Build Your School Notice Card", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 5)
        p_html = _upsert_problem(
            u_html_code,
            statement_md="Create an HTML page containing an `<h1>` heading with the text `SutraKaksh Lab`, a `<p>` paragraph, and an `<a>` link pointing to `https://ncert.nic.in`.",
            starter_code="<h1>SutraKaksh Lab</h1>\n<p>Welcome to our school coding lab.</p>\n<a href=\"https://ncert.nic.in\">NCERT Portal</a>",
            editorial_code="<h1>SutraKaksh Lab</h1>\n<p>Coding Lab</p>\n<a href=\"https://ncert.nic.in\">NCERT</a>",
            cases=[
                {"input_data": "", "expected_output": json.dumps({"tag": "h1", "text_contains": "SutraKaksh Lab"}), "is_sample": True},
                {"input_data": "", "expected_output": json.dumps([{"tag": "p", "min_count": 1}, {"tag": "a", "attr": "href", "attr_contains": "ncert.nic.in"}]), "is_sample": False},
            ],
        )
        u_html_code2 = _upsert_unit(m_html, "Create a Top-3 Coding Skills List", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 6)
        _upsert_problem(
            u_html_code2,
            statement_md="Create an unordered list (`<ul>`) with at least **3** `<li>` items listing your favourite subjects or coding skills.",
            starter_code="<h2>My Skills</h2>\n<ul>\n  <li>Python</li>\n  <li>HTML</li>\n  <li>SQL</li>\n</ul>",
            editorial_code="<ul><li>Python</li><li>HTML</li><li>SQL</li></ul>",
            cases=[
                {"input_data": "", "expected_output": json.dumps({"tag": "ul", "min_count": 1}), "is_sample": True},
                {"input_data": "", "expected_output": json.dumps({"tag": "li", "min_count": 3}), "is_sample": False},
            ],
        )

        # ------------------------------------------------------------------
        # 2. Class 7 — CSS3 Styling
        # ------------------------------------------------------------------
        c_css, _ = Course.objects.update_or_create(
            slug="class-7-css3-styling",
            defaults={
                "title": "CSS3 Styling & Box Model (Enrichment)",
                "grade": 7,
                "subject_area": Course.SubjectArea.ENRICHMENT,
                "classification": Classification.PLATFORM_ENRICHMENT,
                "subject_code": "ENRICH-CSS-7",
                "language": Course.Language.CSS,
                "description": "Optional platform enrichment: style web pages with selectors and colors.",
                "is_published": True,
                "order": 10,
            },
        )
        m_css, _ = Module.objects.update_or_create(
            course=c_css,
            title="Module 1: Selectors & Colors",
            defaults={"order": 1, "classification": Classification.PLATFORM_ENRICHMENT, "topic_group": "Platform Enrichment"},
        )
        _upsert_unit(m_css, "CSS Selectors & Box Model", LessonUnit.Stage.LEARN, LessonUnit.QuestionType.CONCEPT, 1, "## CSS Rules\n\nA CSS rule consists of a **selector** and a **declaration block**:\n```css\nh1 {\n  color: navy;\n}\n```")
        u_css_mcq = _upsert_unit(m_css, "CSS Specificity Quiz", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.MCQ, 2)
        _upsert_analyse_q(
            u_css_mcq,
            1,
            question_kind=AnalyseQuestion.QuestionKind.MCQ,
            prompt_md="Which CSS selector has the **highest** specificity?",
            options=["p", ".card", "#hero-title", "*"],
            correct_option=2,
            explanation_md="ID selectors (`#hero-title`) beat class (`.card`) and element (`p`) selectors.",
        )
        u_css_flow = _upsert_unit(m_css, "Cascade Resolution Flowchart", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.FLOW_DIAGRAM, 3)
        _upsert_analyse_q(
            u_css_flow,
            1,
            question_kind=AnalyseQuestion.QuestionKind.FLOW_DIAGRAM,
            prompt_md="Following the CSS cascade flowchart below, if `<p id='msg' style='color: green'>` matches `#msg { color: red; }`, what color wins?",
            diagram_mermaid="flowchart TD\n  A[Start Style Lookup] --> B{Inline style present?}\n  B -- Yes --> C[Use Inline Style]\n  B -- No --> D{ID selector match?}\n  D -- Yes --> E[Use ID Rule]\n  D -- No --> F[Use Class / Element Rule]",
            options=["green (inline style)", "red (ID selector)", "black (browser default)", "error"],
            correct_option=0,
            explanation_md="Inline styles override external/internal ID selectors unless `!important` is used.",
        )
        u_css_brain = _upsert_unit(m_css, "Brainstorm: Margin vs Padding", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.BRAINSTORMING, 4)
        _upsert_analyse_q(
            u_css_brain,
            1,
            question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
            prompt_md="When designing a button card, when should you use `padding` vs `margin`?",
            expected_keywords=["inside|inner|content", "outside|between|border"],
            sample_answer_md="Use **padding** for space *inside* the border around the text/content, and **margin** for space *outside* the border between neighbouring cards.",
        )
        u_css_code = _upsert_unit(m_css, "Style the Notice Banner", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 5)
        _upsert_problem(
            u_css_code,
            statement_md="Write CSS rules so `h1` has `color: blue` and `.card` has `padding: 16px`.",
            setup_sql="<h1 class='title'>Welcome</h1><div class='card'>Notice</div>",
            starter_code="h1 {\n  color: blue;\n}\n.card {\n  padding: 16px;\n}",
            editorial_code="h1 { color: blue; }\n.card { padding: 16px; }",
            cases=[
                {"input_data": "<h1 class='title'>Welcome</h1><div class='card'>Notice</div>", "expected_output": json.dumps({"selector": "h1", "property": "color", "value": "blue"}), "is_sample": True},
                {"input_data": "<h1 class='title'>Welcome</h1><div class='card'>Notice</div>", "expected_output": json.dumps({"selector": ".card", "property": "padding", "value": "16px"}), "is_sample": False},
            ],
        )

        # ------------------------------------------------------------------
        # 3. Class 8 — C Programming Basics
        # ------------------------------------------------------------------
        c_c, _ = Course.objects.update_or_create(
            slug="class-8-c-programming",
            defaults={
                "title": "C Programming Foundations (Enrichment)",
                "grade": 8,
                "subject_area": Course.SubjectArea.ENRICHMENT,
                "classification": Classification.PLATFORM_ENRICHMENT,
                "subject_code": "ENRICH-C-8",
                "language": Course.Language.C,
                "description": "Optional platform enrichment: learn variables, loops, and standard I/O in C.",
                "is_published": True,
                "order": 10,
            },
        )
        m_c, _ = Module.objects.update_or_create(
            course=c_c,
            title="Module 1: Loops & Arithmetic in C",
            defaults={"order": 1, "classification": Classification.PLATFORM_ENRICHMENT, "topic_group": "Platform Enrichment"},
        )
        _upsert_unit(m_c, "scanf() and printf() in C", LessonUnit.Stage.LEARN, LessonUnit.QuestionType.CONCEPT, 1, "## Input & Output in C\n```c\n#include <stdio.h>\nint main() {\n    int n;\n    scanf(\"%d\", &n);\n    printf(\"%d\", n * n);\n    return 0;\n}\n```")
        u_c_mcq = _upsert_unit(m_c, "C Format Specifier Quiz", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.MCQ, 2)
        _upsert_analyse_q(
            u_c_mcq,
            1,
            question_kind=AnalyseQuestion.QuestionKind.MCQ,
            prompt_md="Which format specifier is used in `scanf` to read an integer?",
            options=["%s", "%d", "%f", "%c"],
            correct_option=1,
            explanation_md="`%d` reads and prints signed decimal integers (`int`).",
        )
        u_c_flow = _upsert_unit(m_c, "Factorial Loop Flow Diagram", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.FLOW_DIAGRAM, 3)
        _upsert_analyse_q(
            u_c_flow,
            1,
            question_kind=AnalyseQuestion.QuestionKind.FLOW_DIAGRAM,
            prompt_md="Trace the factorial flowchart for `n = 4`. What value is printed at the end?",
            diagram_mermaid="flowchart TD\n  S[Start: fact=1, i=1] --> C{i <= n?}\n  C -- Yes --> U[fact = fact * i; i = i + 1]\n  U --> C\n  C -- No --> P[Print fact]",
            options=["10", "16", "24", "120"],
            correct_option=2,
            explanation_md="1 * 1 * 2 * 3 * 4 = 24.",
        )
        u_c_brain = _upsert_unit(m_c, "Brainstorm: Integer Overflow in C", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.BRAINSTORMING, 4)
        _upsert_analyse_q(
            u_c_brain,
            1,
            question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
            prompt_md="Why does `20!` (factorial of 20) produce a wrong negative/garbage value in a standard 32-bit `int` in C, and how would you fix it?",
            expected_keywords=["overflow|limit|32-bit", "long long|64-bit|unsigned"],
            sample_answer_md="A 32-bit `int` overflows around 2.14 billion (`13!` already overflows). Using `long long` or `unsigned long long` gives 64-bit range up to `20!`.",
        )
        u_c_code = _upsert_unit(m_c, "Factorial in C", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 5)
        _upsert_problem(
            u_c_code,
            statement_md="Read a non-negative integer `n` (`0 <= n <= 12`) and print `n!` (factorial of `n`).",
            starter_code="#include <stdio.h>\n\nint main() {\n    int n;\n    scanf(\"%d\", &n);\n    // Compute and print factorial\n    return 0;\n}\n",
            editorial_code="#include <stdio.h>\nint main() { int n; scanf(\"%d\", &n); long f = 1; for (int i = 2; i <= n; i++) f *= i; printf(\"%ld\", f); return 0; }",
            cases=[
                {"input_data": "4", "expected_output": "24", "is_sample": True},
                {"input_data": "0", "expected_output": "1", "is_sample": False},
                {"input_data": "6", "expected_output": "720", "is_sample": False},
            ],
        )

        # ------------------------------------------------------------------
        # 4. Class 9 — Python Programming Lab (CBSE AI 417)
        # ------------------------------------------------------------------
        c_py, _ = Course.objects.update_or_create(
            slug="class-9-ai-417-python",
            defaults={
                "title": "Artificial Intelligence (AI 417) — Class 9",
                "grade": 9,
                "subject_area": Course.SubjectArea.AI,
                "classification": Classification.SCHOOL_SELECTED,
                "subject_code": "CBSE-AI-417",
                "language": Course.Language.PYTHON,
                "description": "AI introduction, domains, project cycle, ethics, data literacy & introductory Python labs.",
                "is_published": True,
                "order": 3,
            },
        )
        m_py, _ = Module.objects.update_or_create(
            course=c_py,
            title="Module 1: Data Literacy & Introductory Python",
            defaults={"order": 1, "classification": Classification.SCHOOL_SELECTED, "topic_group": "AI 417 Units"},
        )
        _upsert_unit(
            m_py,
            "Loops & Accumulators in Python",
            LessonUnit.Stage.LEARN,
            LessonUnit.QuestionType.CONCEPT,
            1,
            "## Using `for` Loops & `range()`\n\n`range(1, n + 1)` generates integers from `1` through `n`.\n\n```python\ntotal = 0\nfor x in range(1, 6):\n    total += x\nprint(total)\n```",
        )
        u_py_mcq = _upsert_unit(m_py, "Trace the Loop Output (MCQ)", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.MCQ, 2)
        _upsert_analyse_q(
            u_py_mcq,
            1,
            question_kind=AnalyseQuestion.QuestionKind.MCQ,
            prompt_md="What will the following Python code print?",
            code_snippet="s = 0\nfor i in range(2, 7, 2):\n    s += i\nprint(s)",
            options=["6", "12", "14", "20"],
            correct_option=1,
            explanation_md="`range(2, 7, 2)` yields `2, 4, 6`. Their sum is `12`.",
        )
        u_py_flow = _upsert_unit(m_py, "Even Sum Flow Diagram", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.FLOW_DIAGRAM, 3)
        _upsert_analyse_q(
            u_py_flow,
            1,
            question_kind=AnalyseQuestion.QuestionKind.FLOW_DIAGRAM,
            prompt_md="Follow the flowchart when `N = 5`. How many times is `sum = sum + i` executed?",
            diagram_mermaid="flowchart TD\n  A[Start: i=1, sum=0] --> B{i <= N?}\n  B -- No --> E[Print sum]\n  B -- Yes --> C{i % 2 == 0?}\n  C -- Yes --> D[sum = sum + i]\n  C -- No --> F[i = i + 1]\n  D --> F\n  F --> B",
            options=["1 time", "2 times", "3 times", "5 times"],
            correct_option=1,
            explanation_md="Between 1 and 5, only `i = 2` and `i = 4` satisfy `i % 2 == 0`, so 2 times.",
        )
        u_py_brain = _upsert_unit(m_py, "Brainstorm: O(1) Formula vs Loop", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.BRAINSTORMING, 4)
        _upsert_analyse_q(
            u_py_brain,
            1,
            question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
            prompt_md="If `N = 100,000,000`, a Python `for` loop takes several seconds. How can you compute the sum of all even numbers up to `N` instantaneously without a loop?",
            expected_keywords=["formula|arithmetic|ap|math", "k|n // 2|constant|o(1)"],
            sample_answer_md="Let `k = N // 2` (count of even numbers). Using the arithmetic progression formula, the sum is `k * (k + 1)` in **O(1)** constant time.",
        )
        u_py_code = _upsert_unit(m_py, "Sum of Even Numbers up to N", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 5)
        p_py = _upsert_problem(
            u_py_code,
            statement_md="Given a positive integer `N` from standard input, print the sum of all **even** integers from `1` to `N` (inclusive).",
            starter_code="n = int(input())\n# Write your solution here\n",
            editorial_code="n = int(input())\nprint(sum(i for i in range(2, n + 1, 2)))",
            cases=[
                {"input_data": "6", "expected_output": "12", "is_sample": True, "marks_weight": 1},
                {"input_data": "1", "expected_output": "0", "is_sample": False, "marks_weight": 1},
                {"input_data": "10", "expected_output": "30", "is_sample": False, "marks_weight": 2},
            ],
        )
        u_py_code2 = _upsert_unit(m_py, "Check Prime Number", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 6)
        _upsert_problem(
            u_py_code2,
            statement_md="Read an integer `n` (`n >= 1`). Print `PRIME` if `n` is a prime number, otherwise print `NOT PRIME`.",
            starter_code="n = int(input())\n# Print PRIME or NOT PRIME\n",
            editorial_code="n = int(input())\nprint('PRIME' if n > 1 and all(n % i != 0 for i in range(2, int(n**0.5) + 1)) else 'NOT PRIME')",
            cases=[
                {"input_data": "7", "expected_output": "PRIME", "is_sample": True},
                {"input_data": "1", "expected_output": "NOT PRIME", "is_sample": False},
                {"input_data": "15", "expected_output": "NOT PRIME", "is_sample": False},
            ],
        )
        u_py_code3 = _upsert_unit(m_py, "Reverse a Number", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 7)
        _upsert_problem(
            u_py_code3,
            statement_md="Read a positive integer `n` and print its digits in reverse order (as an integer, without leading zeros).",
            starter_code="n = int(input())\n# Print reversed integer\n",
            editorial_code="n = int(input())\nprint(int(str(n)[::-1]))",
            cases=[
                {"input_data": "1234", "expected_output": "4321", "is_sample": True},
                {"input_data": "500", "expected_output": "5", "is_sample": False},
            ],
        )

        # ------------------------------------------------------------------
        # 5. Class 10 — C++ Problem Solving
        # ------------------------------------------------------------------
        c_cpp, _ = Course.objects.update_or_create(
            slug="class-10-cpp-algorithms",
            defaults={
                "title": "C++ Problem Solving & STL (Enrichment)",
                "grade": 10,
                "subject_area": Course.SubjectArea.ENRICHMENT,
                "classification": Classification.PLATFORM_ENRICHMENT,
                "subject_code": "ENRICH-CPP-10",
                "language": Course.Language.CPP,
                "description": "Optional platform enrichment: strings, arrays, and algorithmic thinking in C++.",
                "is_published": True,
                "order": 10,
            },
        )
        m_cpp, _ = Module.objects.update_or_create(
            course=c_cpp,
            title="Module 1: Strings & Arrays in C++",
            defaults={"order": 1, "classification": Classification.PLATFORM_ENRICHMENT, "topic_group": "Platform Enrichment"},
        )
        _upsert_unit(m_cpp, "std::string and cin/cout", LessonUnit.Stage.LEARN, LessonUnit.QuestionType.CONCEPT, 1, "## Strings in C++\n```cpp\n#include <iostream>\n#include <string>\nusing namespace std;\n```")
        u_cpp_mcq = _upsert_unit(m_cpp, "C++ Vector & Reference Quiz", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.MCQ, 2)
        _upsert_analyse_q(
            u_cpp_mcq,
            1,
            question_kind=AnalyseQuestion.QuestionKind.MCQ,
            prompt_md="Why do we pass a large `vector<int>& v` by reference (`&`) to a C++ function?",
            options=["To sort it automatically", "To avoid copying the entire vector", "Because C++ forbids value parameters", "To convert it to a string"],
            correct_option=1,
            explanation_md="Passing by reference avoids an O(N) copy of the vector.",
        )
        u_cpp_flow = _upsert_unit(m_cpp, "Two-Pointer Palindrome Flow", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.FLOW_DIAGRAM, 3)
        _upsert_analyse_q(
            u_cpp_flow,
            1,
            question_kind=AnalyseQuestion.QuestionKind.FLOW_DIAGRAM,
            prompt_md="In this two-pointer palindrome check, what happens when `s[l] != s[r]`?",
            diagram_mermaid="flowchart TD\n  S[l=0, r=len-1] --> C{l < r?}\n  C -- No --> Y[Print YES]\n  C -- Yes --> M{s[l] == s[r]?}\n  M -- Yes --> U[l++, r--] --> C\n  M -- No --> N[Print NO & Stop]",
            options=["Increment l and continue", "Print NO and stop immediately", "Reverse the string", "Print YES"],
            correct_option=1,
            explanation_md="A single mismatch proves the string is not a palindrome, so we stop immediately.",
        )
        u_cpp_brain = _upsert_unit(m_cpp, "Brainstorm: Linear vs Binary Search", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.BRAINSTORMING, 4)
        _upsert_analyse_q(
            u_cpp_brain,
            1,
            question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
            prompt_md="When searching for a roll number in 1,000,000 student records, why is Binary Search dramatically faster than Linear Search, and what prerequisite must hold?",
            expected_keywords=["sorted|order", "half|divide|log", "linear|o(n)"],
            sample_answer_md="The array must be **sorted** first. Binary search cuts the search space in **half** each step (`O(log N)` ~20 checks) versus Linear Search (`O(N)` up to 1,000,000 checks).",
        )
        u_cpp_code = _upsert_unit(m_cpp, "Count Vowels in C++", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 5)
        _upsert_problem(
            u_cpp_code,
            statement_md="Read a single lowercase word from `cin` and print the total number of vowels (`a, e, i, o, u`) in it.",
            starter_code="#include <iostream>\n#include <string>\nusing namespace std;\n\nint main() {\n    string s;\n    cin >> s;\n    // Count vowels and print\n    return 0;\n}\n",
            editorial_code="#include <iostream>\n#include <string>\nusing namespace std;\nint main(){ string s; cin>>s; int c=0; for(char ch:s){ if(ch=='a'||ch=='e'||ch=='i'||ch=='o'||ch=='u') c++; } cout<<c; return 0; }",
            cases=[
                {"input_data": "education", "expected_output": "5", "is_sample": True},
                {"input_data": "rhythm", "expected_output": "0", "is_sample": False},
                {"input_data": "sutrakaksh", "expected_output": "3", "is_sample": False},
            ],
        )

        # ------------------------------------------------------------------
        # 6. Class 11 — SQL Databases (CBSE CS 083 / IP 065)
        # ------------------------------------------------------------------
        c_sql, _ = Course.objects.update_or_create(
            slug="class-11-cs-sql-lab",
            defaults={
                "title": "Database Queries with SQL Lab (CS 083 / IP 065)",
                "grade": 11,
                "subject_area": Course.SubjectArea.IP,
                "classification": Classification.SCHOOL_SELECTED,
                "subject_code": "CBSE-SQL-11",
                "language": Course.Language.SQL,
                "description": "Auto-evaluated SELECT, WHERE, ORDER BY, and aggregate SQL queries for Class 11.",
                "is_published": True,
                "order": 6,
            },
        )
        m_sql, _ = Module.objects.update_or_create(
            course=c_sql,
            title="Module 1: SELECT & Filtering",
            defaults={"order": 1, "classification": Classification.SCHOOL_SELECTED, "topic_group": "SQL Practicals"},
        )
        _upsert_unit(m_sql, "SQL SELECT, WHERE & ORDER BY", LessonUnit.Stage.LEARN, LessonUnit.QuestionType.CONCEPT, 1, "## Querying Relational Tables\n```sql\nSELECT name, marks FROM students WHERE marks >= 80 ORDER BY marks DESC;\n```")
        u_sql_mcq = _upsert_unit(m_sql, "SQL Clause Order Quiz", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.MCQ, 2)
        _upsert_analyse_q(
            u_sql_mcq,
            1,
            question_kind=AnalyseQuestion.QuestionKind.MCQ,
            prompt_md="Which SQL clause is used to filter **grouped** aggregate results like `AVG(marks) > 85`?",
            options=["WHERE", "HAVING", "ORDER BY", "DISTINCT"],
            correct_option=1,
            explanation_md="`WHERE` filters individual rows before grouping; `HAVING` filters groups after `GROUP BY`.",
        )
        u_sql_flow = _upsert_unit(m_sql, "SQL Execution Pipeline Diagram", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.FLOW_DIAGRAM, 3)
        _upsert_analyse_q(
            u_sql_flow,
            1,
            question_kind=AnalyseQuestion.QuestionKind.FLOW_DIAGRAM,
            prompt_md="According to the SQL engine's logical execution pipeline below, which step runs **first**?",
            diagram_mermaid="flowchart LR\n  FROM[1. FROM] --> WHERE[2. WHERE] --> GROUP[3. GROUP BY] --> SELECT[4. SELECT] --> ORDER[5. ORDER BY]",
            options=["SELECT", "WHERE", "FROM", "ORDER BY"],
            correct_option=2,
            explanation_md="SQL resolves the source table in `FROM` first, which is why column aliases defined in `SELECT` cannot be used in `WHERE`.",
        )
        u_sql_brain = _upsert_unit(m_sql, "Brainstorm: Primary Key & Indexing", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.BRAINSTORMING, 4)
        _upsert_analyse_q(
            u_sql_brain,
            1,
            question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
            prompt_md="Why should `roll_number` or `admission_id` be marked as a `PRIMARY KEY` instead of `student_name` in a school database?",
            expected_keywords=["unique|duplicate", "null|not null", "identify|fast|index"],
            sample_answer_md="Two students can share the same name. A `PRIMARY KEY` guarantees **uniqueness** and **NOT NULL**, and creates an **index** for fast lookups.",
        )
        u_sql_code = _upsert_unit(m_sql, "Top Scoring Students Query", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 5)
        setup_sql = (
            "CREATE TABLE students (roll INT, name TEXT, marks INT);\n"
            "INSERT INTO students VALUES (1, 'Aarav', 92), (2, 'Diya', 78), (3, 'Kabir', 95);"
        )
        _upsert_problem(
            u_sql_code,
            statement_md="Write an SQL query to select `name` and `marks` of students who scored **more than 80**, ordered by `marks` descending.",
            starter_code="SELECT name, marks\nFROM students\nWHERE marks > 80\nORDER BY marks DESC;",
            setup_sql=setup_sql,
            editorial_code="SELECT name, marks FROM students WHERE marks > 80 ORDER BY marks DESC;",
            cases=[
                {
                    "input_data": "",
                    "expected_output": json.dumps({"columns": ["name", "marks"], "rows": [["Kabir", 95], ["Aarav", 92]]}),
                    "is_sample": True,
                },
                {
                    "input_data": "INSERT INTO students VALUES (4, 'Meera', 88);",
                    "expected_output": json.dumps({"columns": ["name", "marks"], "rows": [["Kabir", 95], ["Aarav", 92], ["Meera", 88]]}),
                    "is_sample": False,
                },
            ],
        )

        # ------------------------------------------------------------------
        # 7. Class 12 — MongoDB NoSQL Lab
        # ------------------------------------------------------------------
        c_mongo, _ = Course.objects.update_or_create(
            slug="class-12-mongodb-nosql",
            defaults={
                "title": "MongoDB NoSQL Queries & Documents (Enrichment)",
                "grade": 12,
                "subject_area": Course.SubjectArea.ENRICHMENT,
                "classification": Classification.PLATFORM_ENRICHMENT,
                "subject_code": "ENRICH-NOSQL-12",
                "language": Course.Language.MONGODB,
                "description": "Optional platform enrichment: query JSON document collections with find(), filters, and sort().",
                "is_published": True,
                "order": 10,
            },
        )
        m_mongo, _ = Module.objects.update_or_create(
            course=c_mongo,
            title="Module 1: Document Queries (MQL)",
            defaults={"order": 1, "classification": Classification.PLATFORM_ENRICHMENT, "topic_group": "Platform Enrichment"},
        )
        _upsert_unit(m_mongo, "Documents, Collections & find()", LessonUnit.Stage.LEARN, LessonUnit.QuestionType.CONCEPT, 1, "## MongoDB Query Language\n```js\ndb.students.find({ marks: { $gte: 85 } }, { name: 1, _id: 0 }).sort({ marks: -1 })\n```")
        u_mongo_mcq = _upsert_unit(m_mongo, "MongoDB Operators Quiz", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.MCQ, 2)
        _upsert_analyse_q(
            u_mongo_mcq,
            1,
            question_kind=AnalyseQuestion.QuestionKind.MCQ,
            prompt_md="In MongoDB, what does `{ _id: 0, name: 1 }` do in the second argument of `find()`?",
            options=["Sorts by name descending", "Shows only `name` and hides `_id`", "Deletes `_id` from database", "Counts documents"],
            correct_option=1,
            explanation_md="Projection `1` includes a field and `_id: 0` suppresses the default `_id` field.",
        )
        u_mongo_flow = _upsert_unit(m_mongo, "MongoDB Query Pipeline Flow", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.FLOW_DIAGRAM, 3)
        _upsert_analyse_q(
            u_mongo_flow,
            1,
            question_kind=AnalyseQuestion.QuestionKind.FLOW_DIAGRAM,
            prompt_md="If `students` has 5 docs, 3 have `marks >= 80`, and we run `.find({marks: {$gte: 80}}).sort({marks: -1}).limit(2)`, how many docs return?",
            diagram_mermaid="flowchart LR\n  COL[5 Docs] --> FILT[Filter marks >= 80: 3 Docs] --> SORT[Sort Desc] --> LIM[Limit 2] --> OUT[Output]",
            options=["5", "3", "2", "1"],
            correct_option=2,
            explanation_md="`.limit(2)` caps the sorted matching cursor to 2 documents.",
        )
        u_mongo_brain = _upsert_unit(m_mongo, "Brainstorm: SQL vs MongoDB", LessonUnit.Stage.ANALYSE, LessonUnit.QuestionType.BRAINSTORMING, 4)
        _upsert_analyse_q(
            u_mongo_brain,
            1,
            question_kind=AnalyseQuestion.QuestionKind.BRAINSTORMING,
            prompt_md="When building an EdTech app where different quizzes have varying metadata fields, why might a document database like MongoDB be preferred over rigid SQL tables?",
            expected_keywords=["schema|flexible|schemaless", "json|document|nested", "sql|table|join"],
            sample_answer_md="MongoDB stores **flexible JSON documents** without a fixed **schema**, allowing nested quiz payloads without complex SQL table migrations or joins.",
        )
        u_mongo_code = _upsert_unit(m_mongo, "Query High-Scoring Students in MongoDB", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 5)
        mongo_seed = json.dumps(
            {
                "students": [
                    {"_id": 1, "name": "Aarav", "marks": 92},
                    {"_id": 2, "name": "Diya", "marks": 78},
                    {"_id": 3, "name": "Kabir", "marks": 95},
                ]
            },
            indent=2,
        )
        _upsert_problem(
            u_mongo_code,
            statement_md="Write a MongoDB query on `db.students` to find students with `marks` greater than `80`, projecting only `name` and `marks` (excluding `_id`), sorted by `marks` descending.",
            setup_sql=mongo_seed,
            starter_code='db.students.find({"marks": {"$gt": 80}}, {"name": 1, "marks": 1, "_id": 0}).sort({"marks": -1})',
            editorial_code='db.students.find({"marks": {"$gt": 80}}, {"name": 1, "marks": 1, "_id": 0}).sort({"marks": -1})',
            cases=[
                {
                    "input_data": mongo_seed,
                    "expected_output": json.dumps([{"name": "Kabir", "marks": 95}, {"name": "Aarav", "marks": 92}]),
                    "is_sample": True,
                }
            ],
        )
        u_mongo_code2 = _upsert_unit(m_mongo, "Count Distinction Students in MongoDB", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 6)
        _upsert_problem(
            u_mongo_code2,
            statement_md="Use `db.students.countDocuments(...)` to count how many students scored `90` or above (`$gte`).",
            setup_sql=mongo_seed,
            starter_code='db.students.countDocuments({"marks": {"$gte": 90}})',
            editorial_code='db.students.countDocuments({"marks": {"$gte": 90}})',
            cases=[
                {
                    "input_data": mongo_seed,
                    "expected_output": json.dumps({"count": 2}),
                    "is_sample": True,
                }
            ],
        )
        u_mongo_code3 = _upsert_unit(m_mongo, "Top 1 Highest Scorer (Limit 1)", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 7)
        _upsert_problem(
            u_mongo_code3,
            statement_md="Query `db.students` to return only the **single top scorer's** `name` (without `_id`), sorted by `marks` descending and `.limit(1)`.",
            setup_sql=mongo_seed,
            starter_code='db.students.find({}, {"name": 1, "_id": 0}).sort({"marks": -1}).limit(1)',
            editorial_code='db.students.find({}, {"name": 1, "_id": 0}).sort({"marks": -1}).limit(1)',
            cases=[
                {
                    "input_data": mongo_seed,
                    "expected_output": json.dumps([{"name": "Kabir"}]),
                    "is_sample": True,
                }
            ],
        )

        # Class 12 — Computer Science (083) Python Board Practicals
        c12_py, _ = Course.objects.update_or_create(
            slug="class-12-cs-083-python",
            defaults={
                "title": "Computer Science (083) — Class 12",
                "grade": 12,
                "subject_area": Course.SubjectArea.CS,
                "classification": Classification.SCHOOL_SELECTED,
                "exclusivity_group": "XI_XII_CORE_COMPUTING",
                "subject_code": "CBSE-CS-083",
                "language": Course.Language.PYTHON,
                "description": "Official Class XII CS (083): Functions, File Handling, Stack, Networks, DBMS.",
                "is_published": True,
                "order": 1,
            },
        )
        m12_py, _ = Module.objects.update_or_create(
            course=c12_py,
            title="Unit 1: Functions, File Handling & Lists",
            defaults={"order": 1, "classification": Classification.SCHOOL_SELECTED, "topic_group": "CS 083 Units"},
        )
        u12_py1 = _upsert_unit(m12_py, "Second Largest Element in a List", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 1)
        _upsert_problem(
            u12_py1,
            statement_md="Read space-separated integers on one line and print the **second largest distinct** integer.",
            input_format_md="Single line containing space-separated integers (`N >= 2` distinct values).",
            output_format_md="Single integer representing the second largest distinct number.",
            constraints_md="`2 <= len(nums) <= 10^4`, `-10^6 <= nums[i] <= 10^6`",
            marks=5,
            starter_code="nums = list(map(int, input().split()))\n# Print second largest distinct number\n",
            editorial_code="nums = sorted(set(map(int, input().split())))\nprint(nums[-2])",
            cases=[
                {"input_data": "10 40 30 40 20", "expected_output": "30", "is_sample": True},
                {"input_data": "5 9 1 7", "expected_output": "7", "is_sample": False},
            ],
        )
        u12_py2 = _upsert_unit(m12_py, "Word Frequency Counter", LessonUnit.Stage.DESIGN, LessonUnit.QuestionType.CODING, 2)
        _upsert_problem(
            u12_py2,
            statement_md="Read a line of lowercase words and print each unique word sorted alphabetically as `word:count` on separate lines.",
            input_format_md="A single line of space-separated lowercase words.",
            output_format_md="Lines formatted as `word:count` sorted alphabetically.",
            constraints_md="`1 <= words <= 1000`",
            marks=5,
            starter_code="words = input().split()\n# Print sorted word:count pairs\n",
            editorial_code="from collections import Counter\nc = Counter(input().split())\nfor w in sorted(c):\n    print(f'{w}:{c[w]}')",
            cases=[
                {"input_data": "code learn code design", "expected_output": "code:2\ndesign:1\nlearn:1", "is_sample": True},
                {"input_data": "py sql py", "expected_output": "py:2\nsql:1", "is_sample": False},
            ],
        )

        if not with_demo_users:
            self.stdout.write(
                self.style.SUCCESS(
                    "Seeded SutraKaksh Class 6-12 syllabus and question banks "
                    "(no user accounts created; run `createsuperuser` for admin access)."
                )
            )
            return

        # ------------------------------------------------------------------
        # Optional Local Dev Pilot School, Classrooms & Generated Demo Accounts
        # ------------------------------------------------------------------
        admin_user, admin_created = User.objects.get_or_create(
            username="admin",
            defaults={"role": User.Role.SUPERADMIN, "is_staff": True, "is_superuser": True},
        )
        admin_pw = secrets.token_urlsafe(10) if admin_created else "(existing — unchanged)"
        if admin_created:
            admin_user.set_password(admin_pw)
            admin_user.save()

        school, _ = School.objects.update_or_create(
            code="dps",
            defaults={
                "name": "Delhi Public School (Pilot)",
                "board": School.Board.CBSE,
                "plan": School.Plan.PILOT,
                "is_active": True,
                "default_class_capacity": 50,
                "max_students": None,
            },
        )
        teacher, teacher_created = User.objects.get_or_create(
            username="teacher_dps",
            defaults={"role": User.Role.TEACHER, "school": school},
        )
        teacher_pw = secrets.token_urlsafe(10) if teacher_created else "(existing — unchanged)"
        if teacher_created:
            teacher.set_password(teacher_pw)
            teacher.save()

        grade_courses_map = {
            6: [cbse_courses["c6_ctai"], cbse_courses["c6_kb"], c_html],
            7: [cbse_courses["c7_ctai"], cbse_courses["c7_kb"], c_css],
            8: [cbse_courses["c8_ctai"], c_c],
            9: [cbse_courses["c9_ctai"], cbse_courses["c9_it"], c_py],
            10: [cbse_courses["c10_ctai"], cbse_courses["c10_it"], cbse_courses["c10_ai"], cbse_courses["c10_ds"], c_cpp],
            11: [cbse_courses["c11_cs"], cbse_courses["c11_ip"], cbse_courses["c11_it"], cbse_courses["c11_ai"], cbse_courses["c11_ds"], c_sql],
            12: [c12_py, cbse_courses["c12_ip"], cbse_courses["c12_it"], cbse_courses["c12_ai"], cbse_courses["c12_ds"], c_mongo],
        }
        cls9 = None
        for grade, g_courses in grade_courses_map.items():
            for sec in ("A", "B"):
                cls_obj, _ = Classroom.objects.get_or_create(
                    school=school,
                    grade=grade,
                    section=sec,
                    academic_year="2026-27",
                    defaults={"teacher": teacher},
                )
                cls_obj.courses.set(g_courses)
                if grade == 9 and sec == "A":
                    cls9 = cls_obj

        student_creds = []
        for roll in range(1, 4):
            seat = f"DPS-9A-{roll:02d}"
            stu, stu_created = User.objects.get_or_create(
                username=seat,
                defaults={"role": User.Role.STUDENT, "school": school},
            )
            stu_pw = secrets.token_urlsafe(10) if stu_created else "(existing — unchanged)"
            if stu_created:
                stu.set_password(stu_pw)
                stu.save()
            StudentEnrollment.objects.get_or_create(
                classroom=cls9,
                student=stu,
                defaults={"seat_code": seat, "roll_number": roll},
            )
            student_creds.append(f"  Student: {seat} / {stu_pw}")

        now = timezone.now()
        test, test_created = LabTest.objects.get_or_create(
            classroom=cls9,
            title="Class 9 Python & Web Diagnostic Lab Test",
            defaults={
                "starts_at": now - timedelta(hours=1),
                "ends_at": now + timedelta(days=7),
                "duration_mins": 40,
                "created_by": teacher,
            },
        )
        if test_created:
            LabTestProblem.objects.create(lab_test=test, problem=p_py, max_marks=10, order=1)
            LabTestProblem.objects.create(lab_test=test, problem=p_html, max_marks=10, order=2)

        self.stdout.write(
            self.style.SUCCESS(
                "Seeded SutraKaksh Class 6-12 syllabus + local demo accounts!\n"
                f"  Admin:   admin / {admin_pw}\n"
                f"  Teacher: teacher_dps / {teacher_pw}\n"
                + "\n".join(student_creds)
            )
        )
