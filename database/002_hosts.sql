BEGIN;

CREATE TYPE public.kashrut AS ENUM ('any','kosher','mehadrin');
CREATE TYPE public.meal AS ENUM ('friday_dinner','saturday_lunch','seuda_shlishit');

CREATE FUNCTION public.valid_meals(items public.meal[], sleeping boolean)
RETURNS boolean LANGUAGE sql IMMUTABLE STRICT SET search_path = '' AS $$
    SELECT (sleeping OR cardinality(items) > 0)
        AND coalesce(array_ndims(items),1) = 1
        AND cardinality(items) <= 3
        AND cardinality(items) = (SELECT count(DISTINCT item) FROM unnest(items) AS item)
$$;

CREATE TABLE public.host_profiles (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    address text CHECK (length(btrim(address)) BETWEEN 1 AND 300),
    neighborhood text CHECK (length(btrim(neighborhood)) BETWEEN 1 AND 120),
    about_family text CHECK (length(btrim(about_family)) BETWEEN 1 AND 2000),
    approved_by uuid,
    reviewer_role text GENERATED ALWAYS AS ('admin'::text) STORED,
    FOREIGN KEY (approved_by,reviewer_role) REFERENCES public.user_roles(user_id,role),
    CHECK ((application_status IN ('approved','suspended')) = (approved_by IS NOT NULL)),
    CHECK (approved_by <> user_id),
    approved_host_id uuid GENERATED ALWAYS AS
        (CASE WHEN application_status='approved' THEN user_id END) STORED UNIQUE,
    full_name text NOT NULL CHECK (length(btrim(full_name)) BETWEEN 1 AND 120),
    phone text NOT NULL CHECK (phone ~ '^\+?[0-9]{7,15}$'),
    city text NOT NULL CHECK (btrim(city) <> ''),
    capacity smallint NOT NULL CHECK (capacity > 0),
    sleeping boolean NOT NULL DEFAULT false,
    allowed_meals public.meal[] NOT NULL CHECK (public.valid_meals(allowed_meals,sleeping)),
    kashrut_level public.kashrut NOT NULL,
    application_status text NOT NULL DEFAULT 'pending'
        CHECK (application_status IN ('pending','approved','rejected','suspended')),
    created_at timestamptz NOT NULL DEFAULT now()
);
-- Applicants have an Auth identity before they qualify for host privileges.
ALTER TABLE public.user_roles ADD COLUMN host_profile_id uuid GENERATED ALWAYS AS
    (CASE WHEN role='host' THEN user_id END) STORED
    REFERENCES public.host_profiles(approved_host_id);
CREATE INDEX host_reviewer ON public.host_profiles(approved_by);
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
