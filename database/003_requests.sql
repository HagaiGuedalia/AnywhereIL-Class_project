BEGIN;

CREATE TABLE public.requests (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    request_group_id uuid NOT NULL DEFAULT gen_random_uuid(),
    guest_id uuid NOT NULL REFERENCES public.guest_profiles(user_id),
    hosting_date date NOT NULL,
    cities text[] NOT NULL CHECK (cardinality(cities)>0 AND array_position(cities,NULL) IS NULL
        AND array_to_string(cities, ',') !~ '(^|,)[[:space:]]*(,|$)'),
    guests_count smallint NOT NULL CHECK (guests_count>0),
    meals public.meal[] NOT NULL CHECK (cardinality(meals) BETWEEN 1 AND 3
        AND array_position(meals,NULL) IS NULL),
    sleeping boolean NOT NULL DEFAULT false,
    kashrut_level public.kashrut NOT NULL DEFAULT 'any',
    notes text CHECK (length(notes)<=2000),
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open','accepted','cancelled','completed')),
    host_id uuid REFERENCES public.host_profiles(user_id),
    CHECK ((status IN ('accepted','completed')) = (host_id IS NOT NULL)),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX request_group ON public.requests(request_group_id);
CREATE INDEX guest_schedule ON public.requests(guest_id,hosting_date);
CREATE INDEX host_schedule ON public.requests(host_id,hosting_date);
CREATE INDEX open_dates ON public.requests(hosting_date) WHERE status='open';
CREATE INDEX requested_cities ON public.requests USING gin(cities);

CREATE TABLE public.hidden_requests (
    host_id uuid REFERENCES public.host_profiles(user_id) ON DELETE CASCADE,
    request_id uuid REFERENCES public.requests(id) ON DELETE CASCADE,
    PRIMARY KEY(host_id,request_id)
);
CREATE INDEX hidden_request ON public.hidden_requests(request_id);

ALTER TABLE public.requests ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.requests FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.requests TO service_role;
GRANT SELECT ON public.requests TO authenticated;
CREATE POLICY requests_read ON public.requests
    FOR SELECT TO authenticated USING ((SELECT auth.uid()) IN (guest_id,host_id));

ALTER TABLE public.hidden_requests ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.hidden_requests FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.hidden_requests TO service_role;
GRANT SELECT ON public.hidden_requests TO authenticated;
CREATE POLICY hidden_requests_read ON public.hidden_requests
    FOR SELECT TO authenticated USING (host_id = (SELECT auth.uid()));

COMMIT;
