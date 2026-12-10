# pySandu Awards

The system behind our friend group's yearly awards ceremony. Friends vote in each category from their phones, and the host puts the results on the big screen live during the ceremony.

> **Status:** early scaffold. The stack is set up; voting, results and the live display are still being built.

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
uv sync          # create .venv and install dependencies
uv run backend   # run the package entry point
uv run ruff check .
```

Once the FastAPI app exists, run it with `uv run fastapi dev <path-to-app>`. The interactive API docs will be at <http://localhost:8000/docs>.

### Frontend

```sh
cd frontend
pnpm install
pnpm dev         # http://localhost:3000
```

Other scripts: `pnpm build`, `pnpm preview`, `pnpm generate`.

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
