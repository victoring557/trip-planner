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
├── frontend/Dockerfile       # image of the web pages: nginx + write-config.sh (Jorge)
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
| `web` | nginx, built from `frontend/Dockerfile`: the same image as on Azure. It serves the pages, and `write-config.sh` writes `config.js` with the API's address (`API_BASE`) when it starts | 8080 |

**Settings (`.env`).** The app reads its settings from environment variables. `.env.example` lists them with safe example values and is committed. `.env` is your own copy, is listed in `.gitignore` and is never committed. Docker Compose loads it into the `api` service.

| Variable | What it does | Example |
|---|---|---|
| `DATABASE_URL` | which database the API uses | `sqlite:////app/data/trip_planner.db` |
| `CORS_ORIGINS` | addresses of the web pages allowed to call the API, separated by commas | `http://localhost:8080` |

Without a `.env` (for example with `uv run uvicorn`), the app falls back to the SQLite file `data/trip_planner.db`.

**Data.** The database file is in `data/`, which is mounted into the `api` container, so your data stays when the containers stop or are rebuilt. Delete `data/trip_planner.db` to start again with an empty database.

**Useful commands.**

```bash
docker compose up --build     # start, and rebuild the API after a change in src/
docker compose down           # stop and remove the containers (the data stays)
docker compose logs api       # see the API's output and errors
```

The pages are copied into the `web` image, so after a change in `frontend/` run `docker compose up --build` again.

## Running on Azure

The product runs on Azure, in the resource group `rg-smd-g5` (West Europe):

- **Web pages:** https://trip-web.purpledune-4943c252.westeurope.azurecontainerapps.io/app/
- **API:** https://trip-api.purpledune-4943c252.westeurope.azurecontainerapps.io/docs

The first request after a quiet time takes a few seconds: the apps and the database wake up from zero.

The architecture diagram, for Docker Compose and for Azure, is in [docs/architecture.md](docs/architecture.md).

### How a change reaches Azure

Every push to `main` runs the workflow in `.github/workflows/ci.yml`:

1. **checks:** Ruff and the tests.
2. **images:** only on `main`, after the checks pass. Builds the images `api` (from `Dockerfile`) and `web` (from `frontend/Dockerfile`) and pushes them to the registry, tagged with the commit (`api:<commit>`).
3. **deploy:** updates the Container Apps `trip-api` and `trip-web` to the images of that commit, then calls the API until it answers.

GitHub signs in to Azure without a password: the managed identity `smd-g5-github` has federated credentials for this repository's branch `main` (OIDC). The workflow reads three secrets (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, which are identifiers, not passwords) and two variables (`ACR_NAME`, `RESOURCE_GROUP`) from the repository settings. Going back to an earlier version is the same `az containerapp update` with the tag of an earlier commit.

### Azure resources and cost

| Resource | Name | What it does | Cost per month |
|---|---|---|---|
| Container registry, Basic | `smdg5tripplanner` | stores the `api` and `web` images | about USD 5 |
| Container App | `trip-api` | the FastAPI app, port 8000, 0 to 1 replicas | about USD 0: stops with no requests, inside the monthly free amount |
| Container App | `trip-web` | nginx with the pages, port 80, 0 to 1 replicas | about USD 0: same as above |
| Container Apps environment | `trip-env` | the shared space of the two apps, with their logs | nothing |
| Log Analytics workspace | `workspace-rgsmdg5…` | the apps' logs | a few cents |
| Azure SQL server and database, serverless | `smd-g5-trip-sql` / `tripplanner` | the data, pauses after an hour without connections | USD 0 inside the free monthly amount |
| Managed identity | `smd-g5-github` | GitHub Actions and the apps sign in with it, no password | nothing |

**Total: about USD 5 a month**, almost all of it the registry.

### Secrets

The only secret is the database password. It is kept in a file outside the repository (`~/smd/trip-db-password`) and in Azure as a secret of the API's Container App (`DATABASE_URL=secretref:database-url`). It is never in the images, in Git or in this README.

### The commands that created the resources

The values come from `~/smd/team.sh`, outside the repository:

