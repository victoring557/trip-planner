"""Settle-up + currency: API endpoints, mounted at /api/settle_up/. Owner: Matt Lassiouve.

POST   /                         create a settlement
GET    /                         list settlements (?trip_id=1 for one trip)
GET    /who-owes-whom            payments that clear one trip (?trip_id=1&currency=EUR)
GET    /{settlement_id}          read one settlement
PUT    /{settlement_id}          update a settlement (send all fields)
DELETE /{settlement_id}          delete a settlement
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from src.database import get_db
from src.settle_up.currency import UnknownCurrency
from src.settle_up.schemas import PaymentOut, SettlementCreate, SettlementOut
from src.settle_up.service import (
    create_settlement,
    delete_settlement,
    get_settlement,
    list_settlements,
    update_settlement,
    who_owes_whom,
)
from src.travellers.models import Traveller
from src.trips.models import Trip

router = APIRouter()

DbSession = Annotated[Session, Depends(get_db)]

NOT_FOUND = "Settlement not found"
TRIP_NOT_FOUND = "Trip not found"
TRAVELLER_NOT_FOUND = "Traveller not found"


def _check_settlement(data: SettlementCreate, db: Session) -> None:
    """The trip and both travellers must exist."""
    if db.get(Trip, data.trip_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=TRIP_NOT_FOUND)
    for traveller_id in (data.from_traveller_id, data.to_traveller_id):
        if db.get(Traveller, traveller_id) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=TRAVELLER_NOT_FOUND)


@router.post("/", response_model=SettlementOut, status_code=status.HTTP_201_CREATED)
def post_settlement(data: SettlementCreate, db: DbSession):
    _check_settlement(data, db)
    return create_settlement(db, data)


@router.get("/", response_model=list[SettlementOut])
def get_settlements(db: DbSession, trip_id: int | None = None):
    return list_settlements(db, trip_id)


# Declared before /{settlement_id}, so "who-owes-whom" is not read as an id.
@router.get("/who-owes-whom", response_model=list[PaymentOut])
def get_who_owes_whom(db: DbSession, trip_id: int, currency: str = "EUR"):
    try:
        return who_owes_whom(db, trip_id, currency)
    except UnknownCurrency as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


@router.get("/{settlement_id}", response_model=SettlementOut)
def get_one_settlement(settlement_id: int, db: DbSession):
    row = get_settlement(db, settlement_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return row


@router.put("/{settlement_id}", response_model=SettlementOut)
def put_settlement(settlement_id: int, data: SettlementCreate, db: DbSession):
    _check_settlement(data, db)
    row = update_settlement(db, settlement_id, data)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return row


@router.delete("/{settlement_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_settlement(settlement_id: int, db: DbSession) -> Response:
    if not delete_settlement(db, settlement_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
