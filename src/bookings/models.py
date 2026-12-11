"""Bookings: database tables. Owner: Victor Boros.

Main entity: booking (flight, hotel, activity, price).
Money is Decimal in Python and NUMERIC(12, 2) in the database, never float.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class Booking(Base):
    __tablename__ = "bookings"

    # trip_id is the id of a row in the trips table, stored as a plain number.
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_id: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
