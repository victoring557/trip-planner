"""Settle-up + currency: business logic and the calculated result. Owner: Matt Lassiouve.

Calculated result: who owes whom, in one currency.
For now this only creates and lists settlements. The balance comes later.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.settle_up.models import Settlement
from src.settle_up.schemas import SettlementCreate


def create_settlement(db: Session, data: SettlementCreate) -> Settlement:
    row = Settlement(
        trip_id=data.trip_id,
        from_traveller_id=data.from_traveller_id,
        to_traveller_id=data.to_traveller_id,
        amount=data.amount,
        currency=data.currency,
        date=data.date,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_settlements(db: Session, trip_id: int | None = None) -> list[Settlement]:
    query = select(Settlement).order_by(Settlement.id)
    if trip_id is not None:
        query = query.where(Settlement.trip_id == trip_id)
    return list(db.scalars(query).all())
