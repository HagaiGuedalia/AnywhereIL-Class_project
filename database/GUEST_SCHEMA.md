# Guest registration schema — task 258

Approved by the user for TEST implementation on 20 Dec 2026: name, phone and institution are required; other profile details optional; photo deferred; Google authentication via Supabase Auth. This is not an authorization to migrate the shared database.

`migrations/001_guest_registration.sql` is a one-time versioned migration for a fresh approved Supabase test environment. It is deliberately not silently idempotent: an existing incompatible table must be reviewed. It depends on Supabase's `auth.users`, `auth.uid()`, `anon`, `authenticated` and `service_role`.

Institutions are managed separately by an authorized operator. No real institutions or people are seeded. An empty institution list must block registration rather than offering fabricated choices.

Profiles use the verified auth user ID as primary key; duplicate registrations cannot overwrite existing data. The API derives this ID server-side. Browser roles may read active institutions and their own profile only; all writes require the validated API. The service role has read/insert access only for profiles, so API authorization must always scope reads and writes to the verified user. Religious observance, allergies and other private details must never be logged or exposed through public endpoints.

Technical field bounds: name 120, phone 7–15 digits with optional leading +, gender 80, religious observance 200, allergies 1000, about-me 2000 characters. These are input limits, not new business categories. API trims text and normalizes common phone separators before insertion. Active-institution checks also run in a database trigger so concurrent deactivation cannot bypass an API-only check.

## Local verification

Use a disposable PostgreSQL container with no published ports and no application secrets. Mount the migration as `/migration.sql` and `tests/guest_registration.sql` as `/test.sql`, then run `psql -v ON_ERROR_STOP=1 -U postgres -f /test.sql`. The test bootstraps a minimal Supabase-like auth schema and synthetic data. It validates constraints, duplicate rejection, active institutions and owner/anonymous access. This does not exercise a real Supabase Auth server or Google OAuth.

No migration is run automatically by backend startup, Docker Compose or CI. Shared/cloud execution requires separate review and an approved backup/recovery plan. Do not run the local test bootstrap against Supabase.
