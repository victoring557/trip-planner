"""Trips: API endpoints, mounted at /api/trips/ in main.py. Owner: Carlos Parra.

Milestone 2: a POST / that creates an item and a GET / that lists them,
both reading and writing the database.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.database import get_db
from src.trips.schemas import TripCreate, TripOut
from src.trips.service import create_trip, list_trips

router = APIRouter()


@router.post("/", response_model=TripOut, status_code=201)
def post_trip(data: TripCreate, db: Annotated[Session, Depends(get_db)]):
    return create_trip(db, data)


@router.get("/", response_model=list[TripOut])
def get_trips(db: Annotated[Session, Depends(get_db)]):
    return list_trips(db)
