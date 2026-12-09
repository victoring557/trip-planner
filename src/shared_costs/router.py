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

router = APIRouter()

# A database session for each request, from the shared database setup.
DbSession = Annotated[Session, Depends(get_db)]

NOT_FOUND = "Expense not found"


@router.post("/", response_model=ExpenseRead, status_code=status.HTTP_201_CREATED)
def post_expense(data: ExpenseCreate, db: DbSession):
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
    expense = update_expense(db, expense_id, data)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return expense


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_expense(expense_id: int, db: DbSession) -> Response:
    if not delete_expense(db, expense_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
