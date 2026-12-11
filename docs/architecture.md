# Architecture

Trip planner is one product made of six modules: one FastAPI API, one database and one web frontend.

## How the parts fit

```mermaid
flowchart LR
    user([Browser])

    subgraph web["web container (nginx)"]
        pages["Frontend<br/>shell, dashboard,<br/>one page per module"]
    end

    subgraph api["api container (FastAPI)"]
        main["src/main.py<br/>one app, one router per module"]
        trips["Trips"]
        travellers["Travellers"]
        bookings["Bookings"]
        shared["Shared costs"]
        budget["Budget"]
        settle["Settle-up + currency"]
        dbmod["src/database.py<br/>Base, get_db, init_db"]
    end

    db[("Database<br/>SQLite file, set by DATABASE_URL")]

    user -->|"http://localhost:8080/app/"| pages
    pages -->|"/api/... proxied by nginx"| main
    main --> trips & travellers & bookings & shared & budget & settle
    trips & travellers & bookings & shared & budget & settle --> dbmod
    dbmod --> db
    settle -.->|"uses the balances"| shared
```

## The modules

| Module | Owner | Main entity | Calculated result | API |
|---|---|---|---|---|
| Trips | Carlos Parra | trip | trip length in days | `/api/trips` |
| Travellers | Jorge Plaza | traveller on a trip (the users of the app) | cost per person | `/api/travellers` |
| Bookings | Victor Boros | booking | total booked per trip | `/api/bookings` |
| Shared costs | Diana Rubaga | expense paid by one traveller, split between travellers | balance per person (paid − share) | `/api/shared_costs` |
| Budget | Paul George | budget per category | amount left per category | `/api/budget` |
| Settle-up + currency | Matt Lassiouve | settlement | who owes whom, in one currency | `/api/settle_up` |

Every module has the same four files in `src/<module>/`: `models.py` (tables), `schemas.py` (what the API receives and returns), `service.py` (logic and the calculated result) and `router.py` (endpoints). Its tests are in `tests/<module>/` and its page is in `frontend/pages/<module>/`.

## Features that cross modules

- **Dashboard** (Carlos): one summary per trip, built from every module's API.
- **Settle-up** (Matt): turns the balances from Shared costs into the payments that settle the trip, converted to one currency.
- **Shared costs page** (Diana): uses Trips for the trip picker and dates, and Travellers for who is on the trip.

## One request, step by step

1. The browser opens a page, for example `/app/pages/shared_costs/`, served by nginx.
2. The page's JavaScript calls `/api/shared_costs/balances?trip_id=1`.
3. nginx passes every `/api/` request to the `api` container on port 8000.
4. FastAPI sends it to the Shared costs router. The router gets a database session from `get_db`.
5. The service reads the expenses, calculates the balances and returns JSON.

## Running it

| How | Command | Web pages | API docs |
|---|---|---|---|
| Docker (whole product) | `cp .env.example .env` then `docker compose up` | http://localhost:8080/app/ | http://localhost:8000/docs |
| Local (development) | `uv sync` then `uv run uvicorn src.main:app --reload` | http://127.0.0.1:8000/app/ | http://127.0.0.1:8000/docs |

Settings come from environment variables. `DATABASE_URL` picks the database: with Docker it comes from `.env` (`sqlite:////app/data/trip_planner.db`, kept in the `data/` folder through a volume), and without it the app uses the SQLite file `data/trip_planner.db`.

## Quality checks

GitHub Actions runs Ruff (lint and format) and pytest on every pull request. `main` is protected: each change needs a pull request approved by another member.

## Milestone 4: the cloud (planned)

On Azure the same two containers run as two Container Apps, each with its own public address: `api` (FastAPI) and `web` (nginx with the frontend). The images are built by GitHub Actions, and the database moves to an Azure-managed one, chosen through `DATABASE_URL`.
