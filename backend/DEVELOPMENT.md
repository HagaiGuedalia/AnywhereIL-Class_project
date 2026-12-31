# Sprint 1 backend contract

Run from the project root. Use the standard Compose stack on a trusted workstation with loopback-only port publishing. Never expose preview mode on a LAN, proxy, tunnel, shared host or cloud deployment. Do not attach untrusted containers to the Compose network. Docker NAT can present a private bridge address.

For an isolated preview use a local .env containing only

```dotenv
APP_ENV=local
DEV_AUTH_MODE=true
```

Start with `docker compose up --build`. Recreate the backend after changing the environment. Authentication is disabled by default. Both flags are required and any nonempty SUPABASE_ setting disables preview identities. Remove those settings entirely for preview. Preview identities cannot use /checks; verified administrator identity is needed before the infrastructure demo can use a configured database. Never copy credentials into a test fixture.

Select a role at http://localhost:3000. The layout already supplies both headers. Run this in the page console after choosing a role.

```js
const result = await fetch("http://localhost:8000/auth/me", {
  headers: window.AII_AUTH.headers
})
console.log(result.status, await result.json())
```

| X-Dev-Role | X-Dev-User-Id | Fixture UUID |
|---|---|---|
| guest | dev_guest | 00000000-0000-4000-8000-000000000001 |
| host | dev_host | 00000000-0000-4000-8000-000000000002 |
| admin | dev_admin | 00000000-0000-4000-8000-000000000003 |
| applicant (no database role) | dev_applicant | 00000000-0000-4000-8000-000000000005 |

These synthetic identities match database/tests/run.mjs. No Supabase users are provisioned. Missing, duplicated or mismatched values return 401. An authenticated user lacking the required role receives 403. A role selected in the browser proves nothing outside the isolated preview.

`dev_applicant` represents the pending host profile created by `database/local/seed.sql`. Its Auth fixture and host profile exist, but it deliberately has no `user_roles` row. Use `X-Dev-Role: applicant` only to select this local identity; it is not an application/database role. It can inspect `/auth/me` and submit a host application with `POST /host-applications` (the seeded one makes a second application return 409), but cannot create or list guest requests or exercise admin actions. The identity is only available in isolated development mode.

## Host administration integration

The host administration routes are disabled unless `HOST_ADMIN_API_ENABLED=true` and `DEV_AUTH_MODE` is off. They require the backend-only Supabase URL and service-role key, an existing database administrator role and a bearer token. For these routes only, Supabase Auth verifies the token remotely and the backend reads the current role from the database; it never trusts role claims or development headers. The regular `/auth/me` and other application routes still use the isolated development resolver and do not provide production login.

`POST /admin/hosts` creates a new, unconfirmed Auth user, creates its pending host profile using the database RPC, then sends the invitation. Creating first is important: the Auth invite operation can reuse an existing unconfirmed identity. An existing email is rejected rather than adopted. These are separate external operations, not one transaction. If an operation times out or returns an unexpected result, the endpoint reports that the outcome needs reconciliation; do not blindly retry, invite an existing account or delete an identity. An authorized operator must inspect Auth and host profile state before deciding how to proceed. No automatic cleanup or retry is performed.

`POST /admin/hosts/{id}/approve`, `/suspend` and `/restore` call the corresponding atomic database RPCs. Suspension accepts `{"reopen_future": true}` only when the caller explicitly chooses reassignment; the default refuses to suspend when future accepted stays exist. Changes to product policy and notifications remain undecided.

The route tests use mocked provider calls. The Auth provider version, invitation delivery, role configuration, production credentials and partial-failure reconciliation still require an approved isolated Supabase Auth environment before enabling these routes. Never test them against shared Supabase without the owner's authorization.

## Persistent isolated preview

The separate `database/local/compose.yml` project provides its own PostgreSQL volume, private PostgREST socket and loopback-only API. It does not use a Supabase URL or key. Use it only on a trusted workstation; development headers are not real authentication. Do not expose its API or attach untrusted containers. The seed contains synthetic `dev_guest`, `dev_host`, `dev_admin` and role-less `dev_applicant`, with the UUIDs above. It is not a Supabase Auth login.

