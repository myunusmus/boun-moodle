-- =============================================================================
-- Verify the role-based policies of db/policies.sql   (owner: Person 2)
-- =============================================================================
-- Connect AS THE ROLE YOU WANT TO CHECK and run:
--
--   psql "postgresql://moodle_app:<pw>@<host>:5432/boun_moodle"      -f db/verify_policies.sql
--   psql "postgresql://moodle_readonly:<pw>@<host>:5432/boun_moodle" -f db/verify_policies.sql
--
-- Every check prints "OK ..." or stops with "FAIL ...". Everything runs inside
-- one transaction that is ROLLED BACK at the end: no data is left behind.
-- Good for the demo video.
-- =============================================================================

\set ON_ERROR_STOP on
\set QUIET on
SELECT current_user = 'moodle_app'      AS is_app,
       current_user = 'moodle_readonly' AS is_readonly \gset
\if :is_app
\elif :is_readonly
\else
  \echo 'Connect as moodle_app or moodle_readonly to verify the policies.'
  \quit
\endif
\echo
\echo 'Checking database policies as role:' :USER
\echo

BEGIN;

\if :is_app
-- ---------------------------------------------------------------------------
-- moodle_app: no schema changes, no account deletion, RLS on writes
-- ---------------------------------------------------------------------------
DO $$
DECLARE
    student_a int; student_b int; teacher int; other_teacher int;
    course int; hw int; sub_a int; sub_b int; n int;
