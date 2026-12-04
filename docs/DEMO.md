# Demo video: shot list and talk track

Target 8-10 minutes. Everyone explains their own part; the ordering below maps
to the grading table in `docs/HANDOFF.md`.

## Before recording

1. Cloud SQL Auth Proxy running on `127.0.0.1:5433` (docs/DEPLOYMENT.md §2).
2. API running against Cloud SQL:
   ```powershell
   .\scripts\run-local-cloud.ps1
   ```
   Or use the Cloud Run URL once deployed (`https://...`); only `baseUrl` in
   Postman changes.
3. Postman open with `postman/BOUN-Moodle.postman_collection.json` imported.
4. Browser tabs prepared: GCP Cloud SQL console, the repository, this file.
5. Run the two login requests before recording so tokens are set.

Seed accounts (password `demo1234`): `admin@bogazici.edu.tr`,
`ayse.yilmaz@bogazici.edu.tr` (instructor), `ali.kaya@std.bogazici.edu.tr`
(student), `zeynep.demir@std.bogazici.edu.tr` (student).

## 1. Architecture (~1 min)

Show the diagram in `README.md` and narrate:

- Client → HTTPS → Cloud Run (Flask + gunicorn) → Cloud SQL (PostgreSQL 18).
- Two external REST services: Nager.Date for Turkish public holidays, Open
  Library for book metadata. Neither can take down core features.
- Three roles (`student`, `instructor`, `admin`), JWT auth, salted password
  hashes, and a least-privilege database role with row-level security.

## 2. REST API, CRUD and status codes (~2 min, Person 1)

Run **folder 2** and **folder 3** in Postman and point at each status:

- `GET /courses` → `200`, paginated envelope `items/page/per_page/total`.
- `POST /courses` → `201` and the `Location` header.
- Same course again → `409` (unique code + term + section).
- `POST /courses` with `{"code": "nope"}` → `400` with `details`.
- `DELETE /courses/<id>` → `204`.
- No token on a protected route → `401`; student on a manager route → `403`.
- `POST .../submissions` → `201` first time, `200` on resubmit, `409` once graded.
- `PUT /submissions/<id>/grade` → `201` then `200`; points above `max_points`
  → `400`.

## 3. Security (~3 min, Person 2)

1. **Login**: `POST /auth/login` returns a Bearer token; `GET /auth/me` shows
   the user. Wrong password → `401` with the same message as an unknown e-mail.
2. **Role enforcement**: run a manager-only request with the student token →
   `403` with `required_roles`.
3. **HTTPS**: open the Cloud Run URL in the browser, show the padlock; repeat
   one request with `curl.exe https://...`.
4. **Password hashing** (run as `postgres` or `moodle_app` through the proxy):
   ```sql
   SELECT email, left(password_hash, 20) || '...' FROM users;
   ```
   Show that no plaintext is stored.
5. **Database policies** (the strong part):
   ```powershell
   docker run --rm -i --network boun-moodle_default -e PGPASSWORD="<app pw>" `
     postgres:16 psql "host=boun-moodle-sqlproxy port=5432 user=moodle_app dbname=boun_moodle" `
     -f - < db/verify_policies.sql
   ```
   Let the `OK` lines scroll: no DDL, no `DELETE` from `users`, cross-student
   submission rejected by RLS, grades only writable by the course instructor.
   Then run the same file as `moodle_readonly` and show `password_hash` denied.
6. **Start-up secret check**: in a second terminal
   ```powershell
   $env:AUTH_DEV_MODE="false"; $env:SECRET_KEY="change-me"; $env:JWT_SECRET_KEY="change-me-too"
   .\.venv\Scripts\flask.exe --app wsgi routes
   ```
   The app refuses to start. Explain why a guessable JWT key is fatal.

## 4. Cloud database and external APIs (~3 min, Person 3)

1. **Cloud SQL console**: instance `dsai523`, database `boun_moodle`, the
   connection name used by Cloud Run.
2. **Schema via migrations**: `flask --app wsgi db upgrade`; `migrations/` is
   committed, `db.create_all()` is never used in production.
3. **Live rows**:
   ```powershell
   docker run --rm -i --network boun-moodle_default -e PGPASSWORD="<app pw>" `
     postgres:16 psql "host=boun-moodle-sqlproxy port=5432 user=moodle_app dbname=boun_moodle" `
     -c "select (select count(*) from users) users, (select count(*) from courses) courses;"
   ```
4. **External API #1**: `GET /api/v1/calendar/holidays?year=2026` → `200` with
   the Turkish holidays, then show the assignment-create response carrying a
   holiday warning when the due date falls on one.
5. **External API #2**: Postman **Add book by ISBN** with `9781449373320` →
   `201` with title, authors, year and cover URL fetched from Open Library.
6. **Outage behaviour**: stop the service (or set `EXTERNAL_TIMEOUT=0.001` and
   restart the app), call the holidays endpoint → `502` with
   `details.service = "nager.date"`, while every core endpoint keeps working.
   This shows an external dependency cannot take the API down.
7. **Deployment**: Cloud Run revision, `--add-cloudsql-instances`, secrets from
   Secret Manager, and the `moodle_app` role in `DATABASE_URL`.

## 5. Wrap-up (~30 s)

Repo link, test count (`pytest -q`), and one sentence per person on what they
own.

## Tips

- Keep the Postman collection runner on screen for the status-code section; the
  green/red test results are easy to read on video.
- Zoom the terminal font so `OK` lines in `verify_policies.sql` are legible.
- Do a dry run of the 502 demo first: it is the only step that requires
  restarting the app.
