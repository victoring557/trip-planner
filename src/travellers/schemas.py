"""Travellers: Pydantic schemas for what the API receives and returns. Owner: Jorge Plaza."""

from pydantic import BaseModel, ConfigDict, Field, field_validator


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
