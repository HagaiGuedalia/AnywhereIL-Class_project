BEGIN;

-- Save the application and use the invitation in one transaction, so one link
-- can never register two families. Approval stays a separate admin decision.
-- Returns saved, unknown, used or expired. Only saved changes data.
CREATE FUNCTION public.redeem_host_invitation(p_token_hash bytea,p_user uuid,
 p_full_name text,p_phone text,p_city text,p_capacity smallint,p_meals public.meal[],
 p_sleeping boolean,p_kashrut public.kashrut,p_address text DEFAULT NULL,
 p_neighborhood text DEFAULT NULL,p_about_family text DEFAULT NULL) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE invitation public.host_invitations%ROWTYPE;
BEGIN
    -- A second family with the same link waits here and then finds it used.
    SELECT * INTO invitation FROM public.host_invitations
      WHERE token_hash=p_token_hash FOR UPDATE;
    IF NOT FOUND THEN RETURN 'unknown'; END IF;
    IF invitation.used_by IS NOT NULL THEN RETURN 'used'; END IF;
    IF invitation.expires_at<=clock_timestamp() THEN RETURN 'expired'; END IF;
    INSERT INTO public.host_profiles(user_id,full_name,phone,city,capacity,allowed_meals,
       sleeping,kashrut_level,address,neighborhood,about_family)
    VALUES(p_user,p_full_name,p_phone,p_city,p_capacity,p_meals,p_sleeping,p_kashrut,
       p_address,p_neighborhood,p_about_family);
    UPDATE public.host_invitations SET used_by=p_user WHERE id=invitation.id;
    RETURN 'saved';
END;
$$;

REVOKE ALL ON FUNCTION public.redeem_host_invitation(bytea,uuid,text,text,text,smallint,
 public.meal[],boolean,public.kashrut,text,text,text) FROM PUBLIC,anon,authenticated,service_role;
GRANT EXECUTE ON FUNCTION public.redeem_host_invitation(bytea,uuid,text,text,text,smallint,
 public.meal[],boolean,public.kashrut,text,text,text) TO service_role;

COMMIT;
