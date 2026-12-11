# Trip planner
 
Group project for Software Management & Development (IE), Team 5.
 
A small app for planning trips with friends: the trip, who is going, bookings, shared costs, the budget, and who owes whom at the end.
 
## What makes it different

For friends who travel together and want to stay friends after the bill. Trip planner remembers who paid for the dinner, the taxi and the beach day, and who each one was for, then splits every cost fairly, down to the last cent. No spreadsheets, no awkward maths at the airport: everyone sees what they paid, their fair share, and whether they get money back or owe a little. Euros and dollars never get mixed up, budgets show what is left to spend, and one dashboard tells the story of the whole trip.

## Team
 
| Member | GitHub |
|---|---|
| Carlos Parra | @carlosparra11 |
| Jorge Plaza | @jorgeplza |
| Victor Boros | @victoring557 |
| Diana Rubaga | @dianarubaga |
| Paul George | @paulhgeorge-creator |
| Matt Lassiouve | @mattlasscode |
 
## Modules
 
| Module | Owner | Main entity | Calculated result | Result endpoint |
|---|---|---|---|---|
| Trips | Carlos Parra | trip (name, dates, destination) | trip length in days | `GET /api/trips/{id}` |
| Travellers | Jorge Plaza | traveller on a trip (the users of the app) | cost per person | `GET /api/travellers/cost-per-person` |
| Bookings | Victor Boros | booking (flight, hotel, activity, price) | total booked per trip | `GET /api/bookings/totals` |
| Shared costs | Diana Rubaga | expense paid by a traveller, split between travellers | balance per person (paid − share) | `GET /api/shared_costs/balances` |
| Budget | Paul George | budget per category | amount left per category | `GET /api/budget/left` |
| Settle-up + currency | Matt Lassiouve (backup: Diana Rubaga) | settlement | who owes whom, in one currency | `GET /api/settle_up/who-owes-whom` |

Every module has create, list, read, update and delete under `/api/<module>/` (`POST /`, `GET /`, `GET /{id}`, `PUT /{id}`, `DELETE /{id}`), tests in `tests/<module>/` and a page at `/app/pages/<module>/`. The full list of endpoints is in the API docs at `/docs`.

## How the modules work together

- **Dashboard** (Carlos): one summary per trip, built from every module's API.
- **Settle-up** (Matt): turns the balances from Shared costs into the payments that settle the trip, in one currency.
- **Cost per person** (Jorge): the total booked in Bookings, divided by the travellers on the trip.
- **Shared costs** (Diana): the trip picker comes from Trips, and who paid and who shares a cost come from Travellers.

The architecture diagram and a request followed step by step are in [docs/architecture.md](docs/architecture.md).
 
## Shared jobs
 
| Job | Owner |
|---|---|
| Continuous integration (GitHub Actions: Ruff and tests on every PR) | Victor Boros |
| Containers and configuration (Dockerfile, Docker Compose, .env.example) | Jorge Plaza |
| Cloud deployment (Azure resources, deployment and cost) | Diana Rubaga |
| Frontend shell and dashboard | Carlos Parra |
| Database (shared setup, common base, sample data) | Matt Lassiouve (backup: Diana Rubaga) |
| Code review (review rules, every PR reviewed) | Matt Lassiouve (backup: Diana Rubaga) |
| Documentation and board (README, architecture diagram, issues) | Paul George, together with Diana Rubaga |
 
The settle-up module and the Database and Code review jobs have a backup owner, because the cross-module result (who owes whom) depends on them. The backup knows that code and can take over if needed.

## Project structure
 
```
trip-planner/
├── pyproject.toml            # uv project: dependencies and tools
├── src/
│   ├── main.py               # the one FastAPI app; every module's router is included here
│   ├── database.py           # shared database setup (Matt, backup: Diana Rubaga)
│   ├── trips/                # Carlos
│   ├── travellers/           # Jorge
│   ├── bookings/             # Victor
│   ├── shared_costs/         # Diana
│   ├── budget/               # Paul
│   └── settle_up/            # Matt (backup: Diana Rubaga)
├── tests/<module>/           # each module's tests
├── frontend/                 # shell and dashboard (Carlos), pages/<module>/ for each module's page
├── data/                     # sample data (Matt, backup: Diana Rubaga)
├── docs/architecture.md      # architecture diagram (Paul and Diana)
├── Dockerfile                # image of the API (Jorge)
├── docker-compose.yml        # api + web services (Jorge)
├── nginx.conf                # web service: serves the pages, passes /api/ to the API (Jorge)
├── .env.example              # settings to copy into .env (Jorge)
└── .github/workflows/        # CI (Victor)
```
 
Each module folder has the same four files:
 
- `models.py`: the database tables
- `schemas.py`: what the API receives and returns
- `service.py`: the business logic and the calculated result
- `router.py`: the endpoints, under `/api/<module>/`

Work only in your own module folder. The routers are already included in `main.py`, so you don't need to edit it.
 
