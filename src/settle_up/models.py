"""Settle-up + currency: database tables. Owner: Matt Lassiouve.

Main entity: settlement.
Money is Decimal in Python and NUMERIC(12, 2) in the database, never float.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class Settlement(Base):
    __tablename__ = "settlements"

    # trip_id and the traveller ids refer to the other modules.
    # No foreign key, so a settlement does not block deleting a trip.
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_id: Mapped[int] = mapped_column(Integer, nullable=False)
    from_traveller_id: Mapped[int] = mapped_column(Integer, nullable=False)
    to_traveller_id: Mapped[int] = mapped_column(Integer, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
