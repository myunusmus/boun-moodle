-- =============================================================================
-- Role-based database security for BOUN Moodle (PostgreSQL / Cloud SQL)
-- Owner: Person 2.   Requirement: "Securing the database with role-based policies"
-- =============================================================================
--
-- WHAT THIS SCRIPT SETS UP
--
--   moodle_owner (whoever runs this script; on Cloud SQL the `postgres` user)
--       Owns the tables, runs migrations (`flask db upgrade`) and this script.
--       Never used by the running app.
--
--   moodle_app       LOGIN role used by the Flask app (DATABASE_URL on Cloud Run).
--       * SELECT / INSERT / UPDATE / DELETE on application tables, nothing else:
--         no CREATE, DROP, ALTER, TRUNCATE, no new schemas or databases.
--         Even a full SQL injection cannot change the schema.
--       * Cannot DELETE from `users` (the API has no "delete account" endpoint).
--       * Read-only on `alembic_version`, so it cannot fake the schema version.
--       * At most 20 connections.
--
--   moodle_readonly  LOGIN role for reporting / grading dashboards.
--       * SELECT only; every transaction is read-only; 30 s statement timeout.
--       * Cannot read `users.password_hash` (column-level privilege).
--
--   Row-Level Security on `submissions` and `grades` (defence in depth)
--       The app tells the database who the logged-in user is at the start of
--       every transaction (`app.user_id`, see app/auth/db_context.py). The
--       database then enforces, independently of the Python code:
--         * a student can only create / change their OWN submission;
--         * grades can only be written by the course's instructor or an admin;
--         * submissions and grades of a course can only be deleted by its
--           instructor or an admin;
--         * with no logged-in user (e.g. a bug, or a public endpoint) nothing
--           can be written to these two tables at all.
--       The user's role is looked up in `users`, it is not trusted from the app.
--       Reads are still checked by the API (so it can answer 403 vs 404 the
--       same way on SQLite and PostgreSQL).
--
-- HOW TO RUN  (after the tables exist, i.e. after `flask db upgrade`)
--
--   psql "postgresql://postgres@<host>:5432/boun_moodle" \
--        -v app_password='<strong password>' \
--        -v readonly_password='<another strong password>' \
--        -f db/policies.sql
--
--   Then point the app at the low-privilege role:
--   DATABASE_URL=postgresql+psycopg2://moodle_app:<password>@<host>:5432/boun_moodle
--
--   The script is idempotent: re-run it after every migration that adds a
--   table (future tables also get the grants automatically, see section 4).
--   Passwords are passed on the command line, never stored in this file.
--   Works without superuser rights (Cloud SQL): the runner needs CREATEROLE
--   and must own the tables. Tested on PostgreSQL 16.
--   Check the result with db/verify_policies.sql.
-- =============================================================================

\set ON_ERROR_STOP on

\if :{?app_password}
\else
  \echo 'Usage: psql <url> -v app_password=... -v readonly_password=... -f db/policies.sql'
  \quit
\endif
\if :{?readonly_password}
\else
  \echo 'Usage: psql <url> -v app_password=... -v readonly_password=... -f db/policies.sql'
  \quit
\endif

BEGIN;
SET LOCAL client_min_messages = warning;   -- hide "policy does not exist, skipping"

-- -----------------------------------------------------------------------------
-- 1. Login roles (created once, password and limits refreshed on every run).
--    New roles are NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS by default;
--    those attributes are not repeated here because a non-superuser (Cloud SQL)
--    may not even mention them. Section 6 verifies them instead.
-- -----------------------------------------------------------------------------
SELECT 'CREATE ROLE moodle_app'
 WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'moodle_app') \gexec
SELECT 'CREATE ROLE moodle_readonly'
 WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'moodle_readonly') \gexec

ALTER ROLE moodle_app      WITH LOGIN CONNECTION LIMIT 20 PASSWORD :'app_password';
ALTER ROLE moodle_readonly WITH LOGIN CONNECTION LIMIT 5  PASSWORD :'readonly_password';
ALTER ROLE moodle_readonly SET default_transaction_read_only = on;
ALTER ROLE moodle_readonly SET statement_timeout = '30s';

-- -----------------------------------------------------------------------------
-- 2. Database and schema: nobody gets anything by default (PUBLIC), the two
--    roles may connect and use (but not create objects in) schema public.
-- -----------------------------------------------------------------------------
SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', current_database()) \gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO moodle_app, moodle_readonly', current_database()) \gexec

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO moodle_app, moodle_readonly;

-- -----------------------------------------------------------------------------
-- 3. Table privileges (existing tables).
-- -----------------------------------------------------------------------------
REVOKE ALL ON ALL TABLES    IN SCHEMA public FROM PUBLIC, moodle_app, moodle_readonly;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC, moodle_app, moodle_readonly;

-- App: data manipulation only (no TRUNCATE / REFERENCES / TRIGGER, no DDL).
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO moodle_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO moodle_app;
-- Accounts are never deleted through the API.
REVOKE DELETE ON users FROM moodle_app;
-- Only migrations (run as the owner) may change the schema version.
SELECT 'REVOKE INSERT, UPDATE, DELETE ON alembic_version FROM moodle_app'
 WHERE to_regclass('public.alembic_version') IS NOT NULL \gexec

