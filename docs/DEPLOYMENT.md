# Deployment: Cloud SQL + Cloud Run (owner: Person 3)

The app runs on Cloud Run, connects to a PostgreSQL instance on Cloud SQL over
the Cloud SQL unix socket, and runs as the low-privilege `moodle_app` database
role created by `db/policies.sql`.

```
client ──HTTPS──► Cloud Run (gunicorn, Flask) ──unix socket──► Cloud SQL (PostgreSQL 16)
                        │                                            ▲
                        ├──► date.nager.at        db/policies.sql ────┘
                        └──► openlibrary.org      (moodle_app / moodle_readonly, RLS)
```

**Status.** The whole chain below the cloud has been rehearsed locally on
PostgreSQL 16 (same major version as Cloud SQL): migrations applied, demo data
seeded, `db/policies.sql` applied, all checks in `db/verify_policies.sql` pass as
`moodle_app` and `moodle_readonly`, and the API was exercised end to end
(login → assignment → submission → grade) with the app connected as
`moodle_app` with row-level security on. The GCP commands themselves have not
been executed yet on this project.

Replace every `<...>` placeholder. Commands are PowerShell, the shell used on
the development machine.

## 0. Prerequisites (one-time)

```powershell
winget install --id Google.CloudSDK -e      # then open a NEW terminal
gcloud init                                  # sign in, pick/create a project
```

```powershell
$PROJECT_ID = "<your-project-id>"
$REGION     = "europe-west1"
$INSTANCE   = "boun-moodle-db"
$DB         = "boun_moodle"

gcloud config set project $PROJECT_ID
gcloud billing accounts list                 # link one if the project has none
gcloud billing projects link $PROJECT_ID --billing-account=<ACCOUNT_ID>
gcloud services enable sqladmin.googleapis.com run.googleapis.com `
  cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com
```

You also need a `psql` client for the policy scripts (there is none on this
machine yet):

```powershell
winget install --id PostgreSQL.PostgreSQL.16 -e
# opens a new shell; otherwise call it by full path:
# & 'C:\Program Files\PostgreSQL\16\bin\psql.exe' --version
```

## 1. Create the Cloud SQL instance

`db-f1-micro` is the cheapest shared-core tier and only exists in the Enterprise
edition, so `--edition=ENTERPRISE` is required.

```powershell
gcloud sql instances create $INSTANCE `
  --database-version=POSTGRES_16 --edition=ENTERPRISE `
  --tier=db-f1-micro --region=$REGION `
  --storage-size=10GB --storage-auto-increase `
  --backup --backup-start-time=03:00

gcloud sql databases create $DB --instance=$INSTANCE
gcloud sql users set-password postgres --instance=$INSTANCE --prompt-for-password
```

Keep the `postgres` password safe: it is the schema owner, used only for
migrations and the policy script. The application never uses it.

## 2. Put the schema on Cloud SQL (migrations)

`migrations/` is committed; the schema is created by `flask db upgrade`, never by
`db.create_all()`.

Start the Cloud SQL Auth Proxy in a **separate terminal** (it forwards
`127.0.0.1:5433` to the instance; 5433 because the local docker Postgres owns
5432). It needs Application Default Credentials:

```powershell
gcloud auth application-default login
gcloud components install cloud-sql-proxy      # if cloud-sql-proxy is not found
cloud-sql-proxy "${PROJECT_ID}:${REGION}:${INSTANCE}" --port 5433
```

In the project terminal:

```powershell
$env:DATABASE_URL = "postgresql+psycopg2://postgres:<postgres password>@127.0.0.1:5433/$DB"
$env:AUTH_DEV_MODE = "true"   # local CLI only: lets the start-up secret check pass
.\.venv\Scripts\flask.exe --app wsgi db upgrade
.\.venv\Scripts\flask.exe --app wsgi seed
```

> `AUTH_DEV_MODE=true` here only relaxes the start-up secret check for this local
> process. **Never** set it on Cloud Run.

`seed` is optional: it inserts the demo users (`demo1234`), courses and
enrollments used in the video. Remove `$env:AUTH_DEV_MODE` after this step.

## 3. Database roles, grants and row-level security

Run as `postgres` — it owns the tables (migrations run as `postgres` too):

```powershell
$env:PGPASSWORD = "<postgres password>"
& 'C:\Program Files\PostgreSQL\16\bin\psql.exe' `
  "host=127.0.0.1 port=5433 user=postgres dbname=$DB" `
  -v app_password='<app password>' -v readonly_password='<readonly password>' `
  -f db/policies.sql
```

