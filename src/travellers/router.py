"""Travellers: API endpoints, mounted at /api/travellers/ in main.py. Owner: Jorge Plaza.

POST   /                     create a traveller
GET    /                     list travellers (?trip_id=1 for one trip)
GET    /cost-per-person      cost per person (?trip_id=1 for one trip)
GET    /{traveller_id}       read one traveller
PUT    /{traveller_id}       update a traveller (send all fields)
DELETE /{traveller_id}       delete a traveller
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database import get_db
from src.settle_up.models import Settlement
from src.shared_costs.models import Expense, ExpenseShare
from src.travellers.schemas import CostPerPerson, TravellerCreate, TravellerOut
from src.travellers.service import (
    cost_per_person,
    create_traveller,
    delete_traveller,
    get_traveller,
    list_travellers,
    update_traveller,
)
from src.trips.models import Trip

router = APIRouter()

DbSession = Annotated[Session, Depends(get_db)]
NOT_FOUND = "Traveller not found"
TRIP_NOT_FOUND = "Trip not found"
IN_USE = "This traveller is still used by a shared cost or a settlement. Remove those first."


def _traveller_is_referenced(db: Session, traveller_id: int) -> bool:
    """True when a shared cost or a settlement still points at this traveller."""
    checks = (
        select(Expense.id).where(Expense.paid_by_traveller_id == traveller_id),
        select(ExpenseShare.id).where(ExpenseShare.traveller_id == traveller_id),
        select(Settlement.id).where(Settlement.from_traveller_id == traveller_id),
        select(Settlement.id).where(Settlement.to_traveller_id == traveller_id),
    )
    return any(db.scalars(query.limit(1)).first() is not None for query in checks)


@router.post("/", response_model=TravellerOut, status_code=201)
def post_traveller(data: TravellerCreate, db: DbSession):
    if db.get(Trip, data.trip_id) is None:
        raise HTTPException(status_code=404, detail=TRIP_NOT_FOUND)
    return create_traveller(db, data)


@router.get("/", response_model=list[TravellerOut])
def get_travellers(db: DbSession, trip_id: int | None = None):
    return list_travellers(db, trip_id)


@router.get("/cost-per-person", response_model=list[CostPerPerson])
def get_cost_per_person(db: DbSession, trip_id: int | None = None):
    return cost_per_person(db, trip_id)


@router.get("/{traveller_id}", response_model=TravellerOut)
def get_one_traveller(traveller_id: int, db: DbSession):
    traveller = get_traveller(db, traveller_id)
    if traveller is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return traveller


@router.put("/{traveller_id}", response_model=TravellerOut)
def put_traveller(traveller_id: int, data: TravellerCreate, db: DbSession):
    if db.get(Trip, data.trip_id) is None:
        raise HTTPException(status_code=404, detail=TRIP_NOT_FOUND)
    traveller = update_traveller(db, traveller_id, data)
    if traveller is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return traveller


@router.delete("/{traveller_id}", status_code=204)
def remove_traveller(traveller_id: int, db: DbSession) -> Response:
    if get_traveller(db, traveller_id) is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if _traveller_is_referenced(db, traveller_id):
        raise HTTPException(status_code=409, detail=IN_USE)
    delete_traveller(db, traveller_id)
    return Response(status_code=204)
