# Anywhere in Israel

The application pairs guests with families for Shabbat and holidays. The Hebrew UI runs in Nginx and calls the FastAPI backend. Supabase provides PostgreSQL and authentication. The `demo_app/` prototype is separate.

## Start from a clean checkout

Install Git and Docker Desktop with Compose v2 or later. Start Docker and use Linux containers. The first build needs internet access. Keep ports 3000 and 8000 free because the browser calls the API at localhost:8000.

Run these commands in PowerShell from the repository root. The first line preserves an existing local configuration.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build
```

On macOS or Linux, use `test -f .env || cp .env.example .env` for the first line. Leave the database settings empty for the first run. No credentials, local Python installation or JavaScript build are needed to serve the home page and API documentation.

1. Open [the home page](http://localhost:3000). Check the shared navigation and switch the role preview. This changes the displayed menu and does not grant database permissions.
2. Visit [the health endpoint](http://localhost:8000/health) and check for `"status":"ok"`. This verifies the server independently of Supabase.
3. Open [the interactive API documentation](http://localhost:8000/docs). To stop, press Ctrl+C and run `docker compose down` in this project directory.

If startup fails, run `docker compose ps` and inspect `docker compose logs --tail 50 backend frontend` locally. If a port is occupied, identify its owner before changing any running services. Rebuild after source or configuration changes with `docker compose up --build`.

## Configuration and database checks

Keep settings in the ignored root `.env`. Use the [template](.env.example) as a list of names. Never commit credentials or copy server keys to the UI, logs or chat.

| Variable | Purpose |
| --- | --- |
| SUPABASE_URL | Project URL for authorized database checks |
| SUPABASE_KEY | Server-only Supabase secret for the same project |
| SUPABASE_ANON_KEY | Public browser key used by Supabase Auth; keep the server-only `SUPABASE_KEY` out of the frontend |
| APP_ENV | Defaults to production-safe settings. Use local only in an isolated development environment. |
| DEV_AUTH_MODE | Keep false for normal startup. Local identity testing requires explicit local configuration and empty Supabase settings. |
| HOST_ADMIN_API_ENABLED | Defaults to false. Opt-in host administration requires verified Supabase Auth and a server-only service-role key; see the backend guide. |

The database owner manages schema changes. See [database documentation](database/README.md) and the [infrastructure check table](database/infra_checks.sql). Do not apply migrations to a shared project during setup.

Google sign-in requires `SUPABASE_URL` and `SUPABASE_ANON_KEY` in `.env`, with the Google provider enabled in the Supabase project's Auth settings and the site URL/redirect URL allowed there. Recreate the frontend container after changing those settings. The anon key is public by design; never use the server-only `SUPABASE_KEY` in the browser. The frontend receives only the two public Auth settings at container startup. This creates a browser session only; backend token verification and role-based API authorization are separate work and are not enabled by this frontend integration.

The OAuth redirect returns to the current site path with `aii_auth_callback=1` in its query string; the Supabase owner must allow that callback URL, including any existing query parameters. The previous in-app route is kept in the same tab's session storage and restored after sign-in. Browser session storage must be available.

The frontend loads menus from the backend's `GET /auth/me` and sends the current session bearer token to protected API calls via the same-origin Nginx proxy. It does not send tokens to the direct development API. Missing or invalid identity data leaves visitor menus and reports an error. Real roles depend on verified backend identity (AB#297), its permission audit and approved provider validation; menus do not enforce security. Use HTTPS outside loopback.

For an isolated persistent development database and synthetic identities, see [the local preview instructions](backend/DEVELOPMENT.md#persistent-isolated-preview). It is separate from the shared Supabase project and the standard Compose stack.

Without database settings the `/checks` endpoints are unavailable. For an approved database, configure both Supabase values and run `docker compose up -d --force-recreate backend`. On the home page, refresh the latest 20 records with **רענן רשומות** or select **ספור רשומות** to count all rows. Use only synthetic data for authorized writes. For PostgreSQL error 42501, ask the owner to verify grants while keeping RLS enabled.

## Team development

- The [frontend shell](frontend/index.html) uses [shared styles](frontend/styles.css), [role menus](frontend/navigation.json), [layout and navigation](frontend/layout.js) and [home components](frontend/home.js). Reuse these in new screens.
- The [backend](backend/main.py) runs Python 3.13 in Docker. [Python dependencies](backend/requirements.txt) are installed during the image build.
- Run backend tests with `docker compose run --rm --no-deps backend python -m unittest discover -v`. Run frontend checks with `python -m unittest discover -s frontend -v` if Python 3 is installed locally. Run the JavaScript tests with `docker run --rm -v ./frontend:/app -w /app node:24-alpine node --test`. CI runs all three. The isolated database tests use Node.js and npm as described in the database guide.
- Follow the [team work plan](TEAM_WORK_PLAN.md). Create one branch per task, include `AB#<TaskID>` in commits and `Fixes AB#<TaskID>` in the PR, and request the assigned review before merge.
