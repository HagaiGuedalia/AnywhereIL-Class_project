-- Run only inside a disposable local PostgreSQL database, never Supabase.
CREATE ROLE anon;
CREATE ROLE authenticated;
CREATE ROLE service_role BYPASSRLS;
CREATE SCHEMA auth;
CREATE TABLE auth.users (id uuid PRIMARY KEY);
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql AS $$
    SELECT nullif(current_setting('request.jwt.claim.sub', true), '')::uuid
$$;
GRANT USAGE ON SCHEMA auth TO authenticated;
GRANT EXECUTE ON FUNCTION auth.uid() TO authenticated;
\i /migration.sql

INSERT INTO auth.users VALUES
('00000000-0000-0000-0000-000000000001'),
('00000000-0000-0000-0000-000000000002'),
('00000000-0000-0000-0000-000000000003');
INSERT INTO public.institutions(id, name, active) VALUES
('10000000-0000-0000-0000-000000000001', 'Synthetic active institution', true),
('10000000-0000-0000-0000-000000000002', 'Synthetic inactive institution', false);
INSERT INTO public.guest_profiles(user_id,full_name,phone,institution_id) VALUES
('00000000-0000-0000-0000-000000000001','Fixture One','+972501234567','10000000-0000-0000-0000-000000000001'),
('00000000-0000-0000-0000-000000000002','Fixture Two','0501234567','10000000-0000-0000-0000-000000000001');

DO $$ BEGIN
    BEGIN
        INSERT INTO public.guest_profiles(user_id,full_name,phone,institution_id) VALUES
        ('00000000-0000-0000-0000-000000000003','Fixture','0501234567','10000000-0000-0000-0000-000000000002');
        RAISE EXCEPTION 'Inactive institution accepted';
    EXCEPTION WHEN check_violation THEN NULL; END;
    BEGIN
        INSERT INTO public.guest_profiles(user_id,full_name,phone,institution_id) VALUES
        ('00000000-0000-0000-0000-000000000003',' ','0501234567','10000000-0000-0000-0000-000000000001');
        RAISE EXCEPTION 'Blank name accepted';
    EXCEPTION WHEN check_violation THEN NULL; END;
    BEGIN
        INSERT INTO public.guest_profiles(user_id,full_name,phone,institution_id) VALUES
        ('00000000-0000-0000-0000-000000000001','Duplicate','0501234567','10000000-0000-0000-0000-000000000001');
        RAISE EXCEPTION 'Duplicate accepted';
    EXCEPTION WHEN unique_violation THEN NULL; END;
END $$;

SET ROLE service_role;
INSERT INTO public.guest_profiles(user_id,full_name,phone,institution_id) VALUES
('00000000-0000-0000-0000-000000000003','Service fixture','0501234567','10000000-0000-0000-0000-000000000001');
RESET ROLE;

SET ROLE authenticated;
SELECT set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',false);
DO $$ BEGIN
    IF (SELECT count(*) FROM public.guest_profiles) != 1 THEN
        RAISE EXCEPTION 'Owner isolation failed';
    END IF;
    IF (SELECT count(*) FROM public.institutions) != 1 THEN
        RAISE EXCEPTION 'Inactive institution visible';
    END IF;
    BEGIN
        DELETE FROM public.guest_profiles;
        RAISE EXCEPTION 'Browser role can delete profiles';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
RESET ROLE;
SET ROLE anon;
DO $$ BEGIN
    BEGIN
        PERFORM 1 FROM public.guest_profiles;
        RAISE EXCEPTION 'Anonymous profile access allowed';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
RESET ROLE;
SELECT 'PASS: migration, active institution, constraints, duplicate, owner RLS, anonymous denial' AS result;
