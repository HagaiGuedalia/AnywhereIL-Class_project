# Persistent development backend

`full_main:app` is a separate, executable FastAPI application. The existing
`main:app`, `guests.py` and Supabase implementation remain available unchanged.
The new application never loads dotenv files, contacts Supabase only when the
optional Google TEST bridge is explicitly configured, and refuses
startup unless `APP_ENV=development`. Its SQLite database is persistent through
`APP_DB_PATH`; uploads live beside it in `uploads/` unless `APP_UPLOAD_DIR` is set.
The isolated compose environment and its volume are documented in the root README.

## Synthetic demonstration identities

Only `DEMO_MODE=true` seeds these **local, synthetic** accounts. All use the
documented demonstration password `DemoOnly-2026!`:

| Role | Email | Initial state |
| --- | --- | --- |
| Guest | guest@example.test | Approved; demonstration institution 1 |
| Host | host@example.test | Approved; Jerusalem; capacity 6 |
| Administrator | admin@example.test | Local administrator |

No publicly selectable administrator role exists. With demo mode off, the database
starts empty; production administration/provisioning is deliberately not provided
by this development application. Do not use real personal information here.

## Implemented behavior

The API in `FULL_API_CONTRACT.md` now has real SQLite storage for accounts, private
profiles, opaque sessions, hosting requests, host approval, matching, hiding and
declining matches, acceptance, history, feedback, institutions, support tickets,
notifications, channel preferences, delivery outbox, invitations and audit events.

The acceptance-criteria extensions implemented beyond the original contract are:

- Registration requires `privacy_consent: true`; consent time and policy version
  are recorded. `invitation_token` optionally consumes one single-use host invitation
  in the same transaction as account creation. New hosts remain pending approval.
- `GET /api/calendar` supplies locally calculated upcoming Shabbat and Israel major
  festival dates. Friday input is stored as the following Saturday, so one weekend
  consumes one capacity/duplicate key. Major holiday dates keep their civil date.
- Profiles support private `address`, `kashrut_level` (`any`, `kosher`, `mehadrin`),
  `allowed_meals`, `sleeping_available`, and host capacity. Matching considers city,
  date, capacity, kashrut, requested meals and sleeping. Legacy profiles default to
  all meals, sleeping available and `any` kashrut.
- PNG/JPEG uploads are decoded, bounded to 2 MB/16 million pixels, resized within
  1024x1024, and rewritten as JPEG without embedded source metadata. Reads require
  the owner's authenticated session; `DELETE /api/profile/photo` removes the file.
- `GET /api/profile/export` downloads the caller's own personal JSON data. Account
  deletion verifies the password, revokes sessions, removes dependent private data
  and photographs, and releases/reopens hosting commitments as appropriate.
- Accepted request participants receive the other participant's contact details;
  a guest sees the host address only after acceptance. Open matches and the coarse
  city map omit phone, email and address. Hosts cannot take over accepted requests.
- `POST /api/matches/{id}/decline` hides a match for that host and queues a generic
  guest update while leaving the request available to other families. The existing
  `/hide` action stays silent and specific to the current host.
- `GET /api/admin/requests` and `/api/admin/export` share `status`, `city`, `date`
  filters. CSV uses UTF-8 BOM, appropriate quoting and formula-injection protection.
  Statistics include `by_city` and `by_institution` totals.
- Admin users support `search` and `institution_id` filters. Admins can provision
  hosts through `POST /api/admin/hosts` (registration-shaped body) and edit their
  profile through `PATCH /api/admin/hosts/{id}`. Provisioning is identified as an
  administrator action and does not record the administrator's acknowledgement as
  the new family's personal privacy consent; this requires collection before live use.
- `GET /api/admin/institutions` includes inactive institutions. Deleting an
  institution deactivates it while preserving existing historical references.
- `GET /api/admin/invitations` exposes invitation usage metadata, never raw tokens.
- Anonymous visitors can use `POST /api/support/public` with email, subject and
  message (five per email per 15 minutes). Admin `/api/support` includes these
  tickets with `public:true` and negative IDs; the usual admin reply/resolve endpoint
  handles them. Anonymous replies are stored for review; no real email is sent.
