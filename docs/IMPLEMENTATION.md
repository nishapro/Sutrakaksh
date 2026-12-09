# SutraKaksh — Full Implementation Documentation

**SutraKaksh** is an automated coding, database, and web-lab platform for Indian schools (**Classes 6–12**, CBSE/NEP 2020 & ICSE aligned), modeled on a structured **i-Learn → i-Analyse → i-Design → Auto-Evaluate** workflow.

---

## 1. System Architecture

```text
+-------------------------------------------------------------------------+
|                        BROWSER (School Lab PC)                          |
|  - Django Templates + HTMX + Tailwind CSS + Monaco Editor               |
|  - Pyodide (WebAssembly): in-browser Python "Run Code" (0 server load)  |
|  - Sandboxed <iframe srcdoc>: live HTML5 / CSS3 preview                 |
|  - Mermaid.js: visual Flow-Diagram rendering                            |
+------------------------+------------------------+-----------------------+
                         | HTTPS / Form POST      | HTMX Poll / Beacon
                         v                        v
+-------------------------------------------------------------------------+
|                   DJANGO 5 APP (Python 3.13 / Gunicorn)                 |
|  - apps.accounts    : Custom User, RBAC, SchoolScopedMixin              |
|  - apps.schools     : School, Classroom (6-12), DPDP-safe Seat Codes    |
|  - apps.curriculum  : Courses, Modules, Units, CMS, Student Dashboard   |
|  - apps.labs        : Submissions, Hint API, Async Grading Tasks        |
|  - apps.assessments : Timed Lab Tests, Tab-Switch Proctor, XLSX Export  |
+------------+----------------------------------------+-------------------+
             | async_task()                           | ORM Read / Write
             v                                        v
+--------------------------------+      +---------------------------------+
|  ASYNC WORKER (django-q2)      |      |  DATABASE                       |
|  - ORM broker (no Redis req'd) |----->|  - PostgreSQL 16 (Docker/Prod)  |
|  - Sync mode via Q_SYNC=1      |      |  - SQLite fallback (Local Dev)  |
+------------+-------------------+      +---------------------------------+
             |
             +--> Python / C / C++ : Judge0 CE (Prod) or LocalSubprocess (Dev)
             +--> SQL              : SQLEvaluator (in-memory SQLite + timeout)
             +--> MongoDB          : MongoEvaluator (in-memory MQL engine)
             +--> HTML5 / CSS3     : WebEvaluator (HTMLParser + CSS matcher)
             +--> Brainstorming    : evaluate_brainstorm_response (rubric)
```

---

## 2. Project Directory Structure