BEGIN
    -- 1. Schema changes are impossible --------------------------------------
    BEGIN
        EXECUTE 'DROP TABLE grades';
        RAISE EXCEPTION 'FAIL moodle_app could DROP TABLE grades';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   DROP TABLE grades            -> permission denied';
    END;
    BEGIN
        EXECUTE 'CREATE TABLE hacked (id int)';
        RAISE EXCEPTION 'FAIL moodle_app could CREATE TABLE';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   CREATE TABLE                 -> permission denied';
    END;
    BEGIN
        EXECUTE 'ALTER TABLE users ADD COLUMN is_hacked boolean';
        RAISE EXCEPTION 'FAIL moodle_app could ALTER TABLE users';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   ALTER TABLE users            -> permission denied';
    END;
    BEGIN
        EXECUTE 'TRUNCATE submissions';
        RAISE EXCEPTION 'FAIL moodle_app could TRUNCATE submissions';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   TRUNCATE submissions         -> permission denied';
    END;
    BEGIN
        DELETE FROM users;
        RAISE EXCEPTION 'FAIL moodle_app could DELETE FROM users';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   DELETE FROM users            -> permission denied';
    END;

    -- Test data (rolled back at the end) -------------------------------------
    INSERT INTO users (email, full_name, role, created_at) VALUES
        ('zz.verify.a@std.bogazici.edu.tr', 'Verify Student A', 'student', now()) RETURNING id INTO student_a;
    INSERT INTO users (email, full_name, role, created_at) VALUES
        ('zz.verify.b@std.bogazici.edu.tr', 'Verify Student B', 'student', now()) RETURNING id INTO student_b;
    INSERT INTO users (email, full_name, role, created_at) VALUES
        ('zz.verify.t@bogazici.edu.tr', 'Verify Teacher', 'instructor', now()) RETURNING id INTO teacher;
    INSERT INTO users (email, full_name, role, created_at) VALUES
        ('zz.verify.o@bogazici.edu.tr', 'Verify Other Teacher', 'instructor', now()) RETURNING id INTO other_teacher;
    INSERT INTO courses (code, title, credits, term, section, instructor_id, created_at) VALUES
        ('ZZZ 999', 'Policy check', 3, '2099-Fall', 1, teacher, now()) RETURNING id INTO course;
    INSERT INTO assignments (course_id, title, due_at, max_points, created_at) VALUES
        (course, 'HW', now() + interval '1 day', 100, now()) RETURNING id INTO hw;

    -- 2. Nobody logged in: no writes at all -----------------------------------
    PERFORM set_config('app.user_id', '', true);
    BEGIN
        INSERT INTO submissions (assignment_id, student_id, content, is_late, submitted_at)
        VALUES (hw, student_a, 'x', false, now());
        RAISE EXCEPTION 'FAIL submission written without a logged-in user';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   no user: INSERT submission   -> rejected by RLS';
    END;

    -- 3. Students: own submission only ----------------------------------------
    PERFORM set_config('app.user_id', student_a::text, true);
    BEGIN
        INSERT INTO submissions (assignment_id, student_id, content, is_late, submitted_at)
        VALUES (hw, student_b, 'on behalf of B', false, now());
        RAISE EXCEPTION 'FAIL student A submitted for student B';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   student A submits for B      -> rejected by RLS';
    END;
    INSERT INTO submissions (assignment_id, student_id, content, is_late, submitted_at)
    VALUES (hw, student_a, 'my answer', false, now()) RETURNING id INTO sub_a;
    RAISE NOTICE 'OK   student A submits own work   -> allowed';

    PERFORM set_config('app.user_id', student_b::text, true);
    INSERT INTO submissions (assignment_id, student_id, content, is_late, submitted_at)
    VALUES (hw, student_b, 'B answer', false, now()) RETURNING id INTO sub_b;

    PERFORM set_config('app.user_id', student_a::text, true);
    UPDATE submissions SET content = 'overwritten by A' WHERE id = sub_b;
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n <> 0 THEN RAISE EXCEPTION 'FAIL student A changed student B''s submission'; END IF;
    RAISE NOTICE 'OK   student A edits B''s work     -> 0 rows changed';
    BEGIN
        UPDATE submissions SET student_id = student_b WHERE id = sub_a;
        RAISE EXCEPTION 'FAIL student A handed a submission to student B';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   student A reassigns own work -> rejected by RLS';
    END;

    -- 4. Grades: only the course's instructor (or an admin) -------------------
    BEGIN
        INSERT INTO grades (submission_id, points, graded_by, graded_at)
        VALUES (sub_a, 100, student_a, now());
        RAISE EXCEPTION 'FAIL student graded their own submission';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   student grades own work      -> rejected by RLS';
    END;

    PERFORM set_config('app.user_id', other_teacher::text, true);
    BEGIN
        INSERT INTO grades (submission_id, points, graded_by, graded_at)
        VALUES (sub_a, 100, other_teacher, now());
        RAISE EXCEPTION 'FAIL an instructor graded another instructor''s course';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   other course''s instructor    -> rejected by RLS';
    END;

    PERFORM set_config('app.user_id', teacher::text, true);
    BEGIN
        INSERT INTO grades (submission_id, points, graded_by, graded_at)
        VALUES (sub_a, 90, other_teacher, now());
        RAISE EXCEPTION 'FAIL grade recorded under someone else''s name';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   graded_by = someone else     -> rejected by RLS';
    END;
    INSERT INTO grades (submission_id, points, graded_by, graded_at)
    VALUES (sub_a, 90, teacher, now());
    RAISE NOTICE 'OK   course instructor grades     -> allowed';

    PERFORM set_config('app.user_id', student_a::text, true);
    UPDATE grades SET points = 100 WHERE submission_id = sub_a;
    GET DIAGNOSTICS n = ROW_COUNT;
    IF n <> 0 THEN RAISE EXCEPTION 'FAIL student raised their own grade'; END IF;
    RAISE NOTICE 'OK   student raises own grade     -> 0 rows changed';
END $$;
\endif

\if :is_readonly
-- ---------------------------------------------------------------------------
-- moodle_readonly: reads only, never password hashes
-- ---------------------------------------------------------------------------
DO $$
DECLARE n int;
BEGIN
    SELECT count(*) INTO n FROM users;
    RAISE NOTICE 'OK   SELECT users (% rows)         -> allowed', n;
    BEGIN
        PERFORM password_hash FROM users LIMIT 1;
        RAISE EXCEPTION 'FAIL moodle_readonly can read password hashes';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK   SELECT users.password_hash  -> permission denied';
    END;
    BEGIN
        UPDATE courses SET title = title;
        RAISE EXCEPTION 'FAIL moodle_readonly could UPDATE courses';
    EXCEPTION WHEN insufficient_privilege OR read_only_sql_transaction THEN
        RAISE NOTICE 'OK   UPDATE courses               -> rejected';
    END;
    BEGIN
        EXECUTE 'DROP TABLE grades';
        RAISE EXCEPTION 'FAIL moodle_readonly could DROP TABLE grades';
    EXCEPTION WHEN insufficient_privilege OR read_only_sql_transaction THEN
        RAISE NOTICE 'OK   DROP TABLE grades            -> rejected';
    END;
END $$;
\endif

ROLLBACK;
\echo
\echo 'All policy checks passed (changes rolled back).'
