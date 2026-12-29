# Supabase data model · AB#179

Review and apply 001 through 005 and 007 in numeric order, once each, on a fresh Supabase schema with Auth provisioned. Migration 006 remains reserved. Each file is transactional. Stop on failure. Before upgrading an existing schema, resolve duplicate accepted or completed requests for the same guest and date; migration 007 rejects such data rather than choosing a booking to discard. Do not apply the archived guest migration alongside 001. Hagai controls shared installations after review. The existing infra_checks table is independent.

## Reproduce the acceptance checks

From the repository root with Node 24 and npm, run

```sh
npm ci --prefix database/tests --ignore-scripts
node database/tests/run.mjs
```

Each run creates an in-memory PostgreSQL instance, defines a minimal auth.users and auth.uid() test contract, applies all migrations and loads synthetic dev_guest, dev_host and dev_admin identities. SQL files under tests are runner inputs with placeholders and expected SQLSTATE errors. Never apply them to Supabase. This tests SQL and grants independently of OAuth, JWT validation and PostgREST.

## Relationships

```mermaid
erDiagram
    AUTH_USERS ||--o| USER_ROLES : has
    USER_ROLES ||--o| GUEST_PROFILES : guest
    INSTITUTIONS ||--o{ GUEST_PROFILES : enroll
    AUTH_USERS ||--o| HOST_PROFILES : applies
    AUTH_USERS o|--o{ HOST_PROFILES : admin_approves
    HOST_PROFILES o|--o| USER_ROLES : qualifies_for_host_role
    GUEST_PROFILES {
        uuid user_id PK
        text profile_photo_path
    }
    HOST_PROFILES {
        uuid user_id PK
        uuid approved_by FK
        text application_status
        text address
        text neighborhood
        text about_family
    }
    REQUESTS {
        uuid id PK
        uuid request_group_id
        date hosting_date
        text_array cities
        meal_array meals
        boolean sleeping
    }
    AUTH_USERS ||--o{ HOST_INVITATIONS : admin_issues
    HOST_PROFILES o|--o{ HOST_INVITATIONS : redeems
    GUEST_PROFILES ||--o{ REQUESTS : submits
    HOST_PROFILES o|--o{ REQUESTS : accepts
    HOST_PROFILES ||--o{ MATCHES : candidate
    REQUESTS ||--o{ MATCHES : has
    HOST_PROFILES ||--o{ HIDDEN_REQUESTS : hides
    REQUESTS ||--o{ HIDDEN_REQUESTS : hidden_by
    REQUESTS ||--o{ FEEDBACK : receives
    AUTH_USERS ||--o{ FEEDBACK : writes
    AUTH_USERS o|--o{ SUPPORT_TICKETS : opens
```

## API contract

- Supabase Auth owns identity. One role per UUID. Guest registration provisions the role before the profile. Host applicants start with an Auth identity and a pending profile only. Application states are pending, approved, rejected and suspended.
- Admins issue invitations. Store only the SHA-256 digest of a random opaque token. Redeem by updating used_by for an unused digest and checking one returned row. The database timestamps use and rejects expired or repeated redemption.
- Group related dates using the same request_group_id. Use one request per date. Meals use friday_dinner, saturday_lunch and seuda_shlishit. Kashrut increases from any to kosher to mehadrin.
- Matches are candidate pairs. Filter hidden pairs, preferences and capacity in the backend. Serialize capacity checks per host before accepting. Set host_id and accepted together. Cancellation clears host_id. Completion retains the match and locks participants. Each participant may leave one rating.
- Authenticated clients can read active institutions, their role and profiles, their requests as participants, their own hidden rows, candidate host matches, authored feedback and owned tickets. Anonymous clients have no table access. Invitations are server-only. Public tickets use contact_email instead of user_id.
- FastAPI must verify Supabase identity and authorize each write, admin operation and filtered discovery query before using service_role, which bypasses RLS. Never expose that key. Validate support email syntax in the API too. The database requires a dotted domain with nonempty labels and cannot establish mailbox ownership.

## Profile access and approvals (#215, #222, #240, #255)

Store a private Storage key such as `<auth UUID>/portrait.jpg`. Clear the field on removal and delete the object. Enforce owner access in Storage separately. Photo resizing belongs to the upload service.

Keep host profile reads owner-only. A server endpoint may return address and phone to the authenticated request owner only after checking that the request is accepted or completed and the profile belongs to its selected host. Never expose these fields to candidates or through public discovery.