```text
/Users/213047/Downloads/code/
├── config/
│   ├── settings/
│   │   ├── base.py          # Shared Django settings, DB fallback, django-q2, Runner config
│   │   ├── local.py         # Dev settings (DEBUG=True, optional Q_SYNC=1)
│   │   └── prod.py          # Production settings (WhiteNoise, HTTPS/CSRF cookies)
│   ├── urls.py              # Root URL router
│   ├── wsgi.py / asgi.py
├── apps/
│   ├── accounts/            # Custom User model, Login/Logout, Role & SchoolScopedMixin
│   ├── schools/             # School, Classroom, StudentEnrollment, Seat-Code generator
│   ├── curriculum/          # Course, Module, LessonUnit, AnalyseQuestion, Problem, TestCase
│   │   └── management/commands/seed_sutrakaksh.py
│   ├── labs/                # Submission, TestCaseResult, BrainstormResponse, UnitProgress, tasks
│   └── assessments/         # LabTest, LabTestProblem, LabTestAttempt, Teacher & Export views
├── services/
│   ├── normalizer.py        # Whitespace/newline output normalizer
│   ├── judge0_client.py     # Judge0Backend (Prod) & LocalSubprocessBackend (Dev: Py/C/C++)
│   ├── sql_evaluator.py     # Ephemeral :memory: SQLite sandbox with progress-handler timeout
│   ├── mongo_evaluator.py   # In-memory MongoDB MQL query evaluator
│   ├── web_evaluator.py     # HTML5 DOM & CSS3 selector/property assertion grader
│   ├── brainstorm_evaluator.py # Concept-keyword rubric scorer for Brainstorming answers
│   └── ai_hint.py           # Optional OpenAI/Gemini Socratic hints + offline fallback
├── templates/
│   ├── base.html
│   ├── accounts/login.html
│   ├── student/             # courses.html, dashboard.html, learn.html, analyse.html, workspace.html
│   ├── assessments/         # lab_test.html
│   └── teacher/             # dashboard.html, classroom_analytics.html, lab_test_form.html
├── static/js/
│   ├── pyodide_runner.js    # In-browser Python execution mocking stdin/stdout
│   └── exam_proctor.js      # Countdown timer, tab-switch beacon, copy/paste lock
├── tests/
│   ├── test_services.py     # Standalone unittest suite for all evaluators & backends
│   └── test_django_flows.py # Django integration tests (RBAC, redaction, dashboards, XLSX)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

---

## 3. Data Models & Multi-Tenancy

### A. Accounts & Schools (`apps/accounts`, `apps/schools`)
- **`User(AbstractUser)`**: Adds `role` (`SUPERADMIN`, `SCHOOL_ADMIN`, `TEACHER`, `STUDENT`) and `school` FK.
- **`School`**: `name`, `code` (unique slug), `board` (`CBSE`, `ICSE`, `STATE`), `plan` (`PILOT`, `STANDARD`, `PRO`), `is_active`, `active_until`, `default_class_capacity` (defaults to `50`), and optional school-wide `max_students`. `has_active_access` verifies both `is_active` and `active_until`.
- **`Classroom`**: `school`, `grade` (`6..12`), `section`, `academic_year`, `max_students` (defaults to `50`; adjustable anytime by teacher/admin), `teacher`, and `courses` (M2M to `Course`).
- **`StudentEnrollment`**: Links a `User` (either a real registered student via `/accounts/register/` or a pseudonymous seat-code pilot account) to a `Classroom` with a unique `seat_code` and `roll_number`.
  - **Real User Registration**: `register_real_student()` in `apps/schools/services.py` verifies `school.has_active_access` and per-class capacity (`50` by default) under a row lock (`select_for_update()`).
  - **DPDP-Safe Pilot Mode**: `bulk_provision_seat_codes()` creates accounts using seat codes and generated 6-character PINs within the classroom capacity.
- **Tenant Isolation (`SchoolScopedMixin`)**: Every teacher/school-admin view in `apps/assessments/views.py` checks `self.assert_same_school(classroom.school_id)` or `self.scope_queryset(...)` so educators from School A cannot read or mutate School B's classrooms, tests, or marksheets.

### B. Curriculum (`apps/curriculum`)
- **`Course`**: `title`, `slug`, `grade` (`6..12`), `subject_code` (e.g. `CBSE-AI-417`, `CBSE-CS-083`), `language` (`python`, `sql`, `c`, `cpp`, `html`, `css`, `mongodb`), `is_published`.
- **`Module`**: Ordered chapter/unit groups inside a `Course`.
- **`LessonUnit`**: Ordered units inside a `Module` with `stage` (`LEARN`, `ANALYSE`, `DESIGN`) and `question_type`:
  - `CONCEPT` (`LEARN` stage — Markdown notes rendered safely via `markdown` + `bleach`)
  - `MCQ` (`ANALYSE` stage — multiple-choice trace/concept quiz)
  - `FLOW_DIAGRAM` (`ANALYSE` stage — Mermaid flowchart diagram + trace question)
  - `BRAINSTORMING` (`ANALYSE` stage — open-ended computational thinking / HOTS prompt)
  - `CODING` (`DESIGN` stage — IDE problem auto-graded against `TestCase`s)
- **`AnalyseQuestion`**: Supports `question_kind` (`MCQ`, `FLOW_DIAGRAM`, `BRAINSTORMING`), `prompt_md`, `code_snippet`, `diagram_mermaid`, `options`, `correct_option`, `expected_keywords`, `sample_answer_md`, and `explanation_md`.
- **`Problem` & `TestCase`**: Stores `statement_md`, `starter_code`, `setup_sql` (used for SQL DDL/INSERT, MongoDB JSON collections, or companion HTML/CSS), `time_limit_ms`, `memory_limit_kb`, `editorial_code`, and weighted sample/hidden `TestCase` rows.

### C. Labs & Progress (`apps/labs`)
- **`Submission`**: Tracks `student`, `problem`, optional `lab_test`, `code`, `language`, `status` (`PENDING`, `RUNNING`, `PASSED`, `PARTIAL`, `FAILED`, `COMPILE_ERROR`, `RUNTIME_ERROR`, `TLE`), `passed_cases`, `total_cases`, `score` (`0..100`), `exec_time_ms`, and `error_message`.
- **`TestCaseResult`**: Per-case pass/fail status, truncated output, and runtime.
  - **Security Invariant**: `_sanitize_case_results()` in `apps/labs/views.py` redacts `input_data`, `expected_output`, and `actual_output` whenever `test_case.is_sample == False`.
- **`BrainstormResponse`**: Stores each student's written brainstorming answer, `matched_keywords`, `score`, and automated `feedback`.
- **`UnitProgress`**: Unique per `(student, lesson_unit)` tracking `is_completed`, `best_score`, `attempts`, and `last_activity_at`.

### D. Assessments (`apps/assessments`)
- **`LabTest`**: Timed practical exam for a `Classroom` with `starts_at`, `ends_at`, `duration_mins`, `lock_copy_paste`, and `problems` through `LabTestProblem` (`max_marks`, `order`).
- **`LabTestAttempt`**: Tracks `started_at`, `submitted_at`, `tab_switch_count`, `total_score`, and `is_finalized`. Recomputed automatically whenever a test submission finishes grading.

---

## 4. Seeded Class 6–12 Syllabus & Question Formats

Running `python manage.py seed_sutrakaksh` seeds a complete showcase across Grades 6–12:

| Grade | Track (`language`) | Subject / Course | Question Types Included |
| :--- | :--- | :--- | :--- |
| Class 6 | `html` | HTML5 Web Page Foundations | Concept, MCQ, Flow-Diagram (DOM Tree), Brainstorming, Coding |
| Class 7 | `css` | CSS3 Styling & Box Model | Concept, MCQ, Flow-Diagram (Cascade), Brainstorming, Coding |
| Class 8 | `c` | C Programming Foundations | Concept, MCQ, Flow-Diagram (Factorial), Brainstorming, Coding |
| Class 9 | `python` | Python Programming Lab (`CBSE-AI-417`) | Concept, MCQ, Flow-Diagram (Even Sum), Brainstorming, Coding |
| Class 10 | `cpp` | C++ Problem Solving & STL | Concept, MCQ, Flow-Diagram (Palindrome), Brainstorming, Coding |
| Class 11 | `sql` | Database Queries (`CBSE-CS-083 / IP-065`) | Concept, MCQ, Flow-Diagram (Query Pipeline), Brainstorming, Coding |
| Class 12 | `mongodb` | MongoDB NoSQL Queries & Documents | Concept, MCQ, Flow-Diagram (Pipeline), Brainstorming, Coding |

### Authoring `TestCase.expected_output` by Language (in `/admin/`)
1. **Python / C / C++**: Plain expected `stdout` text (trailing spaces per line and trailing blank lines are normalized automatically).
2. **SQL**: JSON with `columns` and `rows`:
   ```json
   {"columns": ["name", "marks"], "rows": [["Kabir", 95], ["Aarav", 92]]}
   ```
3. **MongoDB**: JSON array of expected documents (or `{"count": N}` for `countDocuments`), with seed collection JSON in `Problem.setup_sql` or `TestCase.input_data`:
   ```json
   [{"name": "Kabir", "marks": 95}, {"name": "Aarav", "marks": 92}]
   ```
4. **HTML5 / CSS3**: JSON assertion object or array:
   ```json
   [
     {"tag": "h1", "text_contains": "SutraKaksh Lab"},
     {"tag": "a", "attr": "href", "attr_contains": "ncert.nic.in"},
     {"selector": ".card", "property": "padding", "value": "16px"}
   ]
   ```
5. **Brainstorming (`AnalyseQuestion.expected_keywords`)**: JSON list where `|` separates acceptable synonyms:
   ```json
   ["unique|duplicate", "null|not null", "index|fast"]
   ```

---

## 5. URL & Route Reference

| Route | View | Role | Purpose |
| :--- | :--- | :--- | :--- |
| `/` | Redirect | All | Routes to role-appropriate home |
| `/admin/` | Django Admin | Super Admin | Full CMS for Courses, Units, Problems, TestCases, Schools |
| `/accounts/login/` | `SutraLoginView` | Public | Seat-code or username login |
| `/accounts/register/` | `register_student_view` | Public | Real student registration under an active school & class |
| `/accounts/classrooms/` | `classroom_options_partial` | Public | HTMX endpoint loading classrooms & remaining seats for a school code |
| `/accounts/logout/` | `SutraLogoutView` | Auth | Ends session |
| `/courses/` | `course_list` | Student / Educator | Course cards, progress bars, live `LabTest` banner |
| `/courses/dashboard/` | `student_dashboard` | Student / Educator | Questions attempted, score by track & question type, classroom scoreboard |
| `/courses/unit/<unit_id>/` | `lesson_unit_detail` | Auth | Dispatches `LEARN`, `ANALYSE` (MCQ/Flow/Brainstorm), or `DESIGN` IDE |
| `/courses/unit/<unit_id>/complete/` | `mark_learn_complete` | Auth | Marks `LEARN` unit completed and advances |
| `/courses/unit/<unit_id>/analyse/` | `check_analyse_answers` | Auth | Grades MCQ, Flow-Diagram, and Brainstorming responses via HTMX |
| `/labs/problem/<problem_id>/submit/` | `submit_code` | Auth | Enqueues evaluation (3s duplicate-submit guard) & returns HTMX poller |
| `/labs/submission/<submission_id>/status/` | `submission_status` | Owner / School Educator | Returns test-case status partial (stops polling when terminal) |
| `/labs/submission/<submission_id>/hint/` | `submission_hint` | Owner | Returns Socratic hint card via HTMX |
| `/tests/<test_id>/` | `student_lab_test` | Enrolled Student | Timed practical exam IDE with countdown |
| `/tests/<test_id>/beacon/` | `tab_switch_beacon` | Enrolled Student | Records `visibilitychange` tab switches |
| `/tests/<test_id>/submit/` | `finalize_lab_test` | Enrolled Student | Locks test attempt |
| `/teacher/` | `TeacherDashboardView` | Teacher / School Admin | School-scoped classrooms and lab tests |
| `/teacher/classroom/<id>/analytics/` | `ClassroomAnalyticsView` | Teacher / School Admin | Student × Module heatmap, attempted/score table, weak units |
| `/teacher/classroom/<id>/generate-seats/` | `GenerateSeatsView` | Teacher / School Admin | Provisions pseudonymous seat codes and downloads CSV |
| `/teacher/classroom/<id>/capacity/` | `UpdateClassroomCapacityView` | Teacher / School Admin | Updates per-class student capacity (default 50) |
| `/teacher/lab-tests/new/` | `LabTestCreateView` | Teacher / School Admin | Launches a new timed `LabTest` |
| `/teacher/questions/` | `TeacherQuestionListView` | Teacher / School Admin | Filterable Question Bank table across Classes 6–12 |
| `/teacher/questions/new/` | `CreateCodingQuestionView` | Teacher / School Admin | Form to add new Coding Questions + test cases + teacher video |
| `/teacher/questions/<id>/solution/` | `TeacherSolutionDetailView` | Teacher / School Admin | Teacher-only solution video explanation, editorial code, and hidden test cases |
| `/teacher/test/<id>/export/` | `ExportLabTestXlsxView` | Teacher / School Admin | Exports `.xlsx` marksheet via `openpyxl` |
| `/teacher/curriculum/export/` | `ExportMasterCurriculumXlsxView` | Teacher / School Admin | Exports CBSE 2026–27 Master Curriculum `.xlsx` workbook |

---

## 6. Environment Configuration & Running Locally

### Key Environment Variables (`.env.example`)
- `DJANGO_SETTINGS_MODULE`: `config.settings.local` (dev) or `config.settings.prod` (prod)
- `POSTGRES_HOST`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_PORT`: Leave `POSTGRES_HOST` unset to use `db.sqlite3` locally.
- `Q_SYNC=1`: Executes `django-q2` tasks synchronously inside `runserver` without needing a separate `qcluster` worker process.
- `RUNNER_BACKEND`: `local` (dev only; Python + `gcc` + `g++`) or `judge0` (production Linux VPS).
- `JUDGE0_URL` & `JUDGE0_API_KEY`: Required when `RUNNER_BACKEND=judge0`.
- `AI_HINT_PROVIDER` (`openai` or `gemini`) + `OPENAI_API_KEY` / `GEMINI_API_KEY`: Optional; falls back to built-in rule-based Socratic hints when unset.

