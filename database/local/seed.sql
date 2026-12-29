-- Synthetic local-only Auth references, no passwords, sign-in or service keys.
\set ON_ERROR_STOP on
BEGIN;
-- Missing marker aborts before any writes on a non-preview database.
LOCK TABLE preview.installation IN EXCLUSIVE MODE;
\set guest '00000000-0000-4000-8000-000000000001'
\set host  '00000000-0000-4000-8000-000000000002'
\set admin '00000000-0000-4000-8000-000000000003'
\set school '00000000-0000-4000-8000-000000000004'
\set applicant '00000000-0000-4000-8000-000000000005'

INSERT INTO auth.users(id,email) VALUES
    (:'guest','dev_guest@example.invalid'), (:'host','dev_host@example.invalid'),
    (:'admin','dev_admin@example.invalid'), (:'applicant','applicant@example.invalid')
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.user_roles(user_id,role) VALUES (:'guest','guest'), (:'admin','admin')
ON CONFLICT (user_id) DO NOTHING;
INSERT INTO public.institutions(id,name) VALUES (:'school','Local demo college')
ON CONFLICT (id) DO NOTHING;
INSERT INTO public.guest_profiles(user_id,full_name,phone,institution_id)
VALUES (:'guest','dev_guest','0500000001',:'school') ON CONFLICT (user_id) DO NOTHING;

INSERT INTO public.host_profiles(user_id,full_name,phone,city,capacity,allowed_meals,sleeping,kashrut_level)
VALUES (:'host','dev_host','0500000002','Haifa',4,'{friday_dinner}',true,'kosher'),
       (:'applicant','Local applicant','0500000005','Haifa',2,'{friday_dinner}',true,'kosher')
ON CONFLICT (user_id) DO NOTHING;

SELECT public.approve_host(:'admin',:'host') WHERE EXISTS (
    SELECT 1 FROM public.host_profiles WHERE user_id=:'host' AND application_status='pending'
);
COMMIT;
