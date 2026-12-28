# Sprint 1 backend contract

Run from the project root. Use the standard Compose stack on a trusted workstation with loopback-only port publishing. Never expose preview mode on a LAN, proxy, tunnel, shared host or cloud deployment. Do not attach untrusted containers to the Compose network. Docker NAT can present a private bridge address.

For an isolated preview use a local .env containing only

```dotenv
APP_ENV=local
DEV_AUTH_MODE=true
```

Start with `docker compose up --build`. Recreate the backend after changing the environment. Authentication is disabled by default. Both flags are required and any nonempty SUPABASE_ setting disables preview identities. Remove those settings entirely for preview. In this mode /checks has no database connection. The regular infrastructure demo works separately with the preview flag off, no development headers and server-only credentials. Never copy credentials into a test fixture.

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

These synthetic identities match database/tests/run.mjs. No Supabase users are provisioned. Missing, duplicated or mismatched values return 401. An authenticated user lacking the required role receives 403. A role selected in the browser proves nothing outside the isolated preview.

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

GET /health verifies server liveness only. GET /checks and GET /checks/count read the infrastructure demo. POST /checks requires a nonblank member_name (120 characters maximum) and accepts a nonblank note (1000 maximum). Invalid requests return 422. Missing database configuration returns 503. Logs contain UTC timestamp, method, route template and status. Do not include user data in HTTPException messages or log provider errors.
