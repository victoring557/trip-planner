"""Budget: API endpoints, mounted at /api/budget/ in main.py. Owner: Paul George.

Milestone 2: a POST / that creates an item and a GET / that lists them,
both reading and writing the database.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.budget.schemas import BudgetCreate, BudgetOut
from src.budget.service import create_budget, list_budgets
from src.database import get_db

router = APIRouter()


@router.post("/", response_model=BudgetOut, status_code=201)
def post_budget(data: BudgetCreate, db: Annotated[Session, Depends(get_db)]):
    return create_budget(db, data)


@router.get("/", response_model=list[BudgetOut])
def get_budgets(
    db: Annotated[Session, Depends(get_db)],
    trip_id: int | None = None,
):
    # ?trip_id=1 shows only the budgets of that trip.
    return list_budgets(db, trip_id)
