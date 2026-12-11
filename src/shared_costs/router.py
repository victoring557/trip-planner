"""Shared costs: API endpoints, mounted at /api/shared_costs/. Owner: Diana Rubaga.

POST   /                      create an expense
GET    /                      list expenses (?trip_id=1 for one trip)
GET    /totals                total paid per person (?trip_id=1 for one trip)
GET    /balances              paid, share and balance per person (?trip_id=1)
GET    /{expense_id}          read one expense
PUT    /{expense_id}          update an expense (send all fields)
DELETE /{expense_id}          delete an expense
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from src.database import get_db
from src.shared_costs.schemas import ExpenseCreate, ExpenseRead, PersonBalance, PersonTotal
from src.shared_costs.service import (
    create_expense,
    delete_expense,
    get_expense,
    list_expenses,
    trip_balances,
    trip_totals,
    update_expense,
)
from src.travellers.models import Traveller
from src.trips.models import Trip

router = APIRouter()

# A database session for each request, from the shared database setup.
DbSession = Annotated[Session, Depends(get_db)]

NOT_FOUND = "Expense not found"
TRIP_NOT_FOUND = "Trip not found"
TRAVELLER_NOT_FOUND = "Traveller not found"
WRONG_TRIP = "Traveller belongs to a different trip"


def _check_expense(data: ExpenseCreate, db: Session) -> None:
    """The trip and every traveller must exist, and the travellers must be on that trip."""
    if db.get(Trip, data.trip_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=TRIP_NOT_FOUND)
    seen: set[int] = set()
    for traveller_id in (data.paid_by_traveller_id, *data.split_with):
        if traveller_id in seen:
            continue
        seen.add(traveller_id)
        traveller = db.get(Traveller, traveller_id)
        if traveller is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=TRAVELLER_NOT_FOUND)
        if traveller.trip_id != data.trip_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=WRONG_TRIP)


@router.post("/", response_model=ExpenseRead, status_code=status.HTTP_201_CREATED)
def post_expense(data: ExpenseCreate, db: DbSession):
    _check_expense(data, db)
    return create_expense(db, data)


@router.get("/", response_model=list[ExpenseRead])
def get_expenses(db: DbSession, trip_id: int | None = None):
    return list_expenses(db, trip_id)


# Declared before /{expense_id}, so "totals" and "balances" are not read as an id.
@router.get("/totals", response_model=list[PersonTotal])
def get_totals(db: DbSession, trip_id: int | None = None):
    return trip_totals(db, trip_id)


@router.get("/balances", response_model=list[PersonBalance])
def get_balances(db: DbSession, trip_id: int | None = None):
    return trip_balances(db, trip_id)


@router.get("/{expense_id}", response_model=ExpenseRead)
def get_one_expense(expense_id: int, db: DbSession):
    expense = get_expense(db, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return expense


@router.put("/{expense_id}", response_model=ExpenseRead)
def put_expense(expense_id: int, data: ExpenseCreate, db: DbSession):
    _check_expense(data, db)
    expense = update_expense(db, expense_id, data)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return expense


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_expense(expense_id: int, db: DbSession) -> Response:
    if not delete_expense(db, expense_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
