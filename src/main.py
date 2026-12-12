"""The one FastAPI application of the team.

Every module's router is already included below, under /api/<module>.
You don't need to edit this file to add endpoints: add them in your own
src/<module>/router.py.

Start it with:  uv run uvicorn src.main:app --reload
The web pages in frontend/ are served at http://127.0.0.1:8000/app/
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from src.bookings.router import router as bookings_router
from src.budget.router import router as budget_router
from src.database import init_db
from src.settle_up.router import router as settle_up_router
from src.shared_costs.router import router as shared_costs_router
from src.travellers.router import router as travellers_router
from src.trips.router import router as trips_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Create the tables when the app starts.
    init_db()
    yield


app = FastAPI(title="Trip planner", lifespan=lifespan)

# CORS: the web pages may call the API from another address (on Azure the web and the API
# are two Container Apps; in Docker Compose the pages are on :8080 and the API on :8000).
# CORS_ORIGINS lists the allowed page addresses, separated by commas. Empty = no other address.
CORS_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(trips_router, prefix="/api/trips", tags=["Trips"])
app.include_router(travellers_router, prefix="/api/travellers", tags=["Travellers"])
app.include_router(bookings_router, prefix="/api/bookings", tags=["Bookings"])
app.include_router(shared_costs_router, prefix="/api/shared_costs", tags=["Shared costs"])
app.include_router(budget_router, prefix="/api/budget", tags=["Budget"])
app.include_router(settle_up_router, prefix="/api/settle_up", tags=["Settle-up + currency"])


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# The frontend (shell, dashboard and each module's page), served from the same app
# so the pages can call /api/... directly. Owner: Carlos Parra (Frontend shell and dashboard).
FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"
app.mount("/app", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


@app.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    return RedirectResponse(url="/app/")
