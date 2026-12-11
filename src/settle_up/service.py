"""Settle-up + currency: business logic and the calculated result. Owner: Matt Lassiouve.

Calculated result: who owes whom, in one currency.

Shared costs already has each traveller's balance (paid minus their share).
A positive balance means the group owes them money. A negative balance means
they owe the group. This module turns those balances into a short list of
payments, after subtracting settlements that were already recorded, and after
converting EUR, USD, GBP, CHF and JPY into one currency. Any other currency
is settled on its own, with no conversion.
"""

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.settle_up.currency import CENT, RATES_PER_EUR, convert, normalize_currency
from src.settle_up.models import Settlement
from src.settle_up.schemas import PaymentOut, SettlementCreate
from src.shared_costs.schemas import PersonBalance
from src.shared_costs.service import trip_balances


def create_settlement(db: Session, data: SettlementCreate) -> Settlement:
    row = Settlement(
        trip_id=data.trip_id,
        from_traveller_id=data.from_traveller_id,
        to_traveller_id=data.to_traveller_id,
        amount=data.amount,
        currency=data.currency,
        date=data.date,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_settlements(db: Session, trip_id: int | None = None) -> list[Settlement]:
    query = select(Settlement).order_by(Settlement.id)
    if trip_id is not None:
        query = query.where(Settlement.trip_id == trip_id)
    return list(db.scalars(query).all())


def get_settlement(db: Session, settlement_id: int) -> Settlement | None:
    return db.get(Settlement, settlement_id)


def update_settlement(db: Session, settlement_id: int, data: SettlementCreate) -> Settlement | None:
    """Replace every field. Returns None if the settlement does not exist."""
    row = db.get(Settlement, settlement_id)
    if row is None:
        return None
    row.trip_id = data.trip_id
    row.from_traveller_id = data.from_traveller_id
    row.to_traveller_id = data.to_traveller_id
    row.amount = data.amount
    row.currency = data.currency
    row.date = data.date
    db.commit()
    db.refresh(row)
    return row


def delete_settlement(db: Session, settlement_id: int) -> bool:
    """Delete the settlement. Returns False if it does not exist."""
    row = db.get(Settlement, settlement_id)
    if row is None:
        return False
    db.delete(row)
    db.commit()
    return True


def net_positions(
    balances: list[PersonBalance],
    settlements: list[Settlement],
    currency: str,
) -> dict[int, Decimal]:
    """What each traveller is still owed, in one currency.

    A recorded payment raises the payer's balance and lowers the receiver's,
    because that money has already changed hands.
    """
    target = normalize_currency(currency)
    nets: dict[int, Decimal] = {}

    def add(traveller_id: int, amount: Decimal) -> None:
        nets[traveller_id] = nets.get(traveller_id, Decimal("0.00")) + amount

    for balance in balances:
        add(balance.traveller_id, convert(balance.balance, balance.currency, target))

    for settlement in settlements:
        paid = convert(settlement.amount, settlement.currency, target)
        add(settlement.from_traveller_id, paid)
        add(settlement.to_traveller_id, -paid)

    rounded = {
        traveller_id: amount.quantize(CENT, rounding=ROUND_HALF_UP)
        for traveller_id, amount in nets.items()
    }
    return _absorb_rounding(rounded)


def _absorb_rounding(nets: dict[int, Decimal]) -> dict[int, Decimal]:
    """Make the balances add up to zero again after rounding each one to cents."""
    total = sum(nets.values(), Decimal("0.00"))
    if total == 0 or not nets:
        return nets
    # A cent or two can be left over when each amount is rounded on its own.
    # Take it off the largest balance so the payments still clear the group.
    traveller_id = max(nets, key=lambda tid: (abs(nets[tid]), -tid))
    nets[traveller_id] = (nets[traveller_id] - total).quantize(CENT)
    return nets


def match_payments(nets: dict[int, Decimal], currency: str) -> list[PaymentOut]:
    """Greedy match: the biggest debtor pays the biggest creditor, then the next.

    Amounts are already in cents. People on zero are left out.
    """
    debtors = sorted(
        ([traveller_id, -amount] for traveller_id, amount in nets.items() if amount < 0),
        key=lambda item: (-item[1], item[0]),
    )
    creditors = sorted(
        ([traveller_id, amount] for traveller_id, amount in nets.items() if amount > 0),
        key=lambda item: (-item[1], item[0]),
    )

    payments: list[PaymentOut] = []
    debtor_index = 0
    creditor_index = 0
    while debtor_index < len(debtors) and creditor_index < len(creditors):
        pay = min(debtors[debtor_index][1], creditors[creditor_index][1])
        if pay > 0:
            payments.append(
                PaymentOut(
                    from_traveller_id=debtors[debtor_index][0],
                    to_traveller_id=creditors[creditor_index][0],
                    amount=pay,
                    currency=currency,
                )
            )
        debtors[debtor_index][1] -= pay
        creditors[creditor_index][1] -= pay
        if debtors[debtor_index][1] == 0:
            debtor_index += 1
        if creditors[creditor_index][1] == 0:
            creditor_index += 1
    return payments


def _payments_in_one_currency(balances: list[PersonBalance], currency: str) -> list[PaymentOut]:
    """Who owes whom in one currency, with no conversion."""
    nets: dict[int, Decimal] = {}
    for row in balances:
        nets[row.traveller_id] = nets.get(row.traveller_id, Decimal("0.00")) + row.balance
    rounded = {
        traveller_id: amount.quantize(CENT, rounding=ROUND_HALF_UP)
        for traveller_id, amount in nets.items()
    }
    return match_payments(rounded, currency)


def who_owes_whom(db: Session, trip_id: int, currency: str) -> list[PaymentOut]:
    """Payments that settle one trip.

    EUR, USD, GBP, CHF and JPY are converted into the chosen currency.
    Any other currency is settled on its own, so it does not raise an error.
    """
    target = normalize_currency(currency)
    balances = trip_balances(db, trip_id)
    settlements = list_settlements(db, trip_id)

    known = [row for row in balances if row.currency.strip().upper() in RATES_PER_EUR]
    payments = match_payments(net_positions(known, settlements, target), target)

    others: dict[str, list[PersonBalance]] = {}
    for row in balances:
        code = row.currency.strip().upper()
        if code not in RATES_PER_EUR:
            others.setdefault(code, []).append(row)
    for code in sorted(others):
        payments.extend(_payments_in_one_currency(others[code], code))
    return payments
