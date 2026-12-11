"""Bookings: API endpoints, mounted at /api/bookings/ in main.py. Owner: Victor Boros.

POST   /                create a booking
GET    /                list all bookings (?trip_id=1 for one trip)
GET    /totals          total booked per trip (?trip_id=1 for one trip)
GET    /{booking_id}    read one booking
PUT    /{booking_id}    update a booking (send all fields)
DELETE /{booking_id}    delete a booking
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from src.bookings.schemas import BookingCreate, BookingOut, TripTotal
from src.bookings.service import (
    create_booking,
    delete_booking,
    get_booking,
    list_bookings,
    trip_totals,
    update_booking,
)
from src.database import get_db
from src.trips.models import Trip

router = APIRouter()

DbSession = Annotated[Session, Depends(get_db)]
NOT_FOUND = "Booking not found"
TRIP_NOT_FOUND = "Trip not found"


@router.post("/", response_model=BookingOut, status_code=201)
def post_booking(data: BookingCreate, db: DbSession):
    if db.get(Trip, data.trip_id) is None:
        raise HTTPException(status_code=404, detail=TRIP_NOT_FOUND)
    return create_booking(db, data)


@router.get("/", response_model=list[BookingOut])
def get_bookings(db: DbSession, trip_id: int | None = None):
    return list_bookings(db, trip_id)


@router.get("/totals", response_model=list[TripTotal])
def get_totals(db: DbSession, trip_id: int | None = None):
    return trip_totals(db, trip_id)


@router.get("/{booking_id}", response_model=BookingOut)
def get_one_booking(booking_id: int, db: DbSession):
    booking = get_booking(db, booking_id)
    if booking is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return booking


@router.put("/{booking_id}", response_model=BookingOut)
def put_booking(booking_id: int, data: BookingCreate, db: DbSession):
    if db.get(Trip, data.trip_id) is None:
        raise HTTPException(status_code=404, detail=TRIP_NOT_FOUND)
    booking = update_booking(db, booking_id, data)
    if booking is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return booking


@router.delete("/{booking_id}", status_code=204)
def remove_booking(booking_id: int, db: DbSession) -> Response:
    if not delete_booking(db, booking_id):
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return Response(status_code=204)
