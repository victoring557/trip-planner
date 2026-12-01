"""Budget: database tables. Owner: Paul George.

Main entity: budget per category.
Money is Decimal in Python and NUMERIC(12, 2) in the database, never float.
"""

from decimal import Decimal

from sqlalchemy import Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class Budget(Base):
    __tablename__ = "budgets"

    # trip_id is the id of a row in the trips table, stored as a plain number
    # the same way bookings, shared costs and settle-up do.
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_id: Mapped[int] = mapped_column(Integer, nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="EUR")
