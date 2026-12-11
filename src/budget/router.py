"""Budget: API endpoints, mounted at /api/budget/ in main.py. Owner: Paul George.

POST   /                  create a budget for a category
GET    /                  list budgets (?trip_id=1 for one trip)
GET    /left              amount left per category (?trip_id=1, required)
GET    /{budget_id}       read one budget
PUT    /{budget_id}       update a budget (send all fields)
DELETE /{budget_id}       delete a budget
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from src.budget.schemas import BudgetCreate, BudgetOut, CategoryLeft
from src.budget.service import (
    create_budget,
    delete_budget,
    get_budget,
    list_budgets,
    trip_amount_left,
    update_budget,
)
from src.database import get_db
from src.trips.models import Trip

router = APIRouter()

# A database session for each request, from the shared database setup.
DbSession = Annotated[Session, Depends(get_db)]

NOT_FOUND = "Budget not found"
TRIP_NOT_FOUND = "Trip not found"


@router.post("/", response_model=BudgetOut, status_code=status.HTTP_201_CREATED)
def post_budget(data: BudgetCreate, db: DbSession):
    if db.get(Trip, data.trip_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=TRIP_NOT_FOUND)
    return create_budget(db, data)


@router.get("/", response_model=list[BudgetOut])
def get_budgets(db: DbSession, trip_id: int | None = None):
    # ?trip_id=1 shows only the budgets of that trip.
    return list_budgets(db, trip_id)


# Declared before /{budget_id}, so "left" is not read as an id.
@router.get("/left", response_model=list[CategoryLeft])
def get_amount_left(trip_id: int, db: DbSession):
    return trip_amount_left(db, trip_id)


@router.get("/{budget_id}", response_model=BudgetOut)
def get_one_budget(budget_id: int, db: DbSession):
    budget = get_budget(db, budget_id)
    if budget is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return budget


@router.put("/{budget_id}", response_model=BudgetOut)
def put_budget(budget_id: int, data: BudgetCreate, db: DbSession):
    if db.get(Trip, data.trip_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=TRIP_NOT_FOUND)
    budget = update_budget(db, budget_id, data)
    if budget is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return budget


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_budget(budget_id: int, db: DbSession) -> Response:
    if not delete_budget(db, budget_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
