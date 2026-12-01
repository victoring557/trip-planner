"""Shared costs: database tables. Owner: Diana Rubaga."""

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class Expense(Base):
    """A cost paid by one traveller for a trip (dinner, taxi, groceries...)."""

    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(index=True)
    paid_by_traveller_id: Mapped[int] = mapped_column(index=True)
    description: Mapped[str] = mapped_column(String(200))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))  # money: never float
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    spent_on: Mapped[date] = mapped_column(Date)
