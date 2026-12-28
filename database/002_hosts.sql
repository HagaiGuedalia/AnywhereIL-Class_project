BEGIN;

CREATE TYPE public.kashrut AS ENUM ('any','kosher','mehadrin');
CREATE TYPE public.meal AS ENUM ('friday_dinner','saturday_lunch','seuda_shlishit');

CREATE TABLE public.host_profiles (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    role text GENERATED ALWAYS AS ('host'::text) STORED,
    FOREIGN KEY (user_id, role) REFERENCES public.user_roles(user_id, role) ON DELETE CASCADE,
    full_name text NOT NULL CHECK (length(btrim(full_name)) BETWEEN 1 AND 120),
    phone text NOT NULL CHECK (phone ~ '^\+?[0-9]{7,15}$'),
    city text NOT NULL CHECK (btrim(city) <> ''),
    capacity smallint NOT NULL CHECK (capacity > 0),
    sleeping boolean NOT NULL DEFAULT false,
    allowed_meals public.meal[] NOT NULL CHECK (cardinality(allowed_meals) BETWEEN 1 AND 3
        AND array_position(allowed_meals,NULL) IS NULL),
    kashrut_level public.kashrut NOT NULL,
    application_status text NOT NULL DEFAULT 'pending'
        CHECK (application_status IN ('pending','approved','rejected','suspended')),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX host_search ON public.host_profiles(application_status,city,capacity);

CREATE TABLE public.host_invitations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    token_hash bytea UNIQUE NOT NULL CHECK (octet_length(token_hash)=32),
    created_by uuid NOT NULL,
    creator_role text GENERATED ALWAYS AS ('admin'::text) STORED,
    FOREIGN KEY (created_by, creator_role) REFERENCES public.user_roles(user_id, role),
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL CHECK (expires_at > created_at),
    used_by uuid REFERENCES public.host_profiles(user_id),
    used_at timestamptz,
    CHECK ((used_by IS NULL) = (used_at IS NULL)),
    CHECK (used_at >= created_at AND used_at < expires_at)
);
CREATE INDEX invitation_creator ON public.host_invitations(created_by);
CREATE INDEX invitation_host ON public.host_invitations(used_by);

CREATE FUNCTION public.guard_invitation() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND (OLD.used_by IS NOT NULL OR
        (OLD.created_at, OLD.expires_at, OLD.token_hash, OLD.created_by)
        IS DISTINCT FROM (NEW.created_at, NEW.expires_at, NEW.token_hash, NEW.created_by)) THEN
        RAISE EXCEPTION 'Immutable invitation' USING ERRCODE='23514';
    END IF;
    IF NEW.used_by IS NOT NULL THEN
        NEW.used_at := clock_timestamp();
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER guard_invitation BEFORE INSERT OR UPDATE ON public.host_invitations
FOR EACH ROW EXECUTE FUNCTION public.guard_invitation();

ALTER TABLE public.host_profiles ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.host_profiles FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.host_profiles TO service_role;
GRANT SELECT ON public.host_profiles TO authenticated;
CREATE POLICY host_profiles_read ON public.host_profiles
    FOR SELECT TO authenticated USING (user_id = (SELECT auth.uid()));

ALTER TABLE public.host_invitations ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.host_invitations FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.host_invitations TO service_role;

CREATE POLICY host_invitations_read ON public.host_invitations
    FOR SELECT TO authenticated USING (false);

COMMIT;
