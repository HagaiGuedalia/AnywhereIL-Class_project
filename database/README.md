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
    USER_ROLES ||--o| HOST_PROFILES : host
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

- Supabase Auth owns identity. One role per UUID. The backend provisions roles and profiles together. Assigning host does not grant approval. Application states are pending, approved, rejected and suspended.
- Admins issue invitations. Store only the SHA-256 digest of a random opaque token. Redeem by updating used_by for an unused digest and checking one returned row. The database timestamps use and rejects expired or repeated redemption.
- Group related dates using the same request_group_id. Use one request per date. Meals use friday_dinner, saturday_lunch and seuda_shlishit. Kashrut increases from any to kosher to mehadrin.
- Matches are candidate pairs. Filter hidden pairs, preferences and capacity in the backend. Serialize capacity checks per host before accepting. Set host_id and accepted together. Cancellation clears host_id. Completion retains the match and locks participants. Each participant may leave one rating.
- Authenticated clients can read active institutions, their role and profiles, their requests as participants, their own hidden rows, candidate host matches, authored feedback and owned tickets. Anonymous clients have no table access. Invitations are server-only. Public tickets use contact_email instead of user_id.
- FastAPI must verify Supabase identity and authorize each write, admin operation and filtered discovery query before using service_role, which bypasses RLS. Never expose that key. History references can block account deletion until dependent rows are handled.