Verify the acting admin in the backend using a real, verified identity before using service_role; do not accept `p_admin` from an untrusted client. Only service_role can execute `approve_host(admin, host)`, `suspend_host(admin, host, reopen_future)` and `restore_host(admin, host)`. Each RPC checks the current administrator role and performs the transition atomically. Removed administrator roles do not erase historical attribution. A suspended host cannot register as a guest, and a role change for an existing guest still requires a product decision.

Suspension rejects future accepted bookings unless the caller explicitly supplies `reopen_future=true`; that choice clears their host and reopens them for reassignment in the same transaction. The database also rejects direct suspension while such bookings remain. Product owners still need to decide whether reopening or cancellation should be the default and how guests are notified. Past and same-day bookings are not automatically changed.

For a family without an account, a trusted backend may first invite an email address through Supabase Auth, then call service-role-only `create_invited_host` with the returned UUID and matching email. The function requires an unconfirmed Auth identity and creates a pending profile; approval remains separate. These checks do not prove that the backend created the identity in this operation: the backend must establish that provenance and reconcile a failed profile creation or an already-confirmed invitation without deleting an existing account. The production invitation endpoint and verified Supabase login are not implemented yet; alternatively the team may choose a separate nullable-identity family model.

### Decisions and integration dependencies

The current fail-closed suspension behavior is not a product decision. The team can choose to keep suspension blocked until bookings are manually resolved, reopen future requests for reassignment, or cancel them. Reopening preserves the guest's request but needs reassignment and notification; cancellation requires a new request if the guest still wants hosting. Cancellation is not implemented by the RPC. The team must also choose how same-day stays, guest notifications and notification failures are handled.

The invitation-first approach cannot yet be used as a production workflow: `backend/auth.py` accepts only isolated development identities, and there is no verified Supabase JWT resolver or production administrator invitation endpoint. The implementation must authorize the actual administrator before using service_role, call Auth and the database RPC, and provide safe retry/reconciliation for partial failures without taking over or deleting an existing identity. An unconfirmed email match alone is not evidence that the identity was newly created by this operation. The local PostgreSQL test contract does not run Supabase Auth; provider behavior and the end-to-end flow still require an approved isolated Auth environment, not shared Supabase. The alternative is a separately reviewed unlinked-family data model that does not require creating an Auth identity first.

## Multiple cities and dates (#197, #226, #230)

One guest submits one row per date, with all alternative cities in cities[]. Use canonical city names shared with host profiles. Reuse request_group_id across dates for this submission only. The unique group/date index prevents separate rows per city. An empty meal array is valid only with sleeping enabled. Hosts and guests cannot repeat a meal.

After checking a candidate match and capacity, accept atomically with the equivalent of

```sql
UPDATE public.requests SET host_id = $1, status = 'accepted'
WHERE id = $2 AND status = 'open' RETURNING id;
```

Require one returned row. A concurrent loser gets none. A partial unique index also prevents another accepted or completed booking for the same guest and date across request groups. Filter discovery by open status, so acceptance in Haifa closes Acre on that date as well. Other dates remain open. Completion is not allowed before the hosting date in the Asia/Jerusalem timezone.

## Account deletion design (#219, #255)

The current FKs intentionally block deleting an Auth identity while history references it. Deferring them would still require valid references at commit. Do not rewrite completed participants or keep identifiable history under a placeholder name.

For the future deletion workflow, confirm the request, offer export, revoke sessions and block further writes. Resolve upcoming stays first. Decide retention with the team before deleting shared records. If statistics must survive, retain only non-identifying aggregates without UUIDs, exact dates, addresses or free text. In a privileged transaction purge affected requests first (including hosted stays). Their matches, feedback and hidden rows cascade. The regression test exercises this order with rollback. Remove remaining candidate matches, support data, invitations and private profile data. Approval and invitation history references Auth identities even after administrator role removal; resolve those references under an approved retention policy before deleting an approving admin. Remove private Storage objects and delete the Auth identity last. Retry external cleanup idempotently and confirm sign-out. This describes dependencies, not a deployed deletion endpoint.

## Planned migration 006 (#245–247, #191)

Reserve 006 for notification events, per-user email and WhatsApp preferences, and per-request delivery attempts (Sent, Delivered, Failed). Include reminder preferences, verified opt-in, retry and fallback tracking. Keep sensitive addresses out of payloads. No notification tables or sending logic ship in 001–005.

Review and integrate PRs #21 through #25 in numeric order.
