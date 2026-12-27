# Anywhere in Israel – Project Context

Last updated: 2026-12-27. Update this file in your PR whenever something here changes.

Shared background for team members and their AI coding agents.

## The product

A non-profit web platform that matches guests (students, new Olim, lone soldiers) with host families for Shabbat and holidays across Israel. There are three user types: Guest, Host and Admin. Matching is rule-based (city, date, number of guests, place to sleep, level of observance). The system does not use AI. Notifications go out by email and WhatsApp through an external messaging service.

Links: [GitHub](https://github.com/HagaiGuedalia/AnywhereIL-Class_project) · [Azure DevOps](https://dev.azure.com/hguedali/Anywhere_in_Israel) · [Work split](TEAM_WORK_PLAN.md)

## Current stack (main)

| Part | Technology | Where |
| --- | --- | --- |
| Frontend | Static HTML served by Nginx | `frontend/`, http://localhost:3000 |
| Backend | Python, FastAPI | `backend/main.py`, http://localhost:8000/docs |
| Database | Supabase (PostgreSQL) | SQL files in `database/` |
| Sign-in | Google through Supabase Auth (planned) | |
| Run | Docker Compose | `docker compose up --build` |
| CI | GitHub Actions, check `backend-tests` | `.github/workflows/ci.yml` |

- `demo_app/` is the Google AI Studio prototype. It's for reference only and isn't part of the running system.
- The branch `reference/full-system` holds the earlier full system (SQLite, local sign-in). Use it only as a reference. Don't merge it back.

## Current state

- Working: backend health check, writing and reading `infra_checks` records, and counting them (the "ספור רשומות" button, with unit tests in `backend/test_count.py`).
- Next: the core tables migration (guests, hosts, requests, matches), Google sign-in in Supabase, then each member's user stories.

## Ownership

- Hagai owns the GitHub repo and the Supabase project. He configures Supabase settings, including the Google provider, and merges PRs after review.
- Story ownership and reviewers are in [TEAM_WORK_PLAN.md](TEAM_WORK_PLAN.md).

## Rules

- Never commit `.env` or paste Supabase keys anywhere (chat, logs, frontend code).
- Database changes go in numbered SQL files under `database/` (for example `database/001_core_tables.sql`). They're applied in the Supabase SQL Editor by Hagai.
- One branch per task, `AB#<TaskID>` in commits, a PR with a review before merging.

## Change log

- 2026-12-27: `main` reset to the Docker + Supabase baseline (PR #15). The full system was moved to `reference/full-system`. Restored the record-count feature (AB#256) and this file. Shortened the work plan.
