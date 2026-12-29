BEGIN;

-- #3: Keep the existing FOR SHARE check, but run it only on new assignments.
DROP TRIGGER guest_institution_active ON public.guest_profiles;
CREATE TRIGGER guest_institution_insert BEFORE INSERT ON public.guest_profiles
    FOR EACH ROW EXECUTE FUNCTION public.require_active_guest_institution();
CREATE TRIGGER guest_institution_change BEFORE UPDATE ON public.guest_profiles
    FOR EACH ROW WHEN (OLD.institution_id IS DISTINCT FROM NEW.institution_id)
    EXECUTE FUNCTION public.require_active_guest_institution();

-- #4: A completed stay still occupies the guest's date. PostgreSQL arbitrates
-- competing acceptances across groups, including transactions racing to commit.
CREATE UNIQUE INDEX guest_booked_date ON public.requests (guest_id, hosting_date)
    WHERE status IN ('accepted','completed');

-- #5-6: Recheck eligibility only when assigning or changing booking details.
CREATE OR REPLACE FUNCTION public.guard_assignment() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    IF TG_OP = 'UPDATE' AND OLD.status = 'completed' AND
       (OLD.status, OLD.guest_id, OLD.host_id, OLD.hosting_date) IS DISTINCT FROM
       (NEW.status, NEW.guest_id, NEW.host_id, NEW.hosting_date) THEN
        RAISE EXCEPTION 'Completed hosting is final' USING ERRCODE = '23514';
    END IF;

    IF NEW.status = 'completed' THEN
        IF TG_OP = 'INSERT' OR OLD.status NOT IN ('accepted','completed') OR
           (OLD.guest_id, OLD.host_id, OLD.hosting_date) IS DISTINCT FROM
           (NEW.guest_id, NEW.host_id, NEW.hosting_date) THEN
            RAISE EXCEPTION 'Accept the same stay before completion' USING ERRCODE = '23514';
        END IF;
        IF OLD.status = 'accepted' AND
           NEW.hosting_date > (statement_timestamp() AT TIME ZONE 'Asia/Jerusalem')::date THEN
            RAISE EXCEPTION 'Cannot complete a future stay' USING ERRCODE = '23514';
        END IF;
    ELSIF NEW.status = 'accepted' AND (
        TG_OP = 'INSERT' OR OLD.status <> 'accepted' OR
        (OLD.host_id, OLD.guest_id, OLD.hosting_date, OLD.cities, OLD.guests_count,
         OLD.meals, OLD.sleeping, OLD.kashrut_level) IS DISTINCT FROM
        (NEW.host_id, NEW.guest_id, NEW.hosting_date, NEW.cities, NEW.guests_count,
         NEW.meals, NEW.sleeping, NEW.kashrut_level)
    ) THEN
        PERFORM 1 FROM public.host_profiles h
        JOIN public.user_roles r ON r.host_profile_id = h.user_id
        WHERE h.user_id = NEW.host_id AND h.application_status = 'approved'
            AND h.city = ANY(NEW.cities) FOR SHARE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Approved host in a requested city required' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

-- Keep historical admin attribution after role removal. Authorization is
-- checked against the current role while the administrative transaction runs.
ALTER TABLE public.host_profiles DROP CONSTRAINT host_profiles_approved_by_reviewer_role_fkey;
ALTER TABLE public.host_profiles DROP COLUMN reviewer_role;
ALTER TABLE public.host_profiles ADD CONSTRAINT host_profiles_approved_by_fkey
    FOREIGN KEY (approved_by) REFERENCES auth.users(id);
ALTER TABLE public.host_invitations DROP CONSTRAINT host_invitations_created_by_creator_role_fkey;
ALTER TABLE public.host_invitations DROP COLUMN creator_role;
ALTER TABLE public.host_invitations ADD CONSTRAINT host_invitations_created_by_fkey
    FOREIGN KEY (created_by) REFERENCES auth.users(id);

