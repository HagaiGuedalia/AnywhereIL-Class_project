-- One-time setup for a NEW Supabase project. Already applied on the shared project.
BEGIN;
CREATE TABLE IF NOT EXISTS public.infra_checks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    member_name text NOT NULL,
    note text NOT NULL,
    created_at timestamptz DEFAULT now()
);
ALTER TABLE public.infra_checks ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT ON TABLE public.infra_checks TO service_role;
COMMIT;
