# Handoff: status and next steps for Person 1 (Furkan) and Person 3 (Talha)

> **For your AI assistant:** paste this file plus `AGENTS.md` into the chat (or
> open the repo in Claude Code / Cursor / Copilot, which read `AGENTS.md`
> automatically), then give it one task from your checklist below at a time.
> A good prompt: *"Read AGENTS.md, docs/HANDOFF.md and docs/API.md. I am Person 1.
> Implement `app/api/enrollments.py` following `app/api/courses.py`, add
> `tests/test_enrollments.py`, run pytest, and update the status in docs/API.md."*

## 1. What already exists (skeleton, 2026-11-16)

Working and tested (`pytest -q` -> 10 passed, CI on GitHub Actions):

- **App structure**: application factory, config from env vars, `.env.example`,
  uniform JSON errors (`APIError`, `ExternalServiceError`), pagination and
  validation helpers, `flask init-db` and `flask seed` commands.
- **Data model** (`app/models/`): `User` (roles student/instructor/admin,
  Boğaziçi e-mail domains), `Course` (unique code+term+section, e.g. CMPE 322 /
  2026-Fall / 1), `Enrollment` (with AA..FF `letter_grade`), `Assignment`,
  `Submission` (one per student, `is_late`), `Grade`, `Announcement`,
  `ReadingItem`. Use these; extend them if needed, but tell the team.
- **Courses resource**: full CRUD, the **reference implementation** for every
  other endpoint (`app/api/courses.py` + `tests/test_courses.py`).
- **External API #1**: Nager.Date Turkish public holidays, client with
  timeout, cache and 502 on failure (`app/services/holidays.py`), endpoint
  `GET /api/v1/calendar/holidays`, mocked tests.
- **Auth interface**: `login_required`, `role_required`, `current_user`,
  `ensure_course_manager`. Internally they currently use a **development header**
  `X-Dev-User-Id: <id>` (only when `AUTH_DEV_MODE=true`). Person 2 is replacing
  this with JWT; **your code will not need to change** because you only use the
  decorators.
- **Stubs**: every other endpoint exists with its exact contract in the module
  docstring and returns `501 Not Implemented`. Full list: `docs/API.md`.
- Dockerfile (Cloud Run ready, gunicorn, `$PORT`), docker-compose Postgres,
  README mapped to the grading rubric.

Seed data (password `demo1234` for all): admin id 1, instructor id 2
(Dr. Ayşe Yılmaz), students 3 (Ali Kaya, enrolled in CMPE 322) and 4 (Zeynep
Demir, enrolled in DSAI 523), courses 1 = CMPE 322, 2 = DSAI 523.

## 2. Grading reminder (what the work is for)

| Item | Points | Owner |
|---|---|---|
| REST API, CRUD, correct status codes | 20 | Person 1 |
| External REST service | 20 | Person 3 |
| Cloud database | 20 | Person 3 |
| Documentation (each file + README) | 10 | everyone |
| Option 2: HTTPS, hash auth, accounts, DB policies | 30 | Person 2 |
| YouTube demo, everyone explains their own part | required | everyone |

## 3. Person 1 (Furkan, @furkanemlk): REST API core

Your files: `app/api/{enrollments,assignments,submissions,grades,announcements}.py`,
`app/models/`, matching tests. Recommended order (each one is one PR):

- [x] **Enrollments**: self-enrol (student), admin enrols anyone, 409 on duplicate,
      404 if course missing, unenrol, list for manager, `GET /users/me/courses`,
      `PUT .../letter-grade` (validate against `LETTER_GRADES`).
- [x] **Assignments**: CRUD; parse `due_at` with `utils.parse_datetime`; only
      enrolled students and the manager may read. **Holiday warning** (shared
      with Person 3): call `holiday_on(due_at.date())` from
      `app.services.holidays`; contract is in the `assignments.py` docstring.
      This integration is what the graders will see as "external API improves the app".
- [x] **Submissions**: create-or-update (201 first time, 200 on resubmit), set
      `is_late`, 403 if not enrolled, student sees only own submissions.
- [x] **Grades**: `PUT /submissions/<sid>/grade`, check `0 <= points <= max_points`,
      course grade list (manager: everyone, student: own).
- [x] **Announcements**: list/create/delete.
- [x] Small helper worth adding to `app/api/_access.py`: `is_enrolled(user, course)`
      and `ensure_can_view_course(course)` (enrolled OR manager OR admin), since
      four resources need it.
- [ ] (Nice to have) Swagger UI with `flasgger`, so the video can show the API
      in a browser. Agree with the team before adding the dependency.

Definition of done for every endpoint: correct status codes from `AGENTS.md`,
tests for the success path + 400/401/403/404 (+409 where relevant), module
docstring up to date, status in `docs/API.md` changed to ✅.

## 4. Person 3 (Talha, @talamann): cloud, integrations, delivery

Your files: `app/services/`, `app/api/{calendar,reading_list}.py`, `Dockerfile`,
`docker-compose.yml`, `migrations/`, `README.md` (deployment part).

- [ ] **Cloud SQL**: create a PostgreSQL instance on GCP (smallest tier, same
      region as Cloud Run, e.g. `europe-west1`), database `boun_moodle`. Share the
      connection string with the team privately; never commit it.
- [ ] **Migrations**: `flask --app wsgi db init`, `db migrate -m "initial"`,
      `db upgrade` against Cloud SQL. From now on, schema changes = new migration.
      Coordinate with Person 2: tables are created by the owner role, the app
      later runs as the low-privilege `moodle_app` role (`db/policies.sql`).
