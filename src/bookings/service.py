"""Bookings: business logic and the calculated result. Owner: Victor Boros.

Calculated result: total booked per trip.
For now this creates and lists bookings. The total comes next.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.bookings.models import Booking
from src.bookings.schemas import BookingCreate


def create_booking(db: Session, data: BookingCreate) -> Booking:
    booking = Booking(
        trip_id=data.trip_id,
        kind=data.kind,
        name=data.name,
        price=data.price,
        currency=data.currency,
        date=data.date,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


def list_bookings(db: Session, trip_id: int | None = None) -> list[Booking]:
    query = select(Booking).order_by(Booking.date, Booking.id)
    if trip_id is not None:
        query = query.where(Booking.trip_id == trip_id)
    return list(db.scalars(query).all())
