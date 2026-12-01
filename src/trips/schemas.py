"""Trips: Pydantic schemas for what the API receives and returns. Owner: Carlos Parra."""

from datetime import date

from pydantic import BaseModel, Field, field_validator, model_validator


class TripCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    destination: str = Field(min_length=1, max_length=100)
    start_date: date
    end_date: date

    @field_validator("name", "destination")
    @classmethod
    def not_blank(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be blank")
        return text

    @model_validator(mode="after")
    def end_not_before_start(self) -> "TripCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class TripOut(BaseModel):
    id: int
    name: str
    destination: str
    start_date: date
    end_date: date
    length_days: int
