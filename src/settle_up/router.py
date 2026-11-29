"""Settle-up + currency: API endpoints, mounted at /api/settle_up/ in main.py. Owner: Matt Lassiouve.

Milestone 2: a POST / that creates an item and a GET / that lists them,
both reading and writing the database.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.database import get_db
from src.settle_up.schemas import SettlementCreate, SettlementOut
from src.settle_up.service import create_settlement, list_settlements

router = APIRouter()


@router.post("/", response_model=SettlementOut, status_code=201)
def post_settlement(data: SettlementCreate, db: Annotated[Session, Depends(get_db)]):
    return create_settlement(db, data)


@router.get("/", response_model=list[SettlementOut])
def get_settlements(
    db: Annotated[Session, Depends(get_db)],
    trip_id: int | None = None,
):
    return list_settlements(db, trip_id)
