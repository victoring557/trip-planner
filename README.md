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
 
| Module | Owner | Main entity | Calculated result |
|---|---|---|---|
| Trips | Carlos Parra | trip (name, dates, destination) | trip length in days |
| Travellers | Jorge Plaza | traveller on a trip | cost per person |
| Bookings | Victor Boros | booking (flight, hotel, activity, price) | total booked per trip |
| Shared costs | Diana Rubaga | expense paid by a traveller, split between travellers | balance per person (paid − share) |
| Budget | Paul George | budget per category | amount left per category |
| Settle-up + currency | Matt Lassiouve (backup: Diana Rubaga) | settlement | who owes whom, in one currency |
 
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
├── docs/                     # architecture diagram (Paul and Diana)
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

```bash
cp .env.example .env
docker compose up
```

Open http://localhost:8080/app/ for the web pages and http://localhost:8000/docs for the API.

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
 