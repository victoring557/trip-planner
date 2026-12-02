"""Travellers: database tables. Owner: Jorge Plaza.

Main entity: traveller on a trip.
Money is Decimal in Python and NUMERIC(12, 2) in the database, never float.
"""

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base


class Traveller(Base):
    __tablename__ = "travellers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
