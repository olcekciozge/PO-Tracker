# PO Tracker — Developer setup

How to run the project on your own computer. For the live site see
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md); for the design see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Requirements

- Python 3.12 or newer (CI and production use 3.12)
- Git
- PostgreSQL is optional: SQLite is used by default

## First run

Windows (PowerShell, run each line separately):

```powershell
git clone https://github.com/olcekciozge/PO-Tracker.git
cd PO-Tracker
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```

macOS / Linux:

```bash
git clone https://github.com/olcekciozge/PO-Tracker.git
cd PO-Tracker
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open <http://127.0.0.1:8000/> and log in with a demo account (password `demo-pass-2026`):
`elif` or `can` (student), `demo.hoca` (instructor), `demo.bolum` (department head),
`demo.yonetici` (admin). `seed_demo` is safe to run again.

For a fuller department (20 students, 5 courses, 4 instructors, the same data as the live demo) run
`python manage.py seed_showcase` instead; it runs `seed_demo` first and is also safe to run again.

The local database is `db.sqlite3` and is never committed. Emails (password reset) are printed
to the terminal instead of being sent.

## Everyday commands

| Task | Command |
|---|---|
| Run all tests | `python manage.py test` |
| Run all tests fast (cheap password hashing, tests only) | `python manage.py test --settings=config.test_settings` |
| Check the project | `python manage.py check` |
| After changing a model | `python manage.py makemigrations` then `python manage.py migrate` |
| Check no migration is missing (CI does this) | `python manage.py makemigrations --check --dry-run` |
| Import accounts from a UTF-8 CSV | `python manage.py import_accounts accounts.csv --dry-run` (drop `--dry-run` to save) |
| Admin user for `/admin/` | `python manage.py createsuperuser` |

On Windows write `.\.venv\Scripts\python.exe` instead of `python`, or activate the virtual
environment first with `.\.venv\Scripts\Activate.ps1`.

## Optional: PostgreSQL locally

CI and production use PostgreSQL 16. To test against it locally, create a database and set
(PowerShell):

```powershell
$env:PO_TRACKER_DB = "postgres"
$env:POSTGRES_DB = "po_tracker"
$env:POSTGRES_USER = "postgres"
$env:POSTGRES_PASSWORD = "your-local-password"
$env:POSTGRES_HOST = "localhost"
$env:POSTGRES_PORT = "5432"
```

Alternatively set a single `DATABASE_URL`, e.g. `postgresql://postgres:pass@localhost:5432/po_tracker`.
Never commit passwords.

## Production settings locally

To check the production configuration (no debug pages, compressed static files):

```powershell
$env:DJANGO_DEBUG = "0"
$env:DJANGO_SECRET_KEY = "any-long-local-value"
python manage.py check --deploy
python manage.py collectstatic --no-input
```

With `DJANGO_DEBUG=0` Django redirects every request to HTTPS, so use the default settings for
daily work with `runserver`. The generated `staticfiles/` folder is ignored by Git.

## Team workflow

1. Start every task on a new branch from the latest `main`, named after the task, e.g.
   `git checkout main`, `git pull`, `git checkout -b feature/grade-export`.
2. Push the branch and open a pull request into `main`.
3. GitHub Actions runs the checks and tests on the pull request; merge only when it is green.
4. After the merge, the site is deployed to Render automatically (see
   [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)). Delete the branch on GitHub.

Commit from your own GitHub account (the contribution chart is part of the CSE 311 report) and
work only in the apps you own; changes to someone else's app go through a pull request they review.