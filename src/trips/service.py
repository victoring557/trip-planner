"""Trips: business logic and the calculated result. Owner: Carlos Parra.

Calculated result: trip length in days.
Both the first and the last day count, so a trip from 1 to 3 July is 3 days
and a trip that starts and ends on the same day is 1 day.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.trips.models import Trip
from src.trips.schemas import TripCreate, TripOut


def trip_length_days(start_date: date, end_date: date) -> int:
    return (end_date - start_date).days + 1


def to_out(trip: Trip) -> TripOut:
    return TripOut(
        id=trip.id,
        name=trip.name,
        destination=trip.destination,
        start_date=trip.start_date,
        end_date=trip.end_date,
        length_days=trip_length_days(trip.start_date, trip.end_date),
    )


def create_trip(db: Session, data: TripCreate) -> TripOut:
    row = Trip(
        name=data.name,
        destination=data.destination,
        start_date=data.start_date,
        end_date=data.end_date,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return to_out(row)


def list_trips(db: Session) -> list[TripOut]:
    query = select(Trip).order_by(Trip.start_date, Trip.id)
    return [to_out(trip) for trip in db.scalars(query).all()]
