-- Task 258: apply only to an approved Supabase TEST project after review.
-- No production/shared database changes or institution seeds are included.
BEGIN;

CREATE TABLE public.institutions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 200),
    active boolean NOT NULL DEFAULT true
);

CREATE TABLE public.guest_profiles (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name text NOT NULL CHECK (length(btrim(full_name)) BETWEEN 1 AND 120),
    phone text NOT NULL CHECK (phone ~ '^\+?[0-9]{7,15}$'),
    institution_id uuid NOT NULL REFERENCES public.institutions(id),
    gender text CHECK (length(gender) <= 80),
    religious_observance text CHECK (length(religious_observance) <= 200),
    allergies text CHECK (length(allergies) <= 1000),
    about_me text CHECK (length(about_me) <= 2000),
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.institutions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.guest_profiles ENABLE ROW LEVEL SECURITY;

-- Browser roles have read-only access; profile writes go through validated API.
REVOKE ALL ON public.institutions, public.guest_profiles FROM anon, authenticated;
GRANT SELECT ON public.institutions, public.guest_profiles TO authenticated;
CREATE POLICY institutions_active_read ON public.institutions
    FOR SELECT TO authenticated USING (active);
CREATE POLICY guest_profile_owner_read ON public.guest_profiles
    FOR SELECT TO authenticated USING ((SELECT auth.uid()) = user_id);
GRANT SELECT ON public.institutions TO service_role;
GRANT SELECT, INSERT ON public.guest_profiles TO service_role;

-- Enforce active institution for every insertion, including privileged API writes.
-- FOR SHARE serializes insertion against institution deactivation.
CREATE FUNCTION public.require_active_guest_institution() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    PERFORM 1 FROM public.institutions
    WHERE id = NEW.institution_id AND active FOR SHARE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Institution unavailable' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.require_active_guest_institution() FROM PUBLIC;
CREATE TRIGGER guest_institution_active
BEFORE INSERT OR UPDATE OF institution_id ON public.guest_profiles
FOR EACH ROW EXECUTE FUNCTION public.require_active_guest_institution();

COMMIT;
