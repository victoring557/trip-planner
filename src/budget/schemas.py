"""Budget: Pydantic schemas for what the API receives and returns. Owner: Paul George."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator


class BudgetCreate(BaseModel):
    trip_id: int
    category: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    currency: str = "EUR"

    @field_validator("category")
    @classmethod
    def category_not_blank(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("category must not be blank")
        return text

    @field_validator("amount", mode="before")
    @classmethod
    def amount_not_float(cls, value: object) -> object:
        # Send the amount as a string like "120.50" so it stays exact.
        if isinstance(value, float):
            raise ValueError("amount must be a decimal string, not a float")  # noqa: TRY004
        return value

    @field_validator("currency")
    @classmethod
    def currency_code(cls, value: str) -> str:
        code = value.strip().upper()
        if len(code) != 3 or not code.isalpha():
            raise ValueError("currency must be 3 letters")
        return code


class BudgetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: int
    category: str
    amount: Decimal
    currency: str

    @field_serializer("amount")
    def amount_as_string(self, value: Decimal) -> str:
        return str(value.quantize(Decimal("0.01")))


class CategoryLeft(BaseModel):
    """The calculated result for one category, in one currency.

    budget:             the limit set for the category (0.00 if there is none)
    spent_bookings:     the bookings of the trip counted in this category
    spent_shared_costs: the shared costs of the trip counted in this category
    spent:              spent_bookings + spent_shared_costs
    left:               budget - spent. Negative means over budget.
    has_budget:         False when money was spent but no budget was set for it
    """

    category: str
    currency: str
    has_budget: bool
    budget: Decimal
    spent_bookings: Decimal
    spent_shared_costs: Decimal
    spent: Decimal
    left: Decimal

    @field_serializer("budget", "spent_bookings", "spent_shared_costs", "spent", "left")
    def amount_as_string(self, value: Decimal) -> str:
        return str(value.quantize(Decimal("0.01")))