Passwords: use random alphanumerics so they can be pasted into a URL without
percent-encoding:

```powershell
python -c "import secrets,string; print(''.join(secrets.choice(string.ascii_letters+string.digits) for _ in range(32)))"
```

Prove the policies (every line must be `OK`):

```powershell
$env:PGPASSWORD = '<app password>'
& 'C:\Program Files\PostgreSQL\16\bin\psql.exe' `
  "host=127.0.0.1 port=5433 user=moodle_app dbname=$DB" -f db/verify_policies.sql

$env:PGPASSWORD = '<readonly password>'
& 'C:\Program Files\PostgreSQL\16\bin\psql.exe' `
  "host=127.0.0.1 port=5433 user=moodle_readonly dbname=$DB" -f db/verify_policies.sql
```

Re-run `db/policies.sql` after **every** migration that adds a table. The script
is idempotent; existing tables keep their grants, new tables get the default
privileges, and only the policies need re-creating.

## 4. Secrets in Secret Manager

`SECRET_KEY` and `JWT_SECRET_KEY` must be real random values (the JWT key at
least 32 bytes) or the app refuses to start when `AUTH_DEV_MODE=false`
(`app/auth/secrets_check.py`). `DATABASE_URL` uses the Cloud SQL unix socket and
the **`moodle_app`** user:

```powershell
$env:DATABASE_URL = "postgresql+psycopg2://moodle_app:<app password>@/$DB?host=/cloudsql/${PROJECT_ID}:${REGION}:${INSTANCE}"

$env:DATABASE_URL        | Set-Content -NoNewline -Encoding ascii dburl.tmp
gcloud secrets create DATABASE_URL --data-file=dburl.tmp
Remove-Item dburl.tmp

python -c "import secrets; print(secrets.token_urlsafe(48))" | Set-Content -NoNewline -Encoding ascii key.tmp
gcloud secrets create SECRET_KEY     --data-file=key.tmp
python -c "import secrets; print(secrets.token_urlsafe(48))" | Set-Content -NoNewline -Encoding ascii key.tmp
gcloud secrets create JWT_SECRET_KEY --data-file=key.tmp
Remove-Item key.tmp
```

If a secret already exists, add a new version instead:
`gcloud secrets versions add DATABASE_URL --data-file=dburl.tmp`.

Do not commit `dburl.tmp` / `key.tmp`; `.gitignore` does not cover them, but
delete them immediately as above.

## 5. Build and deploy to Cloud Run

```powershell
gcloud artifacts repositories create moodle `
  --repository-format=docker --location=$REGION

gcloud builds submit `
  --tag "$REGION-docker.pkg.dev/$PROJECT_ID/moodle/boun-moodle:latest"

$PROJECT_NUMBER = gcloud projects describe $PROJECT_ID --format='value(projectNumber)'
gcloud projects add-iam-policy-binding $PROJECT_ID `
  --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" `
  --role="roles/cloudsql.client"

gcloud run deploy boun-moodle `
  --image="$REGION-docker.pkg.dev/$PROJECT_ID/moodle/boun-moodle:latest" `
  --region=$REGION --allow-unauthenticated `
  --add-cloudsql-instances="${PROJECT_ID}:${REGION}:${INSTANCE}" `
  --set-secrets="DATABASE_URL=DATABASE_URL:latest,SECRET_KEY=SECRET_KEY:latest,JWT_SECRET_KEY=JWT_SECRET_KEY:latest" `
  --set-env-vars="AUTH_DEV_MODE=false,EXTERNAL_TIMEOUT=5,JWT_ACCESS_TOKEN_MINUTES=60" `
  --memory=512Mi --cpu=1 --min-instances=0 --max-instances=3
