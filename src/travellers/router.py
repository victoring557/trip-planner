"""Travellers: API endpoints, mounted at /api/travellers/ in main.py. Owner: Jorge Plaza.

Milestone 2: a POST / that creates an item and a GET / that lists them,
both reading and writing the database.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.database import get_db
from src.travellers.schemas import TravellerCreate, TravellerOut
from src.travellers.service import create_traveller, list_travellers

router = APIRouter()


@router.post("/", response_model=TravellerOut, status_code=201)
def post_traveller(data: TravellerCreate, db: Annotated[Session, Depends(get_db)]):
    return create_traveller(db, data)


@router.get("/", response_model=list[TravellerOut])
def get_travellers(
    db: Annotated[Session, Depends(get_db)],
    trip_id: int | None = None,
):
    # ?trip_id=1 shows only the travellers of that trip.
    return list_travellers(db, trip_id)
