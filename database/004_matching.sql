BEGIN;

CREATE TABLE public.matches (
    request_id uuid REFERENCES public.requests(id) ON DELETE CASCADE,
    host_id uuid REFERENCES public.host_profiles(user_id),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(request_id,host_id)
);
CREATE INDEX matched_host ON public.matches(host_id);
ALTER TABLE public.requests ADD CONSTRAINT selected_match
    FOREIGN KEY(id,host_id) REFERENCES public.matches(request_id,host_id);

CREATE TABLE public.feedback (
    request_id uuid REFERENCES public.requests(id) ON DELETE CASCADE,
    author_id uuid REFERENCES auth.users(id),
    rating smallint NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment text CHECK (length(comment)<=2000),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY(request_id,author_id)
);
CREATE INDEX feedback_author ON public.feedback(author_id);

CREATE FUNCTION public.check_feedback() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    PERFORM 1 FROM public.requests WHERE id=NEW.request_id
        AND status='completed' AND NEW.author_id IN (guest_id,host_id) FOR SHARE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Completed hosting participant required' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER participant_feedback BEFORE INSERT OR UPDATE ON public.feedback
FOR EACH ROW EXECUTE FUNCTION public.check_feedback();

CREATE FUNCTION public.guard_assignment() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
    IF TG_OP='UPDATE' AND OLD.status='completed' AND
       (OLD.status,OLD.guest_id,OLD.host_id) IS DISTINCT FROM (NEW.status,NEW.guest_id,NEW.host_id) THEN
        RAISE EXCEPTION 'Completed hosting is final' USING ERRCODE='23514';
    END IF;
    IF NEW.status='accepted' THEN
        PERFORM 1 FROM public.host_profiles h
        JOIN public.user_roles r ON r.host_profile_id=h.user_id
        WHERE h.user_id=NEW.host_id AND h.application_status='approved'
            AND h.city=ANY(NEW.cities) FOR SHARE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Host approval required' USING ERRCODE='23514';
        END IF;
    ELSIF NEW.status='completed' AND (TG_OP='INSERT' OR OLD.status NOT IN ('accepted','completed')
        OR OLD.host_id IS DISTINCT FROM NEW.host_id OR OLD.guest_id IS DISTINCT FROM NEW.guest_id) THEN
        RAISE EXCEPTION 'Accept before completion' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER guard_assignment BEFORE INSERT OR UPDATE ON public.requests
FOR EACH ROW EXECUTE FUNCTION public.guard_assignment();

ALTER TABLE public.matches ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.matches FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.matches TO service_role;
GRANT SELECT ON public.matches TO authenticated;
CREATE POLICY matches_read ON public.matches
    FOR SELECT TO authenticated USING (host_id = (SELECT auth.uid()));

ALTER TABLE public.feedback ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.feedback FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.feedback TO service_role;
GRANT SELECT ON public.feedback TO authenticated;
CREATE POLICY feedback_read ON public.feedback
    FOR SELECT TO authenticated USING (author_id = (SELECT auth.uid()));

COMMIT;
