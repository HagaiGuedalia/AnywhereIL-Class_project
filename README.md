# Anywhere in Israel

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

## Git workflow

Each member implements a separate home-page action that reads or writes the database. Start from an Azure Boards task, mark it Active when starting, and use a separate branch such as `feature/256-infra-check-count`. Include `AB#256` in commits and `Fixes AB#256` in the PR description, substituting your own task ID. Have the team lead review before merge. Never commit .env.
