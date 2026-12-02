"""Travellers: business logic and the calculated result. Owner: Jorge Plaza.

Calculated result: cost per person.
For now this creates and lists travellers. The cost per person comes next.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.travellers.models import Traveller
from src.travellers.schemas import TravellerCreate


def create_traveller(db: Session, data: TravellerCreate) -> Traveller:
    traveller = Traveller(trip_id=data.trip_id, name=data.name)
    db.add(traveller)
    db.commit()
    db.refresh(traveller)
    return traveller


def list_travellers(db: Session, trip_id: int | None = None) -> list[Traveller]:
    query = select(Traveller).order_by(Traveller.id)
    if trip_id is not None:
        query = query.where(Traveller.trip_id == trip_id)
    return list(db.scalars(query).all())
