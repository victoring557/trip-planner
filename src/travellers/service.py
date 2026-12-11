"""Travellers: business logic and the calculated result. Owner: Jorge Plaza.

Calculated result: cost per person.
The total booked on a trip (from bookings), per currency, divided by how many
travellers are on that trip. EUR and USD are never added together.
Amounts are Decimal, rounded to the cent.
"""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.bookings.models import Booking
from src.travellers.models import Traveller
from src.travellers.schemas import CostPerPerson, TravellerCreate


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


def get_traveller(db: Session, traveller_id: int) -> Traveller | None:
    return db.get(Traveller, traveller_id)


def update_traveller(db: Session, traveller_id: int, data: TravellerCreate) -> Traveller | None:
    traveller = db.get(Traveller, traveller_id)
    if traveller is None:
        return None
    traveller.trip_id = data.trip_id
    traveller.name = data.name
    db.commit()
    db.refresh(traveller)
    return traveller


def delete_traveller(db: Session, traveller_id: int) -> bool:
    traveller = db.get(Traveller, traveller_id)
    if traveller is None:
        return False
    db.delete(traveller)
    db.commit()
    return True


def cost_per_person(db: Session, trip_id: int | None = None) -> list[CostPerPerson]:
    """Booked total per trip and currency, divided by the travellers on that trip.

    A trip with no travellers, or nothing booked, is left out.
    """
    counts: dict[int, int] = {}
    for traveller in list_travellers(db, trip_id):
        counts[traveller.trip_id] = counts.get(traveller.trip_id, 0) + 1

    query = select(Booking)
    if trip_id is not None:
        query = query.where(Booking.trip_id == trip_id)
    sums: dict[tuple[int, str], Decimal] = {}
    for booking in db.scalars(query).all():
        if booking.trip_id not in counts:
            continue
        key = (booking.trip_id, booking.currency)
        sums[key] = sums.get(key, Decimal("0.00")) + Decimal(booking.price)

    return [
        CostPerPerson(
            trip_id=key[0],
            currency=key[1],
            travellers=counts[key[0]],
            total=sums[key],
            cost_per_person=(sums[key] / Decimal(counts[key[0]])).quantize(Decimal("0.01")),
        )
        for key in sorted(sums)
    ]
