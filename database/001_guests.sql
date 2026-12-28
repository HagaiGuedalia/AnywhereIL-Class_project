BEGIN;

CREATE TABLE public.institutions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 200),
    active boolean NOT NULL DEFAULT true
);

CREATE UNIQUE INDEX institution_name ON public.institutions (lower(btrim(name)));

CREATE TABLE public.user_roles (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('guest','host','admin')),
    UNIQUE (user_id, role)
);

CREATE TABLE public.guest_profiles (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    role text GENERATED ALWAYS AS ('guest'::text) STORED,
    FOREIGN KEY (user_id, role) REFERENCES public.user_roles(user_id, role) ON DELETE CASCADE,
    full_name text NOT NULL CHECK (length(btrim(full_name)) BETWEEN 1 AND 120),
    phone text NOT NULL CHECK (phone ~ '^\+?[0-9]{7,15}$'),
    institution_id uuid NOT NULL REFERENCES public.institutions(id),
    gender text CHECK (length(gender) <= 80),
    religious_observance text CHECK (length(religious_observance) <= 200),
    allergies text CHECK (length(allergies) <= 1000),
    profile_photo_path text CHECK (
        length(profile_photo_path) BETWEEN 38 AND 512
        AND split_part(profile_photo_path,'/',1) = user_id::text
        AND profile_photo_path !~ '(^|/)[.]{1,2}(/|$)|//|[?#[:space:]]'
    ),
    about_me text CHECK (length(about_me) <= 2000),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX guest_institution ON public.guest_profiles(institution_id);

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

ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.user_roles FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.user_roles TO service_role;
GRANT SELECT ON public.user_roles TO authenticated;
CREATE POLICY user_roles_read ON public.user_roles
    FOR SELECT TO authenticated USING (user_id = (SELECT auth.uid()));

ALTER TABLE public.institutions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.institutions FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.institutions TO service_role;
GRANT SELECT ON public.institutions TO authenticated;
CREATE POLICY institutions_read ON public.institutions
    FOR SELECT TO authenticated USING (active);

ALTER TABLE public.guest_profiles ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.guest_profiles FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.guest_profiles TO service_role;
GRANT SELECT ON public.guest_profiles TO authenticated;
CREATE POLICY guest_profiles_read ON public.guest_profiles
    FOR SELECT TO authenticated USING (user_id = (SELECT auth.uid()));

COMMIT;
