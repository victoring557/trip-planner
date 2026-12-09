"""Shared costs: business logic and the calculated results. Owner: Diana Rubaga.

Calculated results:

- Total paid per person: for each traveller, the expenses they paid, added up.
- Balance per person: what they paid minus their share of the expenses they were
  in. Positive means the group owes them money; negative means they owe the group.
  (Who pays whom to settle these balances is the Settle-up module's job.)

An expense is split evenly between the travellers in split_with. Money is split in
whole cents, and any cents left over go one each to the first travellers, so the
shares always add up to the exact amount: 10.00 between 3 is 3.34 + 3.33 + 3.33.
Each currency is calculated separately (euros and dollars are never added up).
Amounts are Decimal, so every sum is exact.
"""

from collections.abc import Iterable
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.shared_costs.models import Expense, ExpenseShare
from src.shared_costs.schemas import ExpenseCreate, PersonBalance, PersonTotal

CENT = Decimal("0.01")


def split_evenly(amount: Decimal, traveller_ids: list[int]) -> dict[int, Decimal]:
    """Split an amount between travellers, in whole cents, adding up exactly."""
    people = sorted(set(traveller_ids))
    cents = int(Decimal(amount).quantize(CENT) * 100)
    base, extra = divmod(cents, len(people))
    return {
        traveller_id: (Decimal(base + (1 if index < extra else 0)) * CENT)
        for index, traveller_id in enumerate(people)
    }


def sharers(expense: Expense) -> list[int]:
    """Who shares the expense. Expenses saved before splitting existed have no
    shares, and count as only for the person who paid."""
    return expense.split_with or [expense.paid_by_traveller_id]


def totals_per_person(expenses: Iterable[Expense]) -> list[PersonTotal]:
    """Add up what each traveller paid, per currency, sorted by traveller then currency."""
    sums: dict[tuple[int, str], Decimal] = {}
    counts: dict[tuple[int, str], int] = {}
    for expense in expenses:
        key = (expense.paid_by_traveller_id, expense.currency)
        sums[key] = sums.get(key, Decimal("0.00")) + Decimal(expense.amount)
        counts[key] = counts.get(key, 0) + 1
    return [
        PersonTotal(
            paid_by_traveller_id=traveller_id,
            currency=currency,
            total=sums[(traveller_id, currency)],
            expenses=counts[(traveller_id, currency)],
        )
        for traveller_id, currency in sorted(sums)
    ]


def balances(expenses: Iterable[Expense]) -> list[PersonBalance]:
    """Paid, share and balance for every traveller in the expenses, per currency."""
    paid: dict[tuple[int, str], Decimal] = {}
    share: dict[tuple[int, str], Decimal] = {}
    zero = Decimal("0.00")
    for expense in expenses:
        payer = (expense.paid_by_traveller_id, expense.currency)
        paid[payer] = paid.get(payer, zero) + Decimal(expense.amount)
        for traveller_id, part in split_evenly(expense.amount, sharers(expense)).items():
            key = (traveller_id, expense.currency)
            share[key] = share.get(key, zero) + part
    return [
        PersonBalance(
            traveller_id=traveller_id,
            currency=currency,
            paid=paid.get((traveller_id, currency), zero),
            share=share.get((traveller_id, currency), zero),
            balance=paid.get((traveller_id, currency), zero)
            - share.get((traveller_id, currency), zero),
        )
        for traveller_id, currency in sorted(paid.keys() | share.keys())
    ]


def create_expense(db: Session, data: ExpenseCreate) -> Expense:
    expense = Expense(**data.model_dump(exclude={"split_with"}))
    expense.shares = [ExpenseShare(traveller_id=t) for t in data.split_with]
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def list_expenses(db: Session, trip_id: int | None = None) -> list[Expense]:
    """All expenses, oldest first, or only those of one trip."""
    query = select(Expense).order_by(Expense.spent_on, Expense.id)
    if trip_id is not None:
        query = query.where(Expense.trip_id == trip_id)
    return list(db.scalars(query))


def get_expense(db: Session, expense_id: int) -> Expense | None:
    return db.get(Expense, expense_id)


def update_expense(db: Session, expense_id: int, data: ExpenseCreate) -> Expense | None:
    """Replace every field of the expense, and who it is split between.
    Returns None if it doesn't exist."""
    expense = db.get(Expense, expense_id)
    if expense is None:
        return None
    for field, value in data.model_dump(exclude={"split_with"}).items():
        setattr(expense, field, value)
    expense.shares = [ExpenseShare(traveller_id=t) for t in data.split_with]
    db.commit()
    db.refresh(expense)
    return expense


def delete_expense(db: Session, expense_id: int) -> bool:
    """Delete the expense and its shares. Returns False if it doesn't exist."""
    expense = db.get(Expense, expense_id)
    if expense is None:
        return False
    db.delete(expense)
    db.commit()
    return True


def trip_totals(db: Session, trip_id: int | None = None) -> list[PersonTotal]:
    """Total paid per person, for one trip (or for all expenses)."""
    return totals_per_person(list_expenses(db, trip_id))


def trip_balances(db: Session, trip_id: int | None = None) -> list[PersonBalance]:
    """Paid, share and balance per person, for one trip (or for all expenses)."""
    return balances(list_expenses(db, trip_id))