From the repository root:

```powershell
docker compose -f database/local/compose.yml up --build -d
docker compose -f database/local/compose.yml ps
docker compose -f database/local/compose.yml down
```

The API is at `http://127.0.0.1:18279` by default; `AII_PREVIEW_PORT` changes the loopback port. Stopping the project does not remove its named database volume. Initial migrations and seed run only on a new volume; later schema changes require a reviewed upgrade, not a volume reset. Never point preview components at a shared database or load real credentials. See `/local/hosts` and `/local/hosts/{id}/{approve|suspend|restore}` for admin-only preview exercises; the request endpoints reuse the application router. The normal Compose stack and production entry point are unchanged.

For the dedicated disposable PostgreSQL test container, `python database/tests/postgres_upgrade.py` creates uniquely named temporary test databases inside `anywhereil-293-postgres-test`, checks upgrade rollback, seed behavior and concurrency, and removes only those databases. It requires the named `postgres:16-alpine` container to be running with the test roles already present.

After building the preview API image, `python database/tests/postgres_preview.py` exercises preview access, request persistence and suspension across an API restart against that same test container. It creates and removes uniquely named temporary database, role, socket volume and API/PostgREST containers; it does not start another PostgreSQL container.

## Adding a protected endpoint

```python
from fastapi import Depends
from auth import CurrentUser, get_current_user, require_role

@router.get("/example")
def example(user: CurrentUser = Depends(require_role("host"))):
    return {"id": user.id}
```

Use Depends(get_current_user) for any signed-in identity or require_role("guest") and require_role("admin") as needed. Always derive ownership from user.id. Use mocks or isolated fixtures for protected operations. Never connect the preview resolver to a privileged client. Future Supabase JWT verification belongs inside get_current_user, preserving the CurrentUser contract. No production login is provided in this sprint.

## Verification

Run `docker compose run --rm --no-deps backend python -m unittest discover -v`. See test_server.py for role guards on a test-only router. Test every endpoint with missing headers, the wrong role and its allowed identity. The suite mocks Supabase and does not require credentials.

`test_data_permissions.py` exercises same-role user isolation and denies non-admins on administration routes using isolated in-memory or mocked data. These tests do not verify real Supabase authentication, RLS or production matching policies.

GET /health verifies server liveness only. GET /checks and GET /checks/count read the infrastructure demo; POST /checks writes it. All three require an administrator and reject preview headers. They remain unavailable with the current general identity resolver until verified identity is integrated. Logs contain UTC timestamp, method, route template and status. Do not include user data in HTTPException messages or log provider errors.

## Endpoint authorization inventory

| Routes | Access |
| --- | --- |
| `GET /health` | Public liveness |
| `GET /auth/me` | Signed-in identity |
| `GET, POST /checks`, `GET /checks/count` | Administrator; preview headers rejected |
| `POST /requests`, `POST /ai/draft-bio` | Guest |
| `GET /requests` | Guest's own requests; host discovery is disabled outside isolated preview |
| `POST /host-applications`, `POST /host-invitations/redeem` | Signed-in applicant without a role |
| `GET /host-applications/mine` | Applicant or host, own status |
| `GET /host-applications`, `GET /host-applications/pending-count`, `POST /host-applications/{id}/approve`, `POST /host-applications/{id}/reject` | Administrator |
| `GET, PUT /host-profile` | Host's own approved profile |
| `GET /hosts`, `PUT /hosts/{id}`, `GET, POST /host-invitations` | Administrator |
| `POST /host-invitations/check` | Public, requires invitation token |
| `POST /admin/hosts`, `POST /admin/hosts/{id}/{approve,suspend,restore}` | Opt-in verified administrator, separate resolver |

Preview host discovery is limited to open requests in the approved host's city. It is not a production matching policy: capacity, preferences and hidden requests are not enforced. Keep production host discovery disabled until those rules and their authorization tests are implemented. The general resolver on main does not verify production identities; integrating verified identity does not by itself make these routes production-ready.
