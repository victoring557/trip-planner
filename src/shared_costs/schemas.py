"""Shared costs: what the API receives and returns. Owner: Diana Rubaga."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ExpenseCreate(BaseModel):
    """What the client sends to create an expense."""

    trip_id: int
    paid_by_traveller_id: int
    description: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    spent_on: date


class ExpenseRead(ExpenseCreate):
    """What the API returns: the same fields plus the id."""

    model_config = ConfigDict(from_attributes=True)

    id: int
