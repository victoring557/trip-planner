"""Budget: business logic and the calculated result. Owner: Paul George.

Calculated result: amount left per category.
For now this creates and lists budgets. The amount left comes next.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.budget.models import Budget
from src.budget.schemas import BudgetCreate

# TODO: amount left per category. Subtract what the trip has already spent
# in that category (bookings and shared costs) from this limit.
# Not part of Milestone 2.


def create_budget(db: Session, data: BudgetCreate) -> Budget:
    budget = Budget(
        trip_id=data.trip_id,
        category=data.category,
        amount=data.amount,
        currency=data.currency,
    )
    db.add(budget)
    db.commit()
    db.refresh(budget)
    return budget


def list_budgets(db: Session, trip_id: int | None = None) -> list[Budget]:
    query = select(Budget).order_by(Budget.trip_id, Budget.category, Budget.id)
    if trip_id is not None:
        query = query.where(Budget.trip_id == trip_id)
    return list(db.scalars(query).all())
