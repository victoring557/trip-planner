"""Bookings: API endpoints, mounted at /api/bookings/ in main.py. Owner: Victor Boros.

Milestone 2: a POST / that creates an item and a GET / that lists them,
both reading and writing the database.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.bookings.schemas import BookingCreate, BookingOut
from src.bookings.service import create_booking, list_bookings
from src.database import get_db

router = APIRouter()


@router.post("/", response_model=BookingOut, status_code=201)
def post_booking(data: BookingCreate, db: Annotated[Session, Depends(get_db)]):
    return create_booking(db, data)


@router.get("/", response_model=list[BookingOut])
def get_bookings(
    db: Annotated[Session, Depends(get_db)],
    trip_id: int | None = None,
):
    # ?trip_id=1 shows only the bookings of that trip.
    return list_bookings(db, trip_id)
