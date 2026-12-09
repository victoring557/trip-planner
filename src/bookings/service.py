"""Bookings: business logic and the calculated result. Owner: Victor Boros.

Calculated result: total booked per trip.
Money is added up per currency (EUR and USD are never added together).
Amounts are Decimal, so every sum is exact.
"""

from collections.abc import Iterable
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.bookings.models import Booking
from src.bookings.schemas import BookingCreate, TripTotal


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


def get_booking(db: Session, booking_id: int) -> Booking | None:
    return db.get(Booking, booking_id)


def update_booking(db: Session, booking_id: int, data: BookingCreate) -> Booking | None:
    booking = db.get(Booking, booking_id)
    if booking is None:
        return None
    booking.trip_id = data.trip_id
    booking.kind = data.kind
    booking.name = data.name
    booking.price = data.price
    booking.currency = data.currency
    booking.date = data.date
    db.commit()
    db.refresh(booking)
    return booking


def delete_booking(db: Session, booking_id: int) -> bool:
    booking = db.get(Booking, booking_id)
    if booking is None:
        return False
    db.delete(booking)
    db.commit()
    return True


def totals_per_trip(bookings: Iterable[Booking]) -> list[TripTotal]:
    """Add up what each trip has booked, per currency, sorted by trip then currency."""
    sums: dict[tuple[int, str], Decimal] = {}
    counts: dict[tuple[int, str], int] = {}
    for booking in bookings:
        key = (booking.trip_id, booking.currency)
        sums[key] = sums.get(key, Decimal("0.00")) + Decimal(booking.price)
        counts[key] = counts.get(key, 0) + 1
    return [
        TripTotal(
            trip_id=trip_id,
            currency=currency,
            total=sums[(trip_id, currency)],
            bookings=counts[(trip_id, currency)],
        )
        for trip_id, currency in sorted(sums)
    ]


def trip_totals(db: Session, trip_id: int | None = None) -> list[TripTotal]:
    """Total booked per trip, for one trip (or for all bookings)."""
    return totals_per_trip(list_bookings(db, trip_id))