CREATE FUNCTION public.assert_current_admin(p_admin uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    PERFORM 1 FROM public.user_roles WHERE user_id=p_admin AND role='admin' FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Administrator required' USING ERRCODE='42501'; END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.check_host_actor() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF NEW.approved_by IS NOT NULL AND
       (TG_OP='INSERT' OR OLD.approved_by IS DISTINCT FROM NEW.approved_by) THEN
        PERFORM public.assert_current_admin(NEW.approved_by);
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER check_host_actor BEFORE INSERT OR UPDATE OF approved_by
ON public.host_profiles FOR EACH ROW EXECUTE FUNCTION public.check_host_actor();

CREATE OR REPLACE FUNCTION public.guard_invitation() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF TG_OP='UPDATE' AND (OLD.used_by IS NOT NULL OR
       (OLD.created_at,OLD.expires_at,OLD.token_hash,OLD.created_by)
       IS DISTINCT FROM (NEW.created_at,NEW.expires_at,NEW.token_hash,NEW.created_by)) THEN
        RAISE EXCEPTION 'Immutable invitation' USING ERRCODE='23514';
    END IF;
    IF TG_OP='INSERT' THEN PERFORM public.assert_current_admin(NEW.created_by); END IF;
    IF NEW.used_by IS NOT NULL THEN NEW.used_at=clock_timestamp(); END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.prevent_guest_for_suspended_host() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    -- Serialize role changes with suspension and restoration before checking
    -- the host profile, including when a guest registration races suspension.
    PERFORM 1 FROM auth.users WHERE id=NEW.user_id FOR UPDATE;
    IF NEW.role='guest' AND EXISTS (
        SELECT 1 FROM public.host_profiles
        WHERE user_id=NEW.user_id AND application_status='suspended'
    ) THEN RAISE EXCEPTION 'Suspended host identity reserved' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER prevent_guest_for_suspended_host BEFORE INSERT OR UPDATE OF role,user_id
ON public.user_roles FOR EACH ROW EXECUTE FUNCTION public.prevent_guest_for_suspended_host();

CREATE FUNCTION public.prevent_suspension_with_future_bookings() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    IF NEW.application_status='suspended' AND OLD.application_status<>'suspended'
       AND EXISTS (
           SELECT 1 FROM public.requests WHERE host_id=NEW.user_id AND status='accepted'
           AND hosting_date>(statement_timestamp() AT TIME ZONE 'Asia/Jerusalem')::date
       ) THEN
        RAISE EXCEPTION 'Resolve future bookings before suspension' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER prevent_suspension_with_future_bookings
BEFORE UPDATE OF application_status ON public.host_profiles
FOR EACH ROW EXECUTE FUNCTION public.prevent_suspension_with_future_bookings();

CREATE FUNCTION public.approve_host(p_admin uuid,p_host uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE profile public.host_profiles%ROWTYPE;
BEGIN
    PERFORM public.assert_current_admin(p_admin);
    PERFORM 1 FROM auth.users WHERE id=p_host FOR UPDATE;
    SELECT * INTO profile FROM public.host_profiles WHERE user_id=p_host FOR UPDATE;
    IF NOT FOUND OR profile.application_status<>'pending' THEN
        RAISE EXCEPTION 'Pending host required' USING ERRCODE='23514';
    END IF;
    IF EXISTS(SELECT 1 FROM public.user_roles WHERE user_id=p_host AND role<>'host') THEN
        RAISE EXCEPTION 'Incompatible account role' USING ERRCODE='23514';
    END IF;
    UPDATE public.host_profiles SET application_status='approved',approved_by=p_admin
      WHERE user_id=p_host;
    INSERT INTO public.user_roles(user_id,role) VALUES(p_host,'host')
      ON CONFLICT(user_id) DO UPDATE SET role='host';
    RETURN jsonb_build_object('user_id',p_host,'application_status','approved');
END;
$$;

CREATE FUNCTION public.suspend_host(p_admin uuid,p_host uuid,p_reopen_future boolean DEFAULT false)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE affected integer;
BEGIN
    PERFORM public.assert_current_admin(p_admin);
    PERFORM 1 FROM auth.users WHERE id=p_host FOR UPDATE;
    PERFORM 1 FROM public.host_profiles WHERE user_id=p_host
      AND application_status='approved' FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Approved host required' USING ERRCODE='23514'; END IF;
    IF EXISTS(SELECT 1 FROM public.requests WHERE host_id=p_host AND status='accepted'
        AND hosting_date>(statement_timestamp() AT TIME ZONE 'Asia/Jerusalem')::date)
       AND NOT p_reopen_future THEN
        RAISE EXCEPTION 'Explicit future booking policy required' USING ERRCODE='23514';
    END IF;
    UPDATE public.requests SET status='open',host_id=NULL
      WHERE host_id=p_host AND status='accepted'
      AND hosting_date>(statement_timestamp() AT TIME ZONE 'Asia/Jerusalem')::date
      AND p_reopen_future;
    GET DIAGNOSTICS affected=ROW_COUNT;
    DELETE FROM public.user_roles WHERE user_id=p_host AND role='host';
    UPDATE public.host_profiles SET application_status='suspended' WHERE user_id=p_host;
    RETURN jsonb_build_object('user_id',p_host,'application_status','suspended','reopened',affected);
END;
$$;

CREATE FUNCTION public.restore_host(p_admin uuid,p_host uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    PERFORM public.assert_current_admin(p_admin);
    PERFORM 1 FROM auth.users WHERE id=p_host FOR UPDATE;
    PERFORM 1 FROM public.host_profiles WHERE user_id=p_host
       AND application_status='suspended' FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Suspended host required' USING ERRCODE='23514'; END IF;
    IF EXISTS(SELECT 1 FROM public.user_roles WHERE user_id=p_host AND role<>'host') THEN
       RAISE EXCEPTION 'Incompatible account role' USING ERRCODE='23514';
    END IF;
    UPDATE public.host_profiles SET application_status='approved' WHERE user_id=p_host;
    INSERT INTO public.user_roles(user_id,role) VALUES(p_host,'host')
      ON CONFLICT(user_id) DO UPDATE SET role='host';
    RETURN jsonb_build_object('user_id',p_host,'application_status','approved');
END;
$$;

-- Auth invitations create a real, confirmed-address-bound Auth identity.
-- The trusted backend calls inviteUserByEmail, then this transaction.
CREATE FUNCTION public.create_invited_host(p_admin uuid,p_user uuid,p_email text,
 p_full_name text,p_phone text,p_city text,p_capacity smallint,p_meals public.meal[],
 p_sleeping boolean,p_kashrut public.kashrut,p_address text DEFAULT NULL,
 p_neighborhood text DEFAULT NULL,p_about_family text DEFAULT NULL) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
    PERFORM public.assert_current_admin(p_admin);
    PERFORM 1 FROM auth.users WHERE id=p_user AND lower(email)=lower(p_email)
       AND email_confirmed_at IS NULL FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Fresh invited Auth identity required' USING ERRCODE='23514'; END IF;
    INSERT INTO public.host_profiles(user_id,full_name,phone,city,capacity,allowed_meals,
       sleeping,kashrut_level,address,neighborhood,about_family,created_at)
    VALUES(p_user,p_full_name,p_phone,p_city,p_capacity,p_meals,p_sleeping,p_kashrut,
       p_address,p_neighborhood,p_about_family,now());
    RETURN p_user;
END;
$$;

REVOKE ALL ON FUNCTION public.assert_current_admin(uuid),
 public.check_host_actor(),public.prevent_guest_for_suspended_host(),
 public.prevent_suspension_with_future_bookings(),
 public.approve_host(uuid,uuid),public.suspend_host(uuid,uuid,boolean),
 public.restore_host(uuid,uuid),
 public.create_invited_host(uuid,uuid,text,text,text,text,smallint,public.meal[],boolean,
 public.kashrut,text,text,text) FROM PUBLIC,anon,authenticated,service_role;
GRANT EXECUTE ON FUNCTION public.approve_host(uuid,uuid),
 public.suspend_host(uuid,uuid,boolean),public.restore_host(uuid,uuid),
 public.create_invited_host(uuid,uuid,text,text,text,text,smallint,public.meal[],boolean,
 public.kashrut,text,text,text) TO service_role;

COMMIT;