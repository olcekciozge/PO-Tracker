# Deployment

Owner: Batuhan (architecture & infrastructure).

PO Tracker runs on [Render](https://render.com) on the free plan: one Python web service and one
PostgreSQL database. Every merge into `main` is deployed automatically after the tests pass.

![Deployment pipeline](diagrams/deployment.svg)

## How a change reaches the live site

1. A team member opens a pull request from their own branch into `main`.
2. GitHub Actions runs the `test` job on the pull request: Django system check, missing-migration
   check, migrations and the full test suite on a PostgreSQL 16 container, then a production
   settings check (`check --deploy` and `collectstatic` with `DEBUG` off).
3. After the merge, the same job runs again on `main`. If it passes, the `deploy` job sends a
   request to Render's deploy hook (the `RENDER_DEPLOY_HOOK_URL` repository secret).
4. Render runs [`build.sh`](../build.sh): install requirements, `collectstatic`, `migrate`,
   `seed_showcase` (demo data). If any step fails, the old version stays live.
5. Render starts the new version with Gunicorn and switches traffic to it.

A failing test therefore never reaches the live site.

## Production stack

| Part | Choice | Why |
|---|---|---|
| Web server | Gunicorn (`config.wsgi:application`) | Django's `runserver` is for development only |
| Static files | WhiteNoise, `CompressedManifestStaticFilesStorage` | Serves CSS/JS from the same service, compressed and with hashed file names that browsers can cache forever |
| Database | Render Postgres (PostgreSQL 16), read from `DATABASE_URL` | Same engine as CI |
| HTTPS | Render's edge proxy | Django trusts `X-Forwarded-Proto`, redirects HTTP to HTTPS and sends secure cookies + HSTS |
| Logs | stdout (Render "Logs" tab) | Warnings and 500 errors with tracebacks |

## Environment variables

| Variable | Production value | Default (development) |
|---|---|---|
| `DJANGO_DEBUG` | `0` | `1` |
| `DJANGO_SECRET_KEY` | long random value (Render: *Generate*) | dev-only key, refused when `DEBUG=0` |
| `DATABASE_URL` | Render Postgres *Internal Database URL* | not set → SQLite or `PO_TRACKER_DB` |
| `PYTHON_VERSION` | `3.12.8` (same major version as CI) | — |
| `DEMO_SEED` | `1` = load the demo data on each deploy, `0` = skip | `1` |
| `DJANGO_ALLOWED_HOSTS` | optional extra host names, comma-separated | `localhost,127.0.0.1,testserver` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | optional, e.g. a custom domain `https://po.example.com` | empty |
| `DJANGO_HSTS_SECONDS` | optional | `3600` |
| `DJANGO_LOG_LEVEL` | optional | `WARNING` |

Render sets `RENDER_EXTERNAL_HOSTNAME` itself; the settings add it to `ALLOWED_HOSTS` and
`CSRF_TRUSTED_ORIGINS`, so the `*.onrender.com` address works without extra configuration.

## One-time setup on Render

1. **Database:** *New → Postgres*. Name `po-tracker-db`, PostgreSQL version 16, plan *Free*,
   region *Frankfurt*. When it is ready, copy the *Internal Database URL*.
2. **Web service:** *New → Web Service → Public Git Repository*, URL
   `https://github.com/olcekciozge/PO-Tracker`, branch `main`.
   - Language: *Python 3*, region *Frankfurt* (same as the database), plan *Free*
   - Build command: `bash build.sh`
   - Start command: `gunicorn config.wsgi:application`
   - Environment: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` (*Generate*), `DATABASE_URL` (the URL from step 1),
     `PYTHON_VERSION=3.12.8`, `DEMO_SEED=1`
3. **Deploy hook:** in the web service, *Settings → Deploy Hook*, copy the URL. It works like a
   password: anyone with it can trigger a deploy, so never commit it.
4. **GitHub secret:** a repository admin opens *Settings → Secrets and variables → Actions →
   New repository secret*, name `RENDER_DEPLOY_HOOK_URL`, value = the deploy hook URL.
   Until this secret exists the `deploy` job prints a warning and skips.

## Free plan limits

- The web service sleeps after 15 minutes without traffic; the first request then takes about a
  minute. **Open the site a few minutes before a demo.**
- The free database expires 30 days after it is created (Render deletes it 14 days later).
  Created mid-December 2026, it lasts past the 29–30 December demo. To keep the site longer,
  upgrade the database or create a new one and run a deploy (the build migrates and seeds it).
- No backups on the free database. All demo data can be recreated with `seed_showcase`.

## Demo accounts

Created by `python manage.py seed_showcase` (password `demo-pass-2026` for all):
`elif`, `can` and 18 more students, `demo.hoca`, `ayse.kaya`, `mehmet.ozturk`, `zeynep.arslan`
(instructors), `demo.bolum` (department head, also teaches CSE 499) and `demo.yonetici` (admin). These are public demo credentials: do not store real student data on
this deployment.

## Troubleshooting

| Symptom | Where to look |
|---|---|
| Deploy job red in GitHub Actions | The deploy hook URL in the secret is wrong or the Render service was deleted |
| Build failed on Render | Render → service → *Events* → the failed deploy's log (usually a migration or a missing package) |
| "Bad Request (400)" | The host name is not allowed: add it to `DJANGO_ALLOWED_HOSTS` |
| "CSRF verification failed" on login | Using a custom domain: add `https://<domain>` to `DJANGO_CSRF_TRUSTED_ORIGINS` |
| Page without styling | Build log: did `collectstatic` run? Is `DJANGO_DEBUG` exactly `0`? |
| Server Error (500) | Render → *Logs*: the traceback is printed there |