"""Trips: API endpoints, mounted at /api/trips/ in main.py. Owner: Carlos Parra.

POST /             create a trip
GET  /             list all trips
GET  /{trip_id}    read one trip
PUT  /{trip_id}    update a trip (send all fields)
DELETE /{trip_id}  delete a trip (409 if other data still points to it)
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from src.database import get_db
from src.trips.schemas import TripCreate, TripOut
from src.trips.service import (
    TripInUseError,
    create_trip,
    delete_trip,
    get_trip,
    list_trips,
    update_trip,
)

router = APIRouter()

DbSession = Annotated[Session, Depends(get_db)]
NOT_FOUND = "Trip not found"


@router.post("/", response_model=TripOut, status_code=201)
def post_trip(data: TripCreate, db: DbSession):
    return create_trip(db, data)


@router.get("/", response_model=list[TripOut])
def get_trips(db: DbSession):
    return list_trips(db)


@router.get("/{trip_id}", response_model=TripOut)
def get_one_trip(trip_id: int, db: DbSession):
    trip = get_trip(db, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return trip


@router.put("/{trip_id}", response_model=TripOut)
def put_trip(trip_id: int, data: TripCreate, db: DbSession):
    trip = update_trip(db, trip_id, data)
    if trip is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return trip


@router.delete("/{trip_id}", status_code=204)
def remove_trip(trip_id: int, db: DbSession) -> Response:
    try:
        deleted = delete_trip(db, trip_id)
    except TripInUseError:
        raise HTTPException(
            status_code=409,
            detail="This trip still has travellers or other data. Remove them first.",
        ) from None
    if not deleted:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return Response(status_code=204)
