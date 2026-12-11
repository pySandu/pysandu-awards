# pySandu Awards

The system behind our friend group's yearly awards ceremony. Friends vote in each category from their phones, and the host puts the results on the big screen live during the ceremony.

> **Status:** foundation (M1) in place: data model, API skeleton with admin login, screen routes, CI and deploy config. Voting, results and the live display are still being built.

## How it works

```
 friends (phones)                host (big screen)
        │  vote                         ▲  live results
        ▼                               │
 ┌──────────────────── frontend (Nuxt) ──────────────────────┐
 │  /vote: pick a nominee per category                       │
 │  /live: host view, reveals winners category by category   │
 └───────────────────────────┬───────────────────────────────┘
                             │ HTTP / JSON
                             ▼
 ┌──────────────────── backend (FastAPI) ────────────────────┐
 │  receives votes, stores them in Postgres, aggregates      │
 │  per category with pandas and returns the rankings        │
 └───────────────────────────┬───────────────────────────────┘
                             │ SQL
                             ▼
                  ┌──────── Postgres ────────┐
                  │  editions, categories,   │
                  │  nominees, votes         │
                  └──────────────────────────┘
```

- **Voting:** each friend picks one nominee per category.
- **Results:** the backend stores votes in Postgres, scoped by edition so each year's data is kept, and computes counts and rankings with pandas `groupby`.
- **Ceremony:** the host view gets results from the API and reveals winners on screen.

## Stack

| Part | Tech |
|------|------|
| `backend/` | Python 3.14, [FastAPI](https://fastapi.tiangolo.com/), [pandas](https://pandas.pydata.org/), [PostgreSQL](https://www.postgresql.org/), managed with [uv](https://docs.astral.sh/uv/), linted with [Ruff](https://docs.astral.sh/ruff/) |
| `frontend/` | [Nuxt 4](https://nuxt.com/), Vue 3, [Nuxt UI](https://ui.nuxt.com/), Tailwind CSS 4, Pinia / Pinia ORM, managed with [pnpm](https://pnpm.io/) |

## Getting started

### Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (installs Python 3.14 for you)
- Node.js and [pnpm](https://pnpm.io/installation)

### Backend

```sh
cd backend
docker compose up -d                 # local Postgres (compose file is at the repo root)
cp .env.example .env                 # then fill it in; `--env-file` below loads it
uv sync                              # create .venv and install dependencies
uv run --env-file .env alembic upgrade head          # create/upgrade the schema
uv run --env-file .env fastapi dev                   # http://localhost:8000/docs
uv run --env-file .env pytest                        # needs DATABASE_URL; tests rebuild the schema from scratch
uv run ruff check .
```

| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | Postgres URL (`postgres://` or `postgresql://` both work) |
| `ADMIN_PASSWORD` | Password for the Admin UI and Live Control UI. If unset, nobody can log in. |
| `SESSION_SECRET` | Signs admin sessions (12 h). Changing it logs everyone out. |
| `CORS_ORIGINS` | Comma-separated frontend origins allowed to call the API |

Data model: [docs/modelo-dados.md](docs/modelo-dados.md). New migration after changing `models.py`: `uv run alembic revision --autogenerate -m "..."`.

### Frontend

```sh
cd frontend
pnpm install
pnpm dev   # http://localhost:3000, API at http://127.0.0.1:8000 (override with NUXT_PUBLIC_API_BASE)
pnpm lint
```

Screens: `/admin` (host), `/vote/<token>` (friends), `/live-control` (co-host), `/live` (big screen).

Other scripts: `pnpm build`, `pnpm preview`, `pnpm generate`.

## Deploy (free tier)

CI (`.github/workflows/ci.yml`) runs backend lint and tests against Postgres, plus frontend lint and build, on every PR and push to `main`. Each provider deploys `main` automatically through its Git integration.

| Part | Provider | Free-tier limits (checked 2026-12) |
|------|----------|-------------------------------------|
| Frontend | [Vercel](https://vercel.com/pricing) Hobby, project root `frontend/` | 100 GB/month data transfer, 1M function invocations/month, 4 h active CPU/month. Personal use only. |
| Backend | [Render](https://render.com/docs/free) free web service, from `render.yaml` | 750 instance-hours/month. Sleeps after 15 min without traffic, and the next request takes about 1 min to wake it. |
| Postgres | [Neon](https://neon.com/pricing) Free | 1 GB/project, 100 CU-hours/project. Scales to zero after 5 min. Data is never deleted for inactivity, and no card is needed. |

Render's own free Postgres is not used because it expires after 30 days, and data must survive between editions.

Setup, done once in each dashboard:

1. **Neon**: create a project and copy its connection string.
2. **Render**: New → Blueprint → this repo. Set `DATABASE_URL` (from Neon), `ADMIN_PASSWORD` and `CORS_ORIGINS` (the Vercel URL). `SESSION_SECRET` is generated. Migrations run on every start.
3. **Vercel**: import the repo with Root Directory `frontend` and set `NUXT_PUBLIC_API_BASE` to the Render URL.

Secrets live only in the provider dashboards and are never committed. Wake the backend (open `/health`) well before the ceremony.

## Project layout

```
pysandu-awards/
├── backend/            FastAPI + pandas service (Postgres storage)
│   ├── pyproject.toml
│   └── src/backend/
└── frontend/           Nuxt app (voting + live host view)
    ├── nuxt.config.ts
    └── app/
```

## License

[MIT](LICENSE)
