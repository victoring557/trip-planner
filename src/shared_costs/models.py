"""Shared costs: database tables. Owner: Diana Rubaga.

Main entity: an expense paid by one traveller, split between one or more travellers.
Money is Decimal in Python and NUMERIC(12, 2) in the database, never float.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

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

    # Who the expense is split between. Deleting the expense deletes its shares.
    shares: Mapped[list["ExpenseShare"]] = relationship(
        cascade="all, delete-orphan",
        order_by="ExpenseShare.traveller_id",
    )

    @property
    def split_with(self) -> list[int]:
        """The ids of the travellers who share this expense."""
        return [share.traveller_id for share in self.shares]


class ExpenseShare(Base):
    """One traveller who shares one expense."""

    __tablename__ = "expense_shares"

    id: Mapped[int] = mapped_column(primary_key=True)
    expense_id: Mapped[int] = mapped_column(
        ForeignKey("expenses.id", ondelete="CASCADE"),
        index=True,
    )
    traveller_id: Mapped[int] = mapped_column(index=True)
