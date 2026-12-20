# Anywhere in Israel

**יעד הפרויקט: מוצר מלא ועובד מקצה לקצה, הכולל את כל הדרישות המאושרות ובדיקות הקבלה. המצב הנוכחי עדיין חלקי; עליית האתר אינה מעידה שכל הפעולות הושלמו.**

- [דוח התקדמות מפורט ושמירת העבודה](PROGRESS_REPORT.md)
- [חלוקת עבודה מלאה ושוויונית לצוות](TEAM_WORK_PLAN.md)
- [הקשר הפרויקט](PROJECT_CONTEXT.md) · [בדיקות](TESTING.md) · [תמונת Backlog](docs/BACKLOG_SNAPSHOT.md)

## Structure
- `frontend/` – Web UI (Nginx)
- `backend/` – API server (Python / FastAPI + Supabase)
- `demo_app/` – Initial prototype (reference only)

## Prerequisites
- Docker Desktop (with Compose v2)
- Local `.env` file with Supabase credentials

## Setup & Run
1. Copy `.env.example` to `.env` and fill in `SUPABASE_URL` and `SUPABASE_KEY` (use the server-side `sb_secret_...` key).
2. Build and run: `docker compose up --build`
3. Open:
   - Frontend: http://localhost:3000
   - Backend Swagger docs: http://localhost:8000/docs
   - Health check: http://localhost:8000/health

## Stage C1 team checks

The shared database is already configured. Only for a fresh project, have the database owner review and run [the setup SQL](database/infra_checks.sql) once. Do not create a separate database per developer.

- Keep the server secret in the root .env as SUPABASE_KEY. Never paste it into the frontend, chat, logs or commits. Bind this unauthenticated demo to localhost only.
- After editing .env run `docker compose up -d --force-recreate backend`. A successful /health checks FastAPI only.
- On the home page, refresh records to read the latest 20. Use test data to submit a check and refresh again to verify it persisted.
- Click **ספור רשומות** to request GET /checks/count. Compare the total with `SELECT count(*) FROM public.infra_checks;` in the SQL editor. The total includes rows beyond the first 20. Do not clear shared data to test zero.
- Run isolated tests with `docker compose exec backend python -m unittest -v test_count`. These mock the database.
- Missing settings: verify the variable names in .env. PostgreSQL 42501: check the service_role grants in the setup SQL. Keep RLS enabled.

## Guest registration (TEST implementation)

The home-page guest action opens `guest.html`. The form requires name, phone and institution, with optional remaining profile fields and no photo in the initial scope. See [API](backend/GUEST_API.md), [schema and migration](database/GUEST_SCHEMA.md), [screen](frontend/GUEST_SCREEN.md), and [test cases](tests/browser/TEST_CASES.md).

Registration stays unavailable until an environment owner configures an approved Supabase TEST environment, Google OAuth and the allowed callback, managed institutions, and a separate `SUPABASE_PUBLISHABLE_KEY`. The server secret remains `SUPABASE_KEY`; it must never be used as the public key. No migration runs on startup. Do not execute the new migration against the shared project without separate review.

Run all API tests with `docker compose exec -T backend python -m unittest discover -v -p "test_*.py"`. See [TESTING.md](TESTING.md) for completely isolated Docker tests without credentials, including Playwright and PostgreSQL assertions. Mocks do not verify live OAuth or cloud persistence.

## Git workflow

Each member implements a separate home-page action that reads or writes the database. Start from an Azure Boards task, mark it Active when starting, and use a separate branch such as `feature/256-infra-check-count`. Include `AB#256` in commits and `Fixes AB#256` in the PR description, substituting your own task ID. Have the team lead review before merge. Never commit .env.
