"""Shared costs: what the API receives and returns. Owner: Diana Rubaga."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ExpenseCreate(BaseModel):
    """What the client sends to create or update an expense.

    split_with lists the travellers who share the expense. Left empty, the
    expense is only for the traveller who paid it.
    """

    trip_id: int = Field(gt=0)
    paid_by_traveller_id: int = Field(gt=0)
    description: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    spent_on: date
    split_with: list[int] = Field(default_factory=list, max_length=100)

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("must not be blank")
        return text

    @field_validator("currency")
    @classmethod
    def currency_is_three_letters(cls, value: str) -> str:
        code = value.upper()
        if not code.isalpha():
            raise ValueError("must be a 3-letter code such as EUR")
        return code

    @field_validator("split_with")
    @classmethod
    def split_ids_are_valid(cls, value: list[int]) -> list[int]:
        if any(traveller_id <= 0 for traveller_id in value):
            raise ValueError("traveller ids must be positive")
        return sorted(set(value))

    @model_validator(mode="after")
    def split_defaults_to_payer(self) -> "ExpenseCreate":
        if not self.split_with:
            self.split_with = [self.paid_by_traveller_id]
        return self


class ExpenseRead(ExpenseCreate):
    """What the API returns: the same fields plus the id."""

    model_config = ConfigDict(from_attributes=True)

    id: int


class PersonTotal(BaseModel):
    """How much one traveller paid, in one currency."""

    paid_by_traveller_id: int
    currency: str
    total: Decimal
    expenses: int


class PersonBalance(BaseModel):
    """The calculated result for one traveller, in one currency.

    paid:    what they paid for the group
    share:   their part of the expenses they were in
    balance: paid - share. Positive: they get money back. Negative: they owe.
    """

    traveller_id: int
    currency: str
    paid: Decimal
    share: Decimal
    balance: Decimal