-- Read-only: everything except password hashes.
GRANT SELECT ON ALL TABLES IN SCHEMA public TO moodle_readonly;
REVOKE SELECT ON users FROM moodle_readonly;
GRANT SELECT (id, email, full_name, role, student_no, created_at) ON users TO moodle_readonly;

-- -----------------------------------------------------------------------------
-- 4. Default privileges: tables / sequences that the owner creates LATER
--    (new migrations) get the same grants automatically.
-- -----------------------------------------------------------------------------
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO moodle_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO moodle_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT ON TABLES TO moodle_readonly;

-- -----------------------------------------------------------------------------
-- 5. Row-Level Security on submissions and grades (writes only, see header).
-- -----------------------------------------------------------------------------

-- Id of the user the app is acting for in this transaction, NULL if none.
CREATE OR REPLACE FUNCTION app_current_user_id() RETURNS integer
    LANGUAGE sql STABLE AS
$$ SELECT NULLIF(current_setting('app.user_id', true), '')::integer $$;

-- Role of that user, read from the users table (not trusted from the app).
CREATE OR REPLACE FUNCTION app_current_role() RETURNS text
    LANGUAGE sql STABLE AS
$$ SELECT role FROM users WHERE id = app_current_user_id() $$;

-- True if the current user teaches the course that the assignment belongs to,
-- or is an admin.
CREATE OR REPLACE FUNCTION app_manages_assignment(p_assignment_id integer) RETURNS boolean
    LANGUAGE sql STABLE AS
$$ SELECT app_current_role() = 'admin'
       OR EXISTS (SELECT 1
                    FROM assignments a JOIN courses c ON c.id = a.course_id
                   WHERE a.id = p_assignment_id
                     AND c.instructor_id = app_current_user_id()) $$;

REVOKE ALL ON FUNCTION app_current_user_id(), app_current_role(),
                       app_manages_assignment(integer) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app_current_user_id(), app_current_role(),
                          app_manages_assignment(integer) TO moodle_app, moodle_readonly;

ALTER TABLE submissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE grades      ENABLE ROW LEVEL SECURITY;
-- (The table owner bypasses RLS, so migrations and `flask seed` keep working.)

-- submissions -----------------------------------------------------------------
DROP POLICY IF EXISTS submissions_read           ON submissions;
DROP POLICY IF EXISTS submissions_insert         ON submissions;
DROP POLICY IF EXISTS submissions_update         ON submissions;
DROP POLICY IF EXISTS submissions_delete         ON submissions;
DROP POLICY IF EXISTS submissions_readonly       ON submissions;

-- Reads are authorised by the API (see header).
CREATE POLICY submissions_read ON submissions
    FOR SELECT TO moodle_app USING (true);
-- Only the student themself can submit, never on behalf of someone else.
CREATE POLICY submissions_insert ON submissions
    FOR INSERT TO moodle_app
    WITH CHECK (student_id = app_current_user_id());
-- Resubmitting updates the student's own row; it cannot be handed to another student.
CREATE POLICY submissions_update ON submissions
    FOR UPDATE TO moodle_app
    USING      (student_id = app_current_user_id())
    WITH CHECK (student_id = app_current_user_id());
-- Deleting (course / assignment removal cascades): course instructor or admin.
CREATE POLICY submissions_delete ON submissions
    FOR DELETE TO moodle_app
    USING (app_manages_assignment(assignment_id));
CREATE POLICY submissions_readonly ON submissions
    FOR SELECT TO moodle_readonly USING (true);

-- grades ----------------------------------------------------------------------
DROP POLICY IF EXISTS grades_read     ON grades;
DROP POLICY IF EXISTS grades_write    ON grades;
DROP POLICY IF EXISTS grades_readonly ON grades;

CREATE POLICY grades_read ON grades
    FOR SELECT TO moodle_app USING (true);
-- INSERT / UPDATE / DELETE: only the instructor of the course or an admin,
-- and graded_by must be the person actually grading.
CREATE POLICY grades_write ON grades
    AS PERMISSIVE FOR ALL TO moodle_app
    USING (app_manages_assignment(
              (SELECT s.assignment_id FROM submissions s WHERE s.id = grades.submission_id)))
    WITH CHECK (graded_by = app_current_user_id()
                AND app_manages_assignment(
              (SELECT s.assignment_id FROM submissions s WHERE s.id = grades.submission_id)));
CREATE POLICY grades_readonly ON grades
    FOR SELECT TO moodle_readonly USING (true);

-- -----------------------------------------------------------------------------
-- 6. Sanity checks: abort (and roll everything back) if something is off.
-- -----------------------------------------------------------------------------
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles
                WHERE rolname IN ('moodle_app', 'moodle_readonly')
                  AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls OR rolreplication)) THEN
        RAISE EXCEPTION 'moodle_app / moodle_readonly must not have elevated attributes';
    END IF;
    IF has_schema_privilege('moodle_app', 'public', 'CREATE') THEN
        RAISE EXCEPTION 'moodle_app must not be able to create objects in schema public';
    END IF;
    IF has_column_privilege('moodle_readonly', 'users', 'password_hash', 'SELECT') THEN
        RAISE EXCEPTION 'moodle_readonly must not read users.password_hash';
    END IF;
END $$;

COMMIT;

\echo 'Database role policies applied: moodle_app, moodle_readonly, RLS on submissions and grades.'
