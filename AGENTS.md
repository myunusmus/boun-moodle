# AGENTS.md - context for AI coding assistants

Read this first. It is the single source of truth for conventions in this repo.
Also read `docs/HANDOFF.md` (who owns what, current status, next steps) and
`docs/API.md` (endpoint contract) before changing code.

## Project
BOUN Moodle: a Moodle-like LMS REST API for Boğaziçi University. University
course project (DSAI 523 Cloud Computing). Graded on: REST CRUD with correct
status codes, use of external REST APIs, cloud database, code documentation,
plus security features (HTTPS, password hashing, user roles, DB role policies).
Code, comments and docs are in **English**.

## Stack
Python 3.9+ (Docker uses 3.11), Flask 3, Flask-SQLAlchemy 3 (SQLAlchemy 2.0 style:
`select()`, `db.session.get`, `db.get_or_404`), Flask-Migrate, Flask-JWT-Extended,
requests, pytest. PostgreSQL on Google Cloud SQL in production, SQLite locally.
Deployed to Google Cloud Run. **Do not add new frameworks** (no FastAPI, no
Marshmallow, no Django) without the team agreeing.

## Commands
```bash
source .venv/bin/activate
pytest -q                          # must pass before every commit
flask --app wsgi init-db && flask --app wsgi seed
flask --app wsgi run --debug
```
Keep code compatible with Python 3.9: put `from __future__ import annotations`
at the top of modules that use `X | None` style hints.

## Conventions (follow app/api/courses.py - it is the reference implementation)
- All endpoints live under `/api/v1`, one blueprint per resource in `app/api/`,
  registered in `app/api/__init__.py`.
- Status codes: 200 OK, 201 Created (+ `Location` header), 204 No Content on
  delete, 400 validation, 401 not logged in, 403 wrong role/not owner, 404 missing,
  409 duplicate (catch `IntegrityError`), 501 not implemented, 502 external API down.
- Errors: never `return jsonify(error=...)` by hand. `raise APIError(status, message, details)`
  from `app/errors.py`; for missing rows use `db.get_or_404(Model, id, description="X not found")`.
- Request bodies: `data = json_body()` then `require_fields(data, (...))` from `app/utils.py`.
- Lists: return `paginate(select(...))` -> `{"items", "page", "per_page", "total"}`.
- Serialization: every model has `to_dict()`; add fields there, not in routes.
- Auth: decorate routes with `@login_required` or `@role_required("instructor", "admin")`
  from `app.auth`; get the user with `current_user()`; check course ownership with
  `ensure_course_manager(course)`. Do not read headers/tokens yourself.
- External APIs: only from `app/services/`, always with timeout, convert failures
  to `ExternalServiceError`. An external outage must never block core features.
- Every module starts with a docstring listing its endpoints/responsibility; every
  public function has a docstring (documentation is graded).
- Tests: one file per resource in `tests/`, use fixtures `client`, `seed` and the
  `as_user(id)` helper from `tests/conftest.py`. Mock all HTTP calls (see
  `tests/test_holidays.py`). Seed ids: admin=1, instructor=2, students=[3,4], courses=[1,2].
- Never commit `.env`, keys, passwords or service-account JSON files.

## Ownership (stay in your lane; coordinate before editing another person's files)
- Person 1 (Furkan, @furkanemlk): `app/api/{courses,enrollments,assignments,submissions,grades,announcements}.py`, `app/models/`
- Person 2 (Mustafa, @myunusmus): `app/auth/`, `db/policies.sql`, HTTPS
- Person 3 (Talha, @talamann): `app/services/`, `app/api/{calendar,reading_list}.py`, `Dockerfile`,
  `docker-compose.yml`, migrations, deployment, `README.md`
Shared files (`app/__init__.py`, `config.py`, `errors.py`, `utils.py`,
`conftest.py`): small, backwards-compatible changes only, mention them in the PR.

## Git workflow
Branch per feature (`p1/enrollments`, `p2/jwt-login`, `p3/cloud-sql`), open a PR
to `main`, CI (`.github/workflows/tests.yml`) must be green, one teammate reviews.