```

Notes:

- `--add-cloudsql-instances` mounts `/cloudsql/<connection name>`; without it
  the unix socket in `DATABASE_URL` does not exist.
- `--allow-unauthenticated` makes the URL callable by graders/Postman. The API
  itself is protected by JWT and roles.
- `--min-instances=0` keeps the cost at ~$0 when nobody uses the service.
- Cloud Run terminates TLS, so the service URL is HTTPS (the requirement).

## 6. Smoke test

```powershell
$URL = gcloud run services describe boun-moodle --region=$REGION --format='value(status.url)'

curl.exe "$URL/health"
curl.exe "$URL/api/v1/courses"
curl.exe -X POST "$URL/api/v1/auth/login" -H "Content-Type: application/json" `
  --data '@login.json'          # {"email":"admin@bogazici.edu.tr","password":"demo1234"}
```

Or entirely in PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri "$URL/api/v1/auth/login" -ContentType 'application/json' `
  -Body '{"email":"admin@bogazici.edu.tr","password":"demo1234"}'
```

Check the DB role the service really uses:

```powershell
gcloud sql connect $INSTANCE --user=moodle_app --database=$DB
-- in psql:  SELECT current_user;   -- must print moodle_app
```

## 7. Operations

```powershell
gcloud run services logs read boun-moodle --region=$REGION --limit=50
gcloud run revisions list --service=boun-moodle --region=$REGION

# stop the instance between work sessions (saves ~$10/month; data is kept)
gcloud sql instances patch $INSTANCE --activation-policy=NEVER
gcloud sql instances patch $INSTANCE --activation-policy=ALWAYS

# after a new migration that adds a table
.\.venv\Scripts\flask.exe --app wsgi db upgrade   # as postgres, via the proxy
# then re-run db/policies.sql (section 3)
```

## 8. Local rehearsal (already verified)

This is the same sequence without GCP, useful to reproduce before touching the
cloud or when the demo machine has no network:

```powershell
docker compose up -d db
$env:DATABASE_URL = "postgresql+psycopg2://moodle:moodle@localhost:5432/boun_moodle"
$env:AUTH_DEV_MODE = "true"
.\.venv\Scripts\flask.exe --app wsgi db upgrade
.\.venv\Scripts\flask.exe --app wsgi seed

# policies, run inside the container (no local psql needed)
docker compose exec -T db psql -U moodle -d boun_moodle `
  -v app_password='<app password>' -v readonly_password='<readonly password>' -f - < db/policies.sql

# verify as each role
docker compose exec -T db psql -U moodle_app      -d boun_moodle -f - < db/verify_policies.sql
docker compose exec -T db psql -U moodle_readonly -d boun_moodle -f - < db/verify_policies.sql
```

The app can then be exercised as `moodle_app` with RLS active by pointing
`DATABASE_URL` at `moodle_app:<app password>@localhost:5432/boun_moodle`.
(Python's `TestConfig` still uses in-memory SQLite, so `pytest` does not
exercise the policies; `verify_policies.sql` is the evidence.)

## 9. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Cloud Run revision fails, log: `RuntimeError: Refusing to start with insecure secrets` | placeholder/missing `SECRET_KEY` or `JWT_SECRET_KEY`, or JWT key < 32 bytes | set both secrets; regenerate with `secrets.token_urlsafe(48)` |
| `could not connect to server: "/cloudsql/<name>"` | `--add-cloudsql-instances` missing, or the service account lacks `roles/cloudsql.client` | add the flag; grant the role (section 5) |
| `FATAL: password authentication failed` | wrong role, or the password is not percent-encoded in `DATABASE_URL` | use `moodle_app`; use alphanumeric passwords |
| `permission denied for table <x>` | policies not applied, or applied as a non-owner, or a new table was added | re-run `db/policies.sql` as `postgres` |
| writes to `submissions`/`grades` rejected by RLS | request was not authenticated, so `app.user_id` was never set | send `Authorization: Bearer <token>`; keep `AUTH_DEV_MODE=false` in production |
| `flask db upgrade` exits with the secret-check error | CLI runs in production mode without secrets | set `AUTH_DEV_MODE=true` **for that local command only**, or export real secrets |
| `relation "<x>" does not exist` | schema not migrated | run `db upgrade` against the instance |
| tests fail locally after pulling | stale SQLite file / missing deps | `pip install -r requirements-dev.txt && pytest -q` |
