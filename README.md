# SutraKaksh — Automated Coding & AI Lab for Schools (Classes 6–12)

**SutraKaksh** is a Django 5 + Python 3.13 + Docker coding lab and auto-evaluation platform built for CBSE/ICSE schools following the **Learn → Analyse → Design → Auto-Evaluate** workflow.

For complete technical documentation (all models, routes, evaluators, question-authoring JSON specs, and dashboards), see [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md). For production Ubuntu + Judge0 + Caddy HTTPS deployment, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Architecture Highlights

- **Hybrid Code Execution (Zero-Load Practice + Secure Grading)**
  - **Run Code (Practice):** Runs client-side in the student's browser via **Pyodide** (WebAssembly) so 40 students clicking *Run* puts zero load on the server.
  - **Submit Code (Grading):** Enqueued via **`django-q2`** (PostgreSQL ORM broker — no Redis required for pilot) and executed via a pluggable `RunnerBackend` (`Judge0Backend` on Linux VPS in production, `LocalSubprocessBackend` for local macOS/dev testing).
  - **Class 11–12 SQL Labs:** Evaluated in an ephemeral `:memory:` SQLite sandbox with `set_progress_handler` timeout protection (`services/sql_evaluator.py`).
- **Multi-Tenant School Hierarchy & DPDP-Safe Pilot Mode**
  - `School → Classroom (Grades 6–12) → StudentEnrollment` using pseudonymous seat codes (e.g., `DPS-9A-01`), avoiding student PII during school pilots.
  - `SchoolScopedMixin` enforces strict cross-school isolation on all teacher and school-admin views.
- **Built-in CMS & Assessments**
  - **Django Admin (`/admin/`)** acts as the full curriculum CMS (`Course → Module → LessonUnit [LEARN | ANALYSE | DESIGN] → Problem → TestCase`).
  - **Timed Lab Tests (`/tests/<id>/`)** with countdown timer, tab-switch beacon, copy/paste lock, and one-click `.xlsx` marksheet export (`openpyxl`).

## Quick Start (Docker — Python 3.13 + PostgreSQL 16)

```bash
cp .env.example .env
docker compose up --build -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_sutrakaksh
docker compose exec web python manage.py createsuperuser
```

Then open `http://localhost:8000` (and `/admin/` to log in with your superuser account, create a School/Teacher, or generate student Seat Codes).

*(Optional for local `DEBUG=True` dev only: pass `--with-demo-users` to `seed_sutrakaksh` to create a local pilot school and print generated one-time demo credentials; this flag is blocked when `DEBUG=False`.)*

## Local Python Virtualenv Quick Start (SQLite + Sync Queue)

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
Q_SYNC=1 python manage.py makemigrations
Q_SYNC=1 python manage.py migrate
Q_SYNC=1 python manage.py seed_sutrakaksh
Q_SYNC=1 python manage.py createsuperuser
Q_SYNC=1 python manage.py runserver
```

## Running Tests

```bash
# Pure-Python service tests (no Django/Postgres required)
python3 -m unittest discover -s tests -p "test_services.py" -v

# Full Django integration tests
python manage.py test tests.test_django_flows
```

## Production Judge0 Note (macOS vs Linux)

Judge0's `isolate` sandbox relies on Linux `cgroups` and privileged container flags that frequently fail on Docker Desktop for macOS. Develop locally with `RUNNER_BACKEND=local`, and deploy **Judge0 CE** on an Ubuntu x86_64 Linux VPS with `RUNNER_BACKEND=judge0` and `JUDGE0_URL` set in `.env`.
