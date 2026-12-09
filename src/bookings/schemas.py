"""Bookings: Pydantic schemas for what the API receives and returns. Owner: Victor Boros."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

# The three kinds of booking we support.
Kind = Literal["flight", "hotel", "activity"]


class BookingCreate(BaseModel):
    trip_id: int
    kind: Kind
    name: str = Field(min_length=1, max_length=200)
    price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    currency: str
    date: date

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("name can't be blank")
        return value.strip()

    @field_validator("price", mode="before")
    @classmethod
    def price_not_float(cls, value: object) -> object:
        # Send the price as a string like "120.50" so it stays exact.
        if isinstance(value, float):
            raise ValueError("price must be a decimal string, not a float")  # noqa: TRY004
        return value

    @field_validator("currency")
    @classmethod
    def currency_code(cls, value: str) -> str:
        code = value.strip().upper()
        if len(code) != 3 or not code.isalpha():
            raise ValueError("currency must be 3 letters")
        return code


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: int
    kind: Kind
    name: str
    price: Decimal
    currency: str
    date: date

    @field_serializer("price")
    def price_as_string(self, value: Decimal) -> str:
        return str(value.quantize(Decimal("0.01")))


class TripTotal(BaseModel):
    trip_id: int
    currency: str
    total: Decimal
    bookings: int

    @field_serializer("total")
    def total_as_string(self, value: Decimal) -> str:
        return str(value.quantize(Decimal("0.01")))
