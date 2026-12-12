# Architecture

Trip planner is one product made of six modules: one FastAPI API, one database and one web frontend.

## How the parts fit

The same two images run on a laptop with Docker Compose and on Azure. Only their settings (environment variables) change.

### On Azure

```mermaid
flowchart LR
    user([Browser])
    dev([Merge into main])

    subgraph gh["GitHub Actions (.github/workflows/ci.yml)"]
        checks["checks<br/>Ruff + pytest"] --> images["images<br/>build api + web,<br/>tag = commit"] --> deploy["deploy<br/>update both apps"]
    end

    acr[("Container registry<br/>smdg5tripplanner")]

    subgraph env["Container Apps environment trip-env (rg-smd-g5, West Europe)"]
        web["trip-web<br/>nginx + the pages<br/>API_BASE = API address"]
        api["trip-api<br/>FastAPI, one router per module<br/>CORS_ORIGINS = web address"]
    end

    sql[("Azure SQL, serverless<br/>smd-g5-trip-sql / tripplanner")]

    dev --> checks
    images -->|"push (OIDC sign-in,<br/>identity smd-g5-github)"| acr
    deploy --> web & api
    acr -.->|"pull images"| web & api
    user -->|"https://trip-web…/app/"| web
    user -->|"the pages call https://trip-api…/api/…"| api
    api -->|"DATABASE_URL (secret)"| sql
```

### On a laptop (Docker Compose)

```mermaid
flowchart LR
    user([Browser])
    web["web<br/>nginx + the pages<br/>localhost:8080"]
    api["api<br/>FastAPI<br/>localhost:8000"]
    db[("SQLite file<br/>data/trip_planner.db")]

    user -->|"http://localhost:8080/app/"| web
    user -->|"the pages call http://localhost:8000/api/…"| api
    api --> db
```

### Inside the API

```mermaid
flowchart LR
    main["src/main.py<br/>one app, CORS"]
    trips["Trips"]
    travellers["Travellers"]
    bookings["Bookings"]
    shared["Shared costs"]
    budget["Budget"]
    settle["Settle-up + currency"]
    dbmod["src/database.py<br/>Base, get_db, init_db"]

    main --> trips & travellers & bookings & shared & budget & settle
    trips & travellers & bookings & shared & budget & settle --> dbmod
    settle -.->|"uses the balances"| shared
    travellers -.->|"cost per person uses bookings"| bookings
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

1. The browser opens a page, for example `/app/pages/shared_costs/`, served by the `web` container (nginx).
2. The page loads `config.js`, which says where the API is (`API_BASE`). `write-config.sh` wrote it from an environment variable when the container started.
3. The page's JavaScript calls `API_BASE + /api/shared_costs/balances?trip_id=1`.
4. The API checks that the page's address is in `CORS_ORIGINS`, so the browser accepts the answer.
5. FastAPI sends the request to the Shared costs router, which gets a database session from `get_db`.
6. The service reads the expenses, calculates the balances and returns JSON.

## Running it

| Where | How | Web pages | API docs | Database |
|---|---|---|---|---|
| Azure | every merge into `main` deploys itself | https://trip-web.purpledune-4943c252.westeurope.azurecontainerapps.io/app/ | https://trip-api.purpledune-4943c252.westeurope.azurecontainerapps.io/docs | Azure SQL, serverless |
| Docker Compose | `cp .env.example .env` then `docker compose up --build` | http://localhost:8080/app/ | http://localhost:8000/docs | SQLite in `data/` |
| Local (development) | `uv sync` then `uv run uvicorn src.main:app --reload` | http://127.0.0.1:8000/app/ | http://127.0.0.1:8000/docs | SQLite in `data/` |

| Setting | Azure | Docker Compose |
|---|---|---|
| `DATABASE_URL` (API) | `mssql+pymssql://…` to Azure SQL, kept as a secret of `trip-api` | `sqlite:////app/data/trip_planner.db` from `.env` |
| `CORS_ORIGINS` (API) | the address of `trip-web` | `http://localhost:8080` from `.env` |
| `API_BASE` (web) | the address of `trip-api` | `http://localhost:8000` in `docker-compose.yml` |

## Quality and delivery

`main` is protected: each change needs a pull request approved by another member. On every pull request, GitHub Actions runs Ruff and the tests (`checks`). On every push to `main`, it also builds and pushes the two images, tagged with the commit (`images`), and updates both Container Apps to them (`deploy`). GitHub signs in to Azure as the managed identity `smd-g5-github` with OIDC: no password is stored anywhere. The Azure resources, their cost and the commands that created them are in the README, under "Running on Azure".
