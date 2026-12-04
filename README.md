# BOUN Moodle

A cloud-native learning management system for Boğaziçi University, built as the
DSAI 523 (Cloud Computing and Distributed Systems) mini project.

Instructors open course sections, post assignments and announcements, and grade
submissions; students enrol, submit work and follow their grades - all through a
versioned REST API backed by a cloud PostgreSQL database.

## How the project meets the requirements

| Requirement | Where |
|---|---|
| REST API with CRUD + correct status codes | `app/api/` - see [docs/API.md](docs/API.md) |
| External REST services | Nager.Date (Turkish public holidays -> due-date warnings), Open Library (course reading lists) - `app/services/` |
| Cloud database | PostgreSQL on Google Cloud SQL via SQLAlchemy (`DATABASE_URL`) |
| Documentation | Docstrings in every module + this README |
| Option 2: HTTPS | Cloud Run managed TLS (HTTP -> HTTPS) + `ProxyFix`, HSTS and security headers - `app/auth/https.py` |
| Option 2: hash-based authentication | Salted password hashes + JWT - `app/auth/` |
| Option 2: user accounts & access management | Roles `student` / `instructor` / `admin`, `@role_required` |
| Option 2: role-based DB policies | Least-privilege Postgres roles - `db/policies.sql` |

## Architecture

```
client (curl / Postman / UI)
        │ HTTPS
        ▼
Cloud Run ── Flask app (gunicorn) ──► Cloud SQL (PostgreSQL)
                    │
                    ├──► date.nager.at   (public holidays)
                    └──► openlibrary.org (book metadata)
```

```
app/
  __init__.py      application factory
  config.py        settings from environment variables
  errors.py        uniform JSON errors, APIError / ExternalServiceError
  utils.py         body validation, pagination
  models/          SQLAlchemy models (users, courses, assignments, ...)
  api/             REST resources, one blueprint per resource
  auth/            authentication + role-based access control
  services/        clients for external REST APIs
  cli.py           flask init-db / seed
db/policies.sql    Postgres roles and grants
tests/             pytest suite (external APIs mocked)
```

## Running locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
flask --app wsgi init-db
flask --app wsgi seed          # demo users, password: demo1234
flask --app wsgi run --debug   # http://127.0.0.1:5000
pytest -q
```

Local requests authenticate with `POST /api/v1/auth/login` and
`Authorization: Bearer <token>` (roles: `student`, `instructor`, `admin`). While
`AUTH_DEV_MODE=true` the development header `X-Dev-User-Id: <user id>` is also
accepted; it must never be enabled in production:

```bash
curl http://127.0.0.1:5000/api/v1/courses
curl -X POST http://127.0.0.1:5000/api/v1/courses -H 'X-Dev-User-Id: 2' \
     -H 'Content-Type: application/json' \
     -d '{"code": "CMPE 451", "title": "Software Engineering", "term": "2026-Fall"}'
```

## Deployment

The app is deployed to Cloud Run behind managed HTTPS and connects to a
PostgreSQL 18 instance on Google Cloud SQL over the Cloud SQL unix socket, as
the least-privilege `moodle_app` role with row-level security. Secrets
(`DATABASE_URL`, `SECRET_KEY`, `JWT_SECRET_KEY`) live in Secret Manager.

Step-by-step runbook (instance, migrations, policies, Secret Manager, Cloud Run,
smoke tests, troubleshooting): **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**.

```bash
flask --app wsgi db upgrade     # schema via Flask-Migrate (never db.create_all in prod)
psql "$ADMIN_DATABASE_URL" -v app_password=... -v readonly_password=... -f db/policies.sql
```

**Live API:** https://boun-moodle-64117263827.europe-west1.run.app

```bash
curl https://boun-moodle-64117263827.europe-west1.run.app/health
curl https://boun-moodle-64117263827.europe-west1.run.app/api/v1/courses
```

## Team

| Member | Area |
|---|---|
| Person 1 - Furkan ([@furkanemlk](https://github.com/furkanemlk)) | REST API: courses, enrollments, assignments, submissions, grades, announcements |
| Person 2 - Mustafa ([@myunusmus](https://github.com/myunusmus)) | Security: accounts, password hashing, JWT, roles, DB policies, HTTPS |
| Person 3 - Talha ([@talamann](https://github.com/talamann)) | Cloud: Cloud SQL, deployment, external APIs, docs & demo video |
