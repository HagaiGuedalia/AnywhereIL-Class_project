# Supabase data model · AB#179

Review and apply 001 through 005 in order, once each, on a fresh Supabase schema with Auth provisioned. Each file is transactional. Stop on failure. Do not apply the archived guest migration alongside 001. Hagai controls shared installations after review. The existing infra_checks table is independent.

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
    USER_ROLES o|--o{ HOST_PROFILES : admin_approves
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
    USER_ROLES ||--o{ HOST_INVITATIONS : admin_issues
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

Verify the acting admin in FastAPI. In one transaction set approved_by to that admin and application_status to approved, then insert the host role. A pending or rejected application cannot carry approval. A suspended profile retains approval history. Remove the host role first in the same transaction before suspension, then restore it only on reactivation. Use a transactional backend connection or future restricted RPC for these operations. A role change for an existing guest requires a separate product decision because one UUID has one role. No AC mandates a status spelling. Keep suspended for hosting eligibility. The reference system used disabled for account-wide access, which is separate from hosting.

## Multiple cities and dates (#197, #226, #230)

One guest submits one row per date, with all alternative cities in cities[]. Use canonical city names shared with host profiles. Reuse request_group_id across dates for this submission only. The unique group/date index prevents separate rows per city. An empty meal array is valid only with sleeping enabled. Hosts and guests cannot repeat a meal.

After checking a candidate match and capacity, accept atomically with the equivalent of

```sql
UPDATE public.requests SET host_id = $1, status = 'accepted'
WHERE id = $2 AND status = 'open' RETURNING id;
```

Require one returned row. A concurrent loser gets none. Filter discovery by open status, so acceptance in Haifa closes Acre on that date as well. Other dates remain open.

## Account deletion design (#219, #255)

The current FKs intentionally block deleting an Auth identity while history references it. Deferring them would still require valid references at commit. Do not rewrite completed participants or keep identifiable history under a placeholder name.

For the future deletion workflow, confirm the request, offer export, revoke sessions and block further writes. Resolve upcoming stays first. Decide retention with the team before deleting shared records. If statistics must survive, retain only non-identifying aggregates without UUIDs, exact dates, addresses or free text. In a privileged transaction purge affected requests first (including hosted stays). Their matches, feedback and hidden rows cascade. The regression test exercises this order with rollback. Remove remaining candidate matches, support data, invitations and private profile data. Resolve admin approval references via a reviewed migration before deleting an approving admin. Remove private Storage objects and delete the Auth identity last. Retry external cleanup idempotently and confirm sign-out. This describes dependencies, not a deployed deletion endpoint.

## Planned migration 006 (#245–247, #191)

Reserve 006 for notification events, per-user email and WhatsApp preferences, and per-request delivery attempts (Sent, Delivered, Failed). Include reminder preferences, verified opt-in, retry and fallback tracking. Keep sensitive addresses out of payloads. No notification tables or sending logic ship in 001–005.

Review and integrate PRs #21 through #25 in numeric order.
