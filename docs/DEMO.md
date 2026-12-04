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

Steps 1-4 are scripted: `scripts/demo_security.sh` (macOS/Linux, needs `curl`
and `jq`) runs them against the live Cloud Run URL and waits for Enter before
each step, so you can talk over it. `BASE_URL=http://127.0.0.1:5000` runs it
locally (the HTTPS step is then skipped). It registers one throw-away student
and deletes the course it creates.

1. **HTTPS**: `http://` → `302` to `https://` (Cloud Run). The `https://`
   response carries `Strict-Transport-Security`, `X-Content-Type-Options`,
   `X-Frame-Options` and `Referrer-Policy` (`app/auth/https.py`). Also open the
   URL in the browser and show the padlock. Explain `ProxyFix`: TLS ends at
   Google's front end, so the app trusts exactly one proxy's
   `X-Forwarded-Proto/-For` to know the request was HTTPS.
2. **Accounts**: a gmail address → `400`; `@std.bogazici.edu.tr` → `201` with
   `role: student` even though the body asked for `admin`; same e-mail → `409`.
3. **Login**: `200` with a Bearer JWT (60 min). Wrong password and unknown
   e-mail give the same `401` message, so accounts cannot be enumerated.
4. **Role enforcement**: no token → `401`; student creates a course → `403`
   with `required_roles`; a token with one changed signature character → `401`;
   instructor → `201`.
5. **Password hashing** (through the Cloud SQL proxy, as `postgres`):
   ```bash
   psql "host=127.0.0.1 port=5433 user=postgres dbname=boun_moodle" \
     -c "SELECT email, left(password_hash, 30) || '...' AS hash FROM users LIMIT 4;"
   ```
   Salted `pbkdf2:sha256` hashes (`User.set_password`), no plaintext anywhere.
6. **Database policies** (the strong part):
   ```bash
   psql "host=127.0.0.1 port=5433 user=moodle_app dbname=boun_moodle" -f db/verify_policies.sql
   psql "host=127.0.0.1 port=5433 user=moodle_readonly dbname=boun_moodle" -f db/verify_policies.sql
   ```
   Let the `OK` lines scroll: no DDL, no `DELETE` from `users`, cross-student
   submission rejected by RLS, grades only writable by the course instructor;
   `moodle_readonly` cannot read `password_hash`. Everything is rolled back.
   (Windows/Docker variant: `docker run --rm -i --network boun-moodle_default
   -e PGPASSWORD=... postgres:16 psql "host=boun-moodle-sqlproxy port=5432
   user=moodle_app dbname=boun_moodle" -f - < db/verify_policies.sql`.)
7. **Start-up secret check**:
   ```bash
   AUTH_DEV_MODE=false SECRET_KEY=change-me JWT_SECRET_KEY=change-me-too \
     flask --app wsgi routes
   ```
   The app refuses to start. Explain why a guessable JWT key is fatal: anyone
   could sign their own admin token.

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
