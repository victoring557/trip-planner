"""Travellers: Pydantic schemas for what the API receives and returns. Owner: Jorge Plaza."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


class TravellerCreate(BaseModel):
    trip_id: int
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("name can't be blank")
        return value.strip()


class TravellerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: int
    name: str


class CostPerPerson(BaseModel):
    trip_id: int
    currency: str
    travellers: int
    total: Decimal
    cost_per_person: Decimal

    @field_serializer("total", "cost_per_person")
    def money_as_string(self, value: Decimal) -> str:
        return str(value.quantize(Decimal("0.01")))
