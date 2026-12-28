BEGIN;

CREATE TABLE public.support_tickets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid REFERENCES auth.users(id),
    contact_email text CHECK (contact_email ~ '^[^[:space:]@]+@[[:alnum:]]([[:alnum:]-]*[[:alnum:]])?([.][[:alnum:]]([[:alnum:]-]*[[:alnum:]])?)+$'),
    CHECK (num_nonnulls(user_id,contact_email)=1),
    subject text NOT NULL CHECK (length(btrim(subject)) BETWEEN 1 AND 200),
    message text NOT NULL CHECK (length(btrim(message)) BETWEEN 1 AND 5000),
    status text NOT NULL DEFAULT 'open' CHECK (status IN ('open','resolved')),
    reply text,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ticket_owner ON public.support_tickets(user_id);
CREATE INDEX ticket_queue ON public.support_tickets(status,created_at);

ALTER TABLE public.support_tickets ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.support_tickets FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.support_tickets TO service_role;
GRANT SELECT ON public.support_tickets TO authenticated;
CREATE POLICY support_tickets_read ON public.support_tickets
    FOR SELECT TO authenticated USING (user_id = (SELECT auth.uid()));

COMMIT;