### Running Locally (macOS Python 3.13 Virtualenv)
```bash
/opt/homebrew/bin/python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
Q_SYNC=1 python manage.py makemigrations
Q_SYNC=1 python manage.py migrate
Q_SYNC=1 python manage.py seed_sutrakaksh
Q_SYNC=1 python manage.py createsuperuser
Q_SYNC=1 python manage.py runserver
```

### Running with Docker Compose (Linux / Docker Desktop)
```bash
cp .env.example .env
docker compose up --build -d
docker compose exec web python manage.py seed_sutrakaksh
docker compose exec web python manage.py createsuperuser
```
*(Production Note: Deploy **Judge0 CE** on an Ubuntu x86_64 Linux VPS rather than Docker Desktop on macOS Apple Silicon, because Judge0's `isolate` sandbox relies on Linux `cgroups`.)*

### Seeding Behavior (`seed_sutrakaksh`)
- By default, `python manage.py seed_sutrakaksh` loads **only** the CBSE 2026–27 & enrichment curriculum and question banks (safe for production).
- For local development (`DEBUG=True` only), pass `--with-demo-users` to also create a pilot school, classrooms, and accounts with randomly generated one-time passwords printed to stdout (refused when `DEBUG=False`).

---

## 7. Automated Tests

```bash
# Pure-Python evaluator & backend unit tests (18 tests)
.venv/bin/python -m unittest discover -s tests -p "test_services.py" -v

# Django end-to-end integration tests (5 tests)
Q_SYNC=1 .venv/bin/python manage.py test tests.test_django_flows -v 2
```