```bash
LOCATION=westeurope
RG=rg-smd-g5
IDENTITY=smd-g5-github
ACR=smdg5tripplanner
SQL_SERVER=smd-g5-trip-sql
DB_PASSWORD_FILE=~/smd/trip-db-password
GH_REPO=victoring557/trip-planner
```

The resource group and the identity were created by the course. Everything else, in order:

```bash
source ~/smd/team.sh

# Registry
az acr create --resource-group "$RG" --name "$ACR" --sku Basic

# GitHub Actions may sign in as the identity, only from the branch main of this repository
az identity federated-credential create --resource-group "$RG" --identity-name "$IDENTITY" \
  --name github-main-names --subject "repo:$GH_REPO:ref:refs/heads/main" \
  --issuer https://token.actions.githubusercontent.com --audiences api://AzureADTokenExchange
az identity federated-credential create --resource-group "$RG" --identity-name "$IDENTITY" \
  --name github-main-ids --subject "repo:victoring557@53947628/trip-planner@1465749750:ref:refs/heads/main" \
  --issuer https://token.actions.githubusercontent.com --audiences api://AzureADTokenExchange

# Database: serverless, free amount, paused when idle; reachable from Azure services
echo "Db-$(openssl rand -hex 12)" > "$DB_PASSWORD_FILE" && chmod 600 "$DB_PASSWORD_FILE"
az sql server create --resource-group "$RG" --name "$SQL_SERVER" --location "$LOCATION" \
  --admin-user tripadmin --admin-password "$(cat "$DB_PASSWORD_FILE")"
az sql server firewall-rule create --resource-group "$RG" --server "$SQL_SERVER" \
  --name allow-azure --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0
az sql db create --resource-group "$RG" --server "$SQL_SERVER" --name tripplanner \
  --edition GeneralPurpose --family Gen5 --capacity 2 --compute-model Serverless \
  --use-free-limit --free-limit-exhaustion-behavior AutoPause --auto-pause-delay 60

# Where the apps run
az containerapp env create --name trip-env --resource-group "$RG" --location "$LOCATION"

# The API, from the latest image the workflow pushed, with the database URL as a secret
TAG=$(az acr repository show-tags --name "$ACR" --repository api --orderby time_desc --top 1 --output tsv)
IDENTITY_ID=$(az identity show --resource-group "$RG" --name "$IDENTITY" --query id --output tsv)
DATABASE_URL="mssql+pymssql://tripadmin:$(cat "$DB_PASSWORD_FILE")@$SQL_SERVER.database.windows.net/tripplanner"
az containerapp create --name trip-api --resource-group "$RG" --environment trip-env \
  --image "$ACR.azurecr.io/api:$TAG" \
  --registry-server "$ACR.azurecr.io" --registry-identity "$IDENTITY_ID" \
  --ingress external --target-port 8000 --min-replicas 0 --max-replicas 1 --cpu 0.25 --memory 0.5Gi \
  --secrets database-url="$DATABASE_URL" --env-vars DATABASE_URL=secretref:database-url
API_URL=https://$(az containerapp show --name trip-api --resource-group "$RG" --query properties.configuration.ingress.fqdn --output tsv)

# The web pages, told where the API is; then the API allows the pages' address (CORS)
az containerapp create --name trip-web --resource-group "$RG" --environment trip-env \
  --image "$ACR.azurecr.io/web:$TAG" \
  --registry-server "$ACR.azurecr.io" --registry-identity "$IDENTITY_ID" \
  --ingress external --target-port 80 --min-replicas 0 --max-replicas 1 --cpu 0.25 --memory 0.5Gi \
  --env-vars API_BASE="$API_URL"
WEB_URL=https://$(az containerapp show --name trip-web --resource-group "$RG" --query properties.configuration.ingress.fqdn --output tsv)
az containerapp update --name trip-api --resource-group "$RG" --set-env-vars CORS_ORIGINS="$WEB_URL"
```

`API_BASE` is the API's address without `/api`: the pages' `api()` helper adds `/api/...` itself.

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
 