- Preferences include `reminders`. Acceptance/cancellation updates always persist
  and queue email, even if optional email/reminders are disabled. WhatsApp never
  bypasses opt-in. Explicit unsubscribe is POST-based, scoped by a random token,
  and cannot disable critical updates. `GET /api/preferences/unsubscribe-link`
  creates a link; `POST /api/notifications/unsubscribe` confirms it.
- `GET /api/admin/delivery` and `POST /api/admin/delivery/simulate` expose the
  persistent delivery simulator/retry and Thursday-reminder workflow supplied by
  `delivery_service.py`. Results explicitly say `simulation:true`.
- `POST /api/ai/assist` requires authentication and bounds input to 1600 characters;
  the adapter receives the user's role only, never raw profiles or private requests.

## Security and integrity

Passwords use Argon2 through `argon2-cffi`. Session tokens are random, stored only
as SHA-256 digests, expire after 12 hours, and are carried by HttpOnly SameSite=Lax
cookies. Failed sign-in attempts are limited to 10 per client/account in 15 minutes.
All ownership and administrator checks are server-side. Profile updates accept a
fixed field whitelist; users cannot submit roles, approval, disabled state or phone
verification. SQL values are parameterized.

SQLite foreign keys, WAL, bounded busy waits and `BEGIN IMMEDIATE` transactions
protect mutations. Acceptance rechecks the host's approval/current capacity after
obtaining the write lock, then updates the request atomically. Concurrent acceptance
cannot exceed capacity or assign one request to multiple families. Capacity cannot
be reduced below existing future reservations. Disabling/rejecting a host revokes
sessions and reopens their future reservations with notifications.

Mutating requests require an allowed Origin (default localhost/127.0.0.1 port 3001).
CLI/test clients without Origin must send `X-Requested-With: AnywhereIL`; browser
requests use the same-origin frontend proxy. Responses are not cached and include
nosniff/referrer protections. Server logs include UTC time, generated request ID,
method, matched route template, status and authenticated user ID; they exclude raw
paths/query strings, bodies, credentials and tokens. Admin personal-data views and
mutations are also stored in the audit log. Uvicorn access logging must remain
disabled in this isolated setup because its default format logs raw URLs.

## Verification

Build from the project root, then run the isolated tests without networking:

```powershell
docker build -t anywhereil-full-backend-tests backend
docker run --rm --network none anywhereil-full-backend-tests python -m unittest -v test_full_system
```

The integration suite uses temporary databases and synthetic records. It verifies
real authentication, consent, cross-user isolation, approvals/revocation, filtered
matching, concurrent capacity, Friday/Saturday normalization, takeover prevention,
private contact release, single-use invitations, photo decode/resize/privacy,
feedback eligibility, report filters/totals, public support, critical preferences,
unsubscribe scope, administrator provisioning, safe logs, deletion and persistence.
Separate module tests cover AI, calendar, delivery and backup/restore workflows.

Real configured SMTP/WhatsApp transport adapters and an explicitly enabled
operator-only worker are now implemented and verified with network-prohibited
mocks. See [NOTIFICATION_PROVIDERS.md](NOTIFICATION_PROVIDERS.md) for activation
gates, trusted recipient verification, provider configuration and safe retry rules.
Normal compose startup and HTTP delivery routes remain simulation only.

## External completion and deployment requirements

This is a local development implementation, not a production security certification.
Google/Supabase login, verified SMS/WhatsApp Business templates and real email sending
require separately configured providers and end-to-end acceptance; the local opaque
session implementation and delivery simulation must not be represented as those
services. Compose uses `local_model`, an actual learned navigation-intent classifier;
`local_rules` is a separate fallback without a model. OpenAI is optional and explicit.

The local HTTP loopback environment and SQLite volume do not satisfy the course's
production HTTPS/encryption-at-rest requirement. Live deployment must provide TLS,
secure cookies, encrypted storage/backups, protected operational secrets, monitoring,
provider consents, retention policies and reviewed administration. The development
rate limits, process and volume are not proof of production 200-user capacity or
99% availability. Performance/accessibility/real device acceptance and production
restore/notification tests must be reported independently with measured results.