- [ ] **Apply the DB role policies** (after `db upgrade`, from Person 2, PR #3).
      Run as the `postgres` user (it owns the tables); pick two strong passwords:
      ```bash
      psql "postgresql://postgres:<pw>@<host>:5432/boun_moodle" \
           -v app_password='<pw1>' -v readonly_password='<pw2>' -f db/policies.sql
      # check: every line must say OK (changes are rolled back)
      psql "postgresql://moodle_app:<pw1>@<host>:5432/boun_moodle" -f db/verify_policies.sql
      ```
      Re-run `db/policies.sql` after every migration that adds a table (it is
      idempotent). Migrations always run as `postgres`, never as `moodle_app`.
- [ ] **Deploy to Cloud Run**: build with the Dockerfile, connect to Cloud SQL
      (Cloud SQL connector / `--add-cloudsql-instances` + unix socket URL),
      set env vars (`DATABASE_URL`, `SECRET_KEY`, `JWT_SECRET_KEY`,
      `AUTH_DEV_MODE=false`), ideally from Secret Manager. Cloud Run gives the
      HTTPS URL Person 2 needs for the HTTPS requirement.
      * `DATABASE_URL` must use the **`moodle_app`** user, not `postgres`.
      * `SECRET_KEY` and `JWT_SECRET_KEY` must be real random values, the JWT
        key at least 32 characters:
        `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
        With `AUTH_DEV_MODE=false` and a placeholder or short key the app
        **refuses to start** on purpose (`app/auth/secrets_check.py`, PR #2).
- [ ] **Open Library**: implement `app/services/openlibrary.fetch_book` (endpoint
      and response shape are in its docstring) following `holidays.py`, then the
      three routes in `app/api/reading_list.py`, with mocked tests.
- [ ] Help Person 1 wire the holiday warning into assignments (Section 3).
- [ ] **README**: deployment section, live URL, example curl calls; check every
      file has a module docstring (documentation is 10 points).
- [ ] **Demo video** script: (1) architecture, (2) Person 1 CRUD + status codes,
      (3) Person 2 register/login/403 for students/HTTPS/DB roles, (4) Person 3
      Cloud SQL console + external APIs + an outage returning 502. Postman
      collection or a `demo.sh` with curl calls makes recording easy.

## 5. Person 2 (Mustafa, @myunusmus; for reference, so you know what is coming)

JWT login/register, replace the dev header inside `app/auth/decorators.py`
(decorator names stay the same), Boğaziçi e-mail validation, Postgres roles +
grants (+ optional row-level security) in `db/policies.sql`, HTTPS verification.
After this lands, tests keep working because `TestConfig` keeps `AUTH_DEV_MODE=True`.

- [x] **JWT login/register** (`p2/jwt-login`): `POST /auth/register` (role from
      e-mail domain, 409 on duplicate), `POST /auth/login` (Bearer token, 60 min,
      `JWT_ACCESS_TOKEN_MINUTES`), JWT verified in `_resolve_user`. Tests in
      `tests/test_auth.py`; a `bearer(token)` helper lives there.
- [x] **Start-up secret check** (`app/auth/secrets_check.py`): with
      `AUTH_DEV_MODE=false` the app refuses to start unless `SECRET_KEY` and
      `JWT_SECRET_KEY` are set to real values (JWT key >= 32 bytes).
      **Person 3:** set both on Cloud Run (Secret Manager), e.g.
      `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- [x] **DB role policies** (`p2/db-policies`): `db/policies.sql` creates
      `moodle_app` (DML only, no DDL/TRUNCATE, no `DELETE` on `users`) and
      `moodle_readonly` (read-only, no `password_hash`), default privileges for
      future tables, and row-level security on `submissions`/`grades` writes
      (the app passes the user id per transaction, `app/auth/db_context.py`).
      `db/verify_policies.sql` proves it (run as each role; demo-friendly).
      Verified on PostgreSQL 16 with a non-superuser owner (like Cloud SQL):
      the full test suite passes as `moodle_app`.
      **Person 3, after `flask db upgrade` on Cloud SQL (as `postgres`):**
      `psql "<admin url>" -v app_password=... -v readonly_password=... -f db/policies.sql`,
      then set Cloud Run's `DATABASE_URL` to the `moodle_app` user. Re-run the
      script after migrations (idempotent). Tests that insert rows directly with
      `db.session` (no logged-in user) would be blocked by RLS on PostgreSQL; on
      SQLite/CI nothing changes.
- [x] **HTTPS** (`p2/https`, `app/auth/https.py`): Cloud Run serves TLS and
      redirects `http://` -> `https://` (verified on the live URL: 302 then 200).
      The app adds `ProxyFix` (trusts Cloud Run's `X-Forwarded-Proto/-For`, so
      `request.is_secure`, client IP and absolute URLs are correct), an HSTS
      header (`max-age=31536000; includeSubDomains`, HTTPS responses only) and
      `X-Content-Type-Options` / `X-Frame-Options` / `Referrer-Policy`.
      Defaults fit Cloud Run (`PROXY_FIX_HOPS=1`, `HSTS_MAX_AGE=31536000`), so no
      new env var is needed. Tests: `tests/test_https.py`.
      **Person 3:** redeploy after merge, then check with
      `curl -sI https://<url>/health | grep -i strict-transport`.

## 6. Rules that prevent merge pain

1. Branch per task, PR to `main`, green CI, one review.
2. Don't rename the public helpers (`APIError`, `json_body`, `paginate`,
   `login_required`, `role_required`, `current_user`, `ensure_course_manager`,
   `holiday_on`). If you need something new, add it.
3. Model changes: tell the team first and add a migration (after Person 3 sets them up).
4. No secrets in git. `.env` is ignored; use `.env.example` for new variables.
