"""Budget: business logic and the calculated result. Owner: Paul George.

Calculated result: amount left per category.

    amount left = budget for the category - what the trip has already spent in it

What counts as "spent" comes from two other modules, which are only read here
(their models are imported, nothing of theirs is changed):

- Bookings: each booking has a kind (flight, hotel or activity) and a price. The
  kind is the booking's category, because bookings have no field called category.
  A booking counts toward the budget category with the same name, ignoring upper
  and lower case and a plural s ("Hotels" matches hotel). These alternative names
  are also accepted, see BOOKING_ALIASES: flight -> transport, travel;
  hotel -> lodging, accommodation. A booking is only counted once. The exact name
  wins, then the alternatives in the order they are listed.
- Shared costs: an expense has a description but no category. ASSUMPTION: all
  shared costs count toward one budget category called "Shared costs"
  (SHARED_COSTS_CATEGORY). If the trip has no budget with that name, they show up
  as their own row without a budget, so nothing is hidden.

Each currency is calculated on its own (euros and dollars are never added up).
Converting between currencies is the Settle-up and currency module's job. So a
booking in USD never reduces a budget in EUR. It shows as its own USD row.
Spending with no budget in its category and currency gets a row with a budget of
0.00 and has_budget False, so the amount left is negative.
Amounts are Decimal, so every sum is exact.
"""

from collections.abc import Iterable
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.bookings.models import Booking
from src.budget.models import Budget
from src.budget.schemas import BudgetCreate, CategoryLeft
from src.shared_costs.models import Expense

ZERO = Decimal("0.00")

# Bookings have no category field, so the kind is used as the category.
# Other budget names a booking kind can fall into, when the budget has no category
# with the kind's own name.
BOOKING_ALIASES: dict[str, tuple[str, ...]] = {
    "flight": ("transport", "transportation", "travel"),
    "hotel": ("lodging", "accommodation"),
    "activity": (),
}

# Shared costs have no category field, so they all count toward this one.
SHARED_COSTS_CATEGORY = "Shared costs"


def create_budget(db: Session, data: BudgetCreate) -> Budget:
    budget = Budget(**data.model_dump())
    db.add(budget)
    db.commit()
    db.refresh(budget)
    return budget


def list_budgets(db: Session, trip_id: int | None = None) -> list[Budget]:
    query = select(Budget).order_by(Budget.trip_id, Budget.category, Budget.id)
    if trip_id is not None:
        query = query.where(Budget.trip_id == trip_id)
    return list(db.scalars(query).all())


def get_budget(db: Session, budget_id: int) -> Budget | None:
    return db.get(Budget, budget_id)


def update_budget(db: Session, budget_id: int, data: BudgetCreate) -> Budget | None:
    """Replace every field of the budget. Returns None if it doesn't exist."""
    budget = db.get(Budget, budget_id)
    if budget is None:
        return None
    for field, value in data.model_dump().items():
        setattr(budget, field, value)
    db.commit()
    db.refresh(budget)
    return budget


def delete_budget(db: Session, budget_id: int) -> bool:
    """Delete the budget. Returns False if it doesn't exist."""
    budget = db.get(Budget, budget_id)
    if budget is None:
        return False
    db.delete(budget)
    db.commit()
    return True


# Amount left per category ----------------------------------------------------


def category_key(name: str) -> str:
    """The name used to compare categories: lower case, one space between words,
    "shared_costs" and "Shared-costs" read as "shared costs", no plural s."""
    words = name.replace("_", " ").replace("-", " ").lower().split()
    text = " ".join(words)
    if text.endswith("ies"):  # activities -> activity
        return text[:-3] + "y"
    if text.endswith("s") and not text.endswith("ss"):
        return text[:-1]
    return text


def booking_category(kind: str, budget_keys: Iterable[str]) -> str | None:
    """The key of the budget category a booking kind counts toward, or None.
    The kind's own name wins, then the alternative names in order."""
    keys = set(budget_keys)
    for name in (kind, *BOOKING_ALIASES.get(kind, ())):
        if category_key(name) in keys:
            return category_key(name)
    return None


def amount_left(
    budgets: Iterable[Budget],
    bookings: Iterable[Booking],
    expenses: Iterable[Expense],
) -> list[CategoryLeft]:
    """Budget, spent and amount left for each category and currency.

    Rows are sorted by category and then currency. A category with spending but
    no budget in that currency gets a row too, with a budget of 0.00.
    """
    # (category key, currency) -> [shown name, budget, from bookings, from shared costs]
    rows: dict[tuple[str, str], list] = {}

    def row(key: str, currency: str, shown: str) -> list:
        return rows.setdefault((key, currency), [shown, ZERO, ZERO, ZERO])

    budgeted: dict[str, set[str]] = {}  # currency -> keys of the budgeted categories
    for budget in budgets:
        key = category_key(budget.category)
        budgeted.setdefault(budget.currency, set()).add(key)
        entry = row(key, budget.currency, budget.category)
        entry[1] += Decimal(budget.amount)

    for booking in bookings:
        key = booking_category(booking.kind, budgeted.get(booking.currency, ()))
        if key is None:  # no budget for it: shown under the kind of booking
            key = category_key(booking.kind)
        entry = row(key, booking.currency, booking.kind.capitalize())
        entry[2] += Decimal(booking.price)

    for expense in expenses:
        key = category_key(SHARED_COSTS_CATEGORY)
        entry = row(key, expense.currency, SHARED_COSTS_CATEGORY)
        entry[3] += Decimal(expense.amount)

    result = []
    for (key, currency), (shown, limit, booked, shared) in sorted(rows.items()):
        spent = booked + shared
        result.append(
            CategoryLeft(
                category=shown,
                currency=currency,
                has_budget=key in budgeted.get(currency, ()),
                budget=limit,
                spent_bookings=booked,
                spent_shared_costs=shared,
                spent=spent,
                left=limit - spent,
            )
        )
    return result


def trip_amount_left(db: Session, trip_id: int) -> list[CategoryLeft]:
    """Amount left per category for one trip, using the trip's budgets, bookings
    and shared costs."""
    # Oldest budget first, so a category is shown with the name it was first given.
    # .all() reads each result completely before the next query: Azure SQL (pymssql)
    # can't keep several open results on one connection and mixes their rows up.
    budgets = db.scalars(select(Budget).where(Budget.trip_id == trip_id).order_by(Budget.id)).all()
    bookings = db.scalars(
        select(Booking).where(Booking.trip_id == trip_id).order_by(Booking.id)
    ).all()
    expenses = db.scalars(
        select(Expense).where(Expense.trip_id == trip_id).order_by(Expense.id)
    ).all()
    return amount_left(budgets, bookings, expenses)
