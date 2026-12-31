# Anywhere in Israel – Project Context

Last updated: 2026-12-31. Update this file in your PR whenever something here changes.

Shared background for team members and their AI coding agents.

## The product

A non-profit web platform that matches guests (students, new Olim, lone soldiers) with host families for Shabbat and holidays across Israel. There are three user types: Guest, Host and Admin. Matching combines rule-based filters (city, date, number of guests, place to sleep, level of observance) with AI assistance as required by our course lecturer (AI writing helper for guests, AI match explanations for hosts, and AI feedback summaries for admins — called from the backend with deterministic fallbacks). Notifications go out by email and WhatsApp through an external messaging service.

Links: [GitHub](https://github.com/HagaiGuedalia/AnywhereIL-Class_project) · [Azure DevOps](https://dev.azure.com/hguedali/Anywhere_in_Israel) · [Work split](TEAM_WORK_PLAN.md) · [Sprint plan](SPRINT_PLAN.md)

## Current stack (main)

| Part | Technology | Where |
| --- | --- | --- |
| Frontend | Static HTML served by Nginx | `frontend/`, http://localhost:3000 |
| Backend | Python, FastAPI | `backend/main.py`, http://localhost:8000/docs |
| Database | Supabase (PostgreSQL) | SQL files in `database/` |
| AI | Backend LLM API (planned, with deterministic fallback) | `backend/`, API key in `.env` only |
| Sign-in | Google through Supabase Auth (`frontend/auth.js`) | Public browser configuration from `.env` |
| Run | Docker Compose | `docker compose up --build` |
| CI | GitHub Actions on every PR and push to main, including frontend tests in `backend-tests`. Database PRs also run `postgres-tests` | `.github/workflows/ci.yml` |

- `demo_app/` is the Google AI Studio prototype. It's for reference only and isn't part of the running system.
- The branch `reference/full-system` holds the earlier full system (SQLite, local sign-in). Use it only as a reference. Don't merge it back.

## Current state

- Working: backend health check, writing and reading `infra_checks` records, and counting them (the "ספור רשומות" button, with unit tests in `backend/test_count.py`).
- The five database migrations are on main. Shared deployment is a separate step.
- AB#294 adds Google OAuth sign-in and Supabase sign-out controls to the site. Frontend auth uses only `SUPABASE_URL` and the public `SUPABASE_ANON_KEY`; the Google provider and redirect URLs still require configuration by the Supabase owner.
- AB#296 restores the previous in-app hash route after OAuth using same-tab session storage; the callback URL must be allowed in Supabase. Live provider validation remains pending an approved environment.
- AB#295 requests the signed-in user's role from same-origin `GET /auth/me` and sends the session bearer token to protected UI API calls via the same-origin `/api/` proxy. Development identities continue to use the direct loopback API, never the proxy. A null role maps to applicant; failures leave visitor menus and show an error. Menus are not authorization. Real roles require AB#297's verified backend identity, an endpoint permission audit, and approved provider validation. Use HTTPS outside loopback; the preview role switcher remains development-only.
- AB#298 redirects unavailable or unauthorized routes to the current role's permitted default (home as fallback), waits for identity resolution before rendering a route, and preserves authorized OAuth return routes. The preview switcher is disabled when configured Supabase auth is in use, including sign-out and identity errors. Redirects are UI navigation, not a server-side security boundary.
- AI drafting uses the guest identity; infrastructure diagnostics are shown only for administrators. Hardened `/checks` also rejects preview headers, so preview administrators cannot access database diagnostics.
- AB#293 adds migration 007 for host lifecycle, historical administrator attribution and booking integrity, an isolated persistent development preview, and opt-in host-admin routes using Supabase token verification. It has not been applied to shared Supabase; the routes need verification against an approved isolated Auth environment before use. General application login remains future work.
- AB#287 adds validated infrastructure endpoints, safe request logs and [isolated local identity dependencies](backend/DEVELOPMENT.md). Preview identities cannot access Supabase; client sign-in and verified backend token use are handled separately by AB#294 and AB#297.
- Host applications (AB#221): validation rules and Hebrew field messages in `backend/host_applications.py`. Fields follow `database/002_hosts.sql`, and optional fields left empty are saved as null. `POST /host-applications` (`backend/host_applications_router.py`, AB#271) saves an application as pending for a signed-in user without a role. A second application returns 409, and invalid fields return 422 with a message for each field.
- The application form at `#host-apply` (AB#221) saves through that endpoint. In the role switcher choose "נרשם/ת ללא תפקיד" to submit. Without a database it shows that saving is unavailable.
- An admin reviews saved applications at `#admin-hosts` (AB#240) through `GET /host-applications` and `POST /host-applications/{id}/approve` or `/reject` (AB#273). Approval uses the `approve_host` database function, and a decided application returns 409. A notice at the top of every page tells an admin how many applications wait (`frontend/site-notice.js`, `GET /host-applications/pending-count`, AB#272), and tells a family whether it was approved or rejected until the family closes it (`GET /host-applications/mine`, AB#275). What was read is remembered only in that browser. Email and WhatsApp notifications are Sprint 2 (AB#245, AB#246).
- A host reads and updates their own profile at `#host-profile` (AB#222) through `GET` and `PUT /host-profile` (AB#276). The family always comes from the identity.
- An admin searches and edits hosts at `#admin-hosts` (AB#236) through `GET /hosts?search=` and `PUT /hosts/{id}` (AB#278). Adding a host uses the opt-in `POST /admin/hosts`, which now has the same fields and messages as the application form plus an email. It needs real sign-in, so in the local preview the screen explains that adding is not available yet.
- Host invitations (AB#223): `backend/host_invitations_router.py` creates a random link that is valid for 14 days and works for one family, lists used links, checks a link and saves the family as a pending application (AB#280). It needs migration 008, which has not been applied to shared Supabase. An admin creates links and sees which were used at `#admin-hosts`, and a family opens `#host-apply?invite=<token>` (AB#281). The link is shown only once.
- Host screens: fields and validation are shared in `frontend/host-form.js`. A screen registers itself in `window.AII_SCREENS[route]`. Screen tests: `docker run --rm -v ./frontend:/app -w /app node:24-alpine node --test`.

## Ownership

- Hagai owns the GitHub repo and the Supabase project. He configures Supabase settings, including the Google provider, and merges PRs after review.
- Story ownership and reviewers are in [TEAM_WORK_PLAN.md](TEAM_WORK_PLAN.md).
- Balanced 3-sprint distribution (`Sprint1`–`Sprint3`) is in [SPRINT_PLAN.md](SPRINT_PLAN.md).

## Rules

- Never commit `.env` or paste Supabase / AI keys anywhere (chat, logs, frontend code).
- Database changes go in numbered SQL files under `database/` (for example `database/001_core_tables.sql`). They're applied in the Supabase SQL Editor by Hagai.
- City names come only from the official Population Authority list (AB#292). Use `window.AII_LOCALITIES` in the site and `LOCALITIES` in `backend/localities.py`. Refresh both files with `python scripts/update_localities.py`.
- One branch per task, `AB#<TaskID>` in commits, a PR with a review before merging.

## Change log

- 2026-12-28: Corrected AI requirement in `PROJECT_CONTEXT.md` (the system uses AI per our course lecturer's guidelines) and added `SPRINT_PLAN.md` with the balanced 3-sprint plan for all 55 stories.
- 2026-12-27: `main` reset to the Docker + Supabase baseline (PR #15). The full system was moved to `reference/full-system`. Restored the record-count feature (AB#256) and this file. Shortened the work plan.
- AB#282 (story 179, pending deployment) · Define Supabase roles, institutions and guest profiles in database/001_guests.sql.
- AB#283 (story 179, pending deployment) · Add host applications and single-use invitations in database/002_hosts.sql.
- AB#284 (story 179, pending deployment) · Model grouped hosting requests and host visibility in database/003_requests.sql.
- AB#285 (story 179, pending deployment) · Enforce matching and completed-stay feedback in database/004_matching.sql.
- AB#286 (story 179, pending deployment) · Unify support tickets and document the ER model in database/005_support.sql.
- AB#266 / AB#267 / AB#268 (stories #194, #195) · Added hosting request submission API (`POST/GET /requests` with `backend/auth.py` guards), AI bio helper (`POST /ai/draft-bio` with fallback), and guest request form with meals/sleeping and host preview card.
- 2026-12-31: AB#294 adds Google sign-in and sign-out through Supabase Auth to the frontend. The public browser key is injected at container startup; Google provider configuration remains with the Supabase owner.
