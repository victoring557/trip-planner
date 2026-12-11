"""Settle-up + currency: Pydantic schemas for what the API receives and returns. Owner: Matt Lassiouve."""

from datetime import date
from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from src.settle_up.currency import RATES_PER_EUR


class SettlementCreate(BaseModel):
    trip_id: int
    from_traveller_id: int
    to_traveller_id: int
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str
    date: date

    @field_validator("amount", mode="before")
    @classmethod
    def amount_not_float(cls, value: object) -> object:
        # A JSON number is a float and can change 19.95. Send a string instead.
        if isinstance(value, float):
            raise ValueError("amount must be a decimal string, not a float")  # noqa: TRY004
        return value

    @field_validator("currency")
    @classmethod
    def currency_code(cls, value: str) -> str:
        code = value.strip().upper()
        if code not in RATES_PER_EUR:
            known = ", ".join(sorted(RATES_PER_EUR))
            raise ValueError(f"unknown currency. Use one of: {known}")
        return code

    @model_validator(mode="after")
    def different_travellers(self) -> "SettlementCreate":
        if self.from_traveller_id == self.to_traveller_id:
            raise ValueError("from_traveller_id and to_traveller_id must be different")
        return self


class SettlementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: int
    from_traveller_id: int
    to_traveller_id: int
    amount: Decimal
    currency: str
    date: date

    @field_serializer("amount")
    def amount_as_string(self, value: Decimal) -> str:
        return str(value.quantize(Decimal("0.01")))


class PaymentOut(BaseModel):
    """One payment that clears part of what is still owed."""

    from_traveller_id: int
    to_traveller_id: int
    amount: Decimal
    currency: str

    @field_serializer("amount")
    def amount_as_string(self, value: Decimal) -> str:
        return str(value.quantize(Decimal("0.01")))