## Running the API
 
```bash
uv sync
uv run uvicorn src.main:app --reload
```
 
Then open http://127.0.0.1:8000/docs for the API and http://127.0.0.1:8000/app/ for the web pages.

## Running with Docker

The whole product starts with one command, from a fresh clone. You only need Docker Desktop running.

```bash
cp .env.example .env
docker compose up --build
```

Open http://localhost:8080/app/ for the web pages and http://localhost:8000/docs for the API.

Docker Compose starts two services:

| Service | What it is | Port |
|---|---|---|
| `api` | the FastAPI app, built from the `Dockerfile` (Python 3.12 and uv) | 8000 |
| `web` | nginx, serving the pages in `frontend/` and passing every `/api/` request to `api` | 8080 |

**Settings (`.env`).** The app reads its settings from environment variables. `.env.example` lists them with safe example values and is committed. `.env` is your own copy, is listed in `.gitignore` and is never committed. Docker Compose loads it into the `api` service.

| Variable | What it does | Example |
|---|---|---|
| `DATABASE_URL` | which database the API uses | `sqlite:////app/data/trip_planner.db` |

Without a `.env` (for example with `uv run uvicorn`), the app falls back to the SQLite file `data/trip_planner.db`.

**Data.** The database file is in `data/`, which is mounted into the `api` container, so your data stays when the containers stop or are rebuilt. Delete `data/trip_planner.db` to start again with an empty database.

**Useful commands.**

```bash
docker compose up --build     # start, and rebuild the API after a change in src/
docker compose down           # stop and remove the containers (the data stays)
docker compose logs api       # see the API's output and errors
```

Pages in `frontend/` are mounted into `web`, so a change there only needs a browser refresh.

## Settle-up

Who owes whom is `GET /api/settle_up/who-owes-whom?trip_id=1&currency=EUR`.

It reads each traveller's balance from shared costs (positive means the group owes them, negative means they owe the group), subtracts settlements already recorded for that trip, converts every amount into the chosen currency, and returns a short list of payments that clears what is left. The biggest debtor pays the biggest creditor first. A recorded settlement is money that has already been paid: it raises the payer's balance and lowers the receiver's.

Rates are fixed, with the euro as the base. They are not live rates. 1 EUR is 1.10 USD, 0.85 GBP, 0.95 CHF and 160 JPY. An unknown currency, on a settlement or on this result, returns 422.

Settlements themselves are the usual create, list, read, update and delete under `/api/settle_up/`. The page is at `/app/pages/settle_up/`.
 
## Running the checks
 
The same checks the CI runs on every pull request:
 
```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```
 
`uv run ruff format .` fixes the formatting for you.
 
## How we work
 
- Every change goes through a pull request, approved by another member, merged with a merge commit.
- Tasks are GitHub issues on the project board, assigned to their owner.

## Conventions
 
- Stack: uv, Python 3.12 or newer, FastAPI, SQLAlchemy 2.
- Each module is a package under `src/<module>/` with `models.py`, `schemas.py`, `service.py` and `router.py`.
- API routes are the ones mounted in `src/main.py`: `/api/trips`, `/api/travellers`, `/api/bookings`, `/api/shared_costs`, `/api/budget`, `/api/settle_up`.
- Money is `Decimal` in Python and `NUMERIC(12, 2)` in the database. Never use float.
- Currency is a 3-letter ISO code, for example `EUR`.
- Dates are ISO `YYYY-MM-DD`.
- Branch names look like `job/...` for a shared job and `module/...` for a module.
- Models inherit from `src.database.Base`. Routers take a session with `Annotated[Session, Depends(get_db)]` (Ruff rule B008 rejects `db: Session = Depends(get_db)`).

## Review rules
 
- Every change goes through a pull request.
- At least one teammate has to approve before it is merged.
- Merge with a merge commit only.
- Do not merge your own pull request without a review.
- Every member reviews teammates' pull requests, not only the same one or two people.
- The reviewer checks that the endpoints read and write the database, that money is not a float, that the change stays in the owner's folder, and that the app starts with `uv run uvicorn src.main:app`.

## Working in one repository
 
We use trunk-based development: `main` is the only long-lived branch, and it always runs.
 
- `main` is protected: no direct pushes, every change needs a pull request with 1 approval from another member.
- One short-lived branch per task or issue, named `module/<module>-<task>` or `job/<job>-<task>`, deleted after merging.
- Keep pull requests small: one module or one job at a time, and only files in your own folder.
- Bring `main` into your branch often (`git pull origin main`), and always before opening a pull request.
- CI (Ruff and the tests) must pass before merging.
- Link the pull request to its issue (`Closes #<number>`) so the board stays up to date.

Why not Gitflow: we are six people building separate modules over a few weeks. Gitflow's long-lived `develop` and release branches would add merges and conflicts without any benefit. Short branches merged into `main` keep everyone working on the same up-to-date code.
 