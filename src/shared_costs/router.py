"""Shared costs: API endpoints, mounted at /api/shared_costs/. Owner: Diana Rubaga."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database import get_db
from src.shared_costs.models import Expense
from src.shared_costs.schemas import ExpenseCreate, ExpenseRead

router = APIRouter()

# A database session for each request, from the shared database setup.
DbSession = Annotated[Session, Depends(get_db)]


@router.post("/", response_model=ExpenseRead, status_code=status.HTTP_201_CREATED)
def create_expense(data: ExpenseCreate, db: DbSession) -> Expense:
    """Save a new expense in the database."""
    expense = Expense(**data.model_dump())
    expense.currency = expense.currency.upper()
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


@router.get("/", response_model=list[ExpenseRead])
def list_expenses(db: DbSession) -> list[Expense]:
    """List all expenses from the database."""
    return list(db.scalars(select(Expense).order_by(Expense.id)))
