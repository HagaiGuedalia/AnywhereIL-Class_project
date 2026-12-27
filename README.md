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

## Git Workflow
- Create a branch per task (`git checkout -b feat/<short-name>`).
- Do not commit `.env`.
- Open a Pull Request for review before merging into `main`.
