"""Tests for the Settle-up module. Owner: Matt Lassiouve.

Logic tests call the service directly; endpoint tests go through the API.
Each test uses its own in-memory SQLite database, so the local
data/trip_planner.db file is never touched.
"""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.database import Base, get_db
from src.main import app
from src.settle_up import models  # noqa: F401  (registers the settlements table)
from src.settle_up.currency import UnknownCurrency, convert
from src.settle_up.models import Settlement
from src.settle_up.schemas import SettlementCreate
from src.settle_up.service import (
    create_settlement,
    delete_settlement,
    get_settlement,
    list_settlements,
    match_payments,
    net_positions,
    update_settlement,
    who_owes_whom,
)
from src.shared_costs import models as shared_cost_models  # noqa: F401
from src.shared_costs.schemas import ExpenseCreate, PersonBalance
from src.shared_costs.service import create_expense

PAID = {
    "trip_id": 1,
    "from_traveller_id": 2,
    "to_traveller_id": 1,
    "amount": "30.00",
    "currency": "EUR",
    "date": "2026-07-03",
}

DINNER = {
    "trip_id": 1,
    "paid_by_traveller_id": 1,
    "description": "Dinner",
    "amount": "90.00",
    "currency": "EUR",
    "spent_on": "2026-07-02",
    "split_with": [1, 2, 3],
}


@pytest.fixture
def engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine):
    session = sessionmaker(autocommit=False, autoflush=False, bind=engine)()
    yield session
    session.close()


@pytest.fixture
def client(engine):
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    # Not used as a context manager, so the app's startup (init_db) does not run.
    test_client = TestClient(app)
    # Trips 1 and 2, travellers 1-3 on trip 1, traveller 4 on trip 2.
    for name, destination in (("Summer in Lisbon", "Lisbon"), ("Porto", "Porto")):
        created = test_client.post(
            "/api/trips/",
            json={
                "name": name,
                "destination": destination,
                "start_date": "2026-07-01",
                "end_date": "2026-07-05",
            },
        )
        assert created.status_code == 201
    for person, trip_id in (("Ana", 1), ("Luis", 1), ("Sam", 1), ("Rita", 2)):
        created = test_client.post(
            "/api/travellers/",
            json={"trip_id": trip_id, "name": person},
        )
        assert created.status_code == 201
    yield test_client
    app.dependency_overrides.clear()


def make_settlement(**changes) -> SettlementCreate:
    return SettlementCreate(**{**PAID, **changes})


def balance(traveller_id: int, amount: str, currency: str = "EUR") -> PersonBalance:
    value = Decimal(amount)
    return PersonBalance(
        traveller_id=traveller_id,
        currency=currency,
        paid=value if value > 0 else Decimal("0.00"),
        share=Decimal("0.00") if value > 0 else -value,
        balance=value,
    )


def settlement(
    from_id: int,
    to_id: int,
    amount: str,
    currency: str = "EUR",
) -> Settlement:
    """A settlement that is not saved, for testing the calculation on its own."""
    return Settlement(
        trip_id=1,
        from_traveller_id=from_id,
        to_traveller_id=to_id,
        amount=Decimal(amount),
        currency=currency,
        date=date(2026, 7, 3),
    )


def payment_rows(payments) -> list[tuple]:
    return [
        (payment.from_traveller_id, payment.to_traveller_id, payment.amount, payment.currency)
        for payment in payments
    ]


# Currency -----------------------------------------------------------------


def test_convert_same_currency_only_rounds():
    assert convert(Decimal("10.00"), "EUR", "eur") == Decimal("10.00")
    # 1.005 is exactly halfway. Half up goes to 1.01, not back to 1.00.
    assert convert(Decimal("1.005"), "EUR", "EUR") == Decimal("1.01")


def test_convert_uses_the_fixed_rates():
    # 1 EUR = 1.10 USD, so 11.00 USD is 10.00 EUR and 10.00 EUR is 11.00 USD.
    assert convert(Decimal("11.00"), "USD", "EUR") == Decimal("10.00")
    assert convert(Decimal("10.00"), "EUR", "USD") == Decimal("11.00")
    # 1 EUR = 0.85 GBP, so 10.00 GBP is 11.7647... EUR, rounded to 11.76.
    assert convert(Decimal("10.00"), "GBP", "EUR") == Decimal("11.76")
    # 160 JPY = 1 EUR.
    assert convert(Decimal(1600), "JPY", "EUR") == Decimal("10.00")
    # Through euros: 11.00 USD is 10.00 EUR, which is 8.50 GBP.
    assert convert(Decimal("11.00"), "USD", "GBP") == Decimal("8.50")


def test_convert_rejects_an_unknown_currency():
    with pytest.raises(UnknownCurrency) as error:
        convert(Decimal("10.00"), "CAD", "EUR")
    assert error.value.code == "CAD"
    assert "CAD" in str(error.value)


# Who owes whom ------------------------------------------------------------


def test_one_creditor_is_paid_by_each_debtor():
    # Traveller 1 is owed 60. Travellers 2 and 3 owe 15 and 45.
    nets = net_positions(
        [balance(1, "60.00"), balance(2, "-15.00"), balance(3, "-45.00")],
        [],
        "EUR",
    )
    assert payment_rows(match_payments(nets, "EUR")) == [
        (3, 1, Decimal("45.00"), "EUR"),
        (2, 1, Decimal("15.00"), "EUR"),
    ]


def test_greedy_match_splits_one_debt_across_two_creditors():
    # 4 owes 60. 1 is owed 50 and 2 is owed 10, so 4 pays both.
    nets = net_positions(
        [
            balance(1, "50.00"),
            balance(2, "10.00"),
            balance(4, "-60.00"),
        ],
        [],
        "EUR",
    )
    assert payment_rows(match_payments(nets, "EUR")) == [
        (4, 1, Decimal("50.00"), "EUR"),
        (4, 2, Decimal("10.00"), "EUR"),
    ]


def test_recorded_settlement_is_subtracted():
    # 2 and 3 each owe 1 30. 2 has already paid 1, so only 3 is left.
    nets = net_positions(
        [balance(1, "60.00"), balance(2, "-30.00"), balance(3, "-30.00")],
        [settlement(2, 1, "30.00")],
        "EUR",
    )
    assert payment_rows(match_payments(nets, "EUR")) == [
        (3, 1, Decimal("30.00"), "EUR"),
    ]


def test_fully_settled_trip_has_no_payments():
    nets = net_positions(
        [balance(1, "30.00"), balance(2, "-30.00")],
        [settlement(2, 1, "30.00")],
        "EUR",
    )
    assert match_payments(nets, "EUR") == []


def test_balances_in_different_currencies_become_one():
    # 11.00 USD is 10.00 EUR at the fixed rate, on top of 10.00 EUR.
    nets = net_positions(
        [
            balance(1, "10.00", "EUR"),
            balance(2, "-10.00", "EUR"),
            balance(1, "11.00", "USD"),
            balance(2, "-11.00", "USD"),
        ],
        [],
        "EUR",
    )
    assert payment_rows(match_payments(nets, "EUR")) == [
        (2, 1, Decimal("20.00"), "EUR"),
    ]


def test_settlement_in_another_currency_is_converted_too():
    # 2 owes 1 10.00 EUR and has already paid 11.00 USD, which is 10.00 EUR.
    nets = net_positions(
        [balance(1, "10.00", "EUR"), balance(2, "-10.00", "EUR")],
        [settlement(2, 1, "11.00", "USD")],
        "EUR",
    )
    assert match_payments(nets, "EUR") == []


def test_rounding_leftover_cents_still_clear():
    # 10, 3.33 and 6.67 GBP do not convert to cents that add up.
    # 10/0.85 = 11.76, 3.33/0.85 = 3.92, 6.67/0.85 = 7.85, and 3.92+7.85 = 11.77.
    nets = net_positions(
        [
            balance(1, "10.00", "GBP"),
            balance(2, "-3.33", "GBP"),
            balance(3, "-6.67", "GBP"),
        ],
        [],
        "EUR",
    )
    payments = match_payments(nets, "EUR")
    assert sum(payment.amount for payment in payments) == Decimal("11.77")
    assert sum(nets.values()) == 0


def test_no_balances_and_no_settlements_is_empty():
    assert net_positions([], [], "EUR") == {}
    assert match_payments({}, "EUR") == []


def test_who_owes_whom_reads_shared_cost_balances(db):
    create_expense(db, ExpenseCreate(**DINNER))
    payments = who_owes_whom(db, trip_id=1, currency="EUR")
    # 90.00 split three ways is 30 each. 2 and 3 both owe 1.
    assert payment_rows(payments) == [
        (2, 1, Decimal("30.00"), "EUR"),
        (3, 1, Decimal("30.00"), "EUR"),
    ]

    create_settlement(db, make_settlement())
    payments = who_owes_whom(db, trip_id=1, currency="EUR")
    assert payment_rows(payments) == [(3, 1, Decimal("30.00"), "EUR")]


def test_who_owes_whom_ignores_other_trips(db):
    create_expense(db, ExpenseCreate(**DINNER))
    create_expense(db, ExpenseCreate(**{**DINNER, "trip_id": 2, "amount": "500.00"}))
    create_settlement(db, make_settlement(trip_id=2, amount="10.00"))
    payments = who_owes_whom(db, trip_id=1, currency="EUR")
    assert payment_rows(payments) == [
        (2, 1, Decimal("30.00"), "EUR"),
        (3, 1, Decimal("30.00"), "EUR"),
    ]


def test_who_owes_whom_rejects_unknown_currency(db):
    with pytest.raises(UnknownCurrency):
        who_owes_whom(db, trip_id=1, currency="xyz")


# Settlements CRUD ---------------------------------------------------------


def test_service_create_get_update_delete(db):
    created = create_settlement(db, make_settlement())
    assert created.id == 1
    assert get_settlement(db, created.id).amount == Decimal("30.00")

    updated = update_settlement(db, created.id, make_settlement(amount="12.50", currency="USD"))
    assert updated.amount == Decimal("12.50")
    assert updated.currency == "USD"

    assert delete_settlement(db, created.id) is True
    assert get_settlement(db, created.id) is None
    assert list_settlements(db) == []


def test_service_missing_settlement(db):
    assert get_settlement(db, 99) is None
    assert update_settlement(db, 99, make_settlement()) is None
    assert delete_settlement(db, 99) is False


def test_schema_rejects_bad_settlement():
    assert make_settlement(currency="usd").currency == "USD"
    for bad in [
        {"amount": "0"},
        {"amount": "-5.00"},
        {"amount": "1.234"},
        {"amount": 19.95},
        {"currency": "CAD"},
        {"currency": "EURO"},
        {"from_traveller_id": 2, "to_traveller_id": 2},
    ]:
        with pytest.raises(ValidationError):
            make_settlement(**bad)


# Endpoints ----------------------------------------------------------------


def test_create_settlement(client):
    response = client.post("/api/settle_up/", json=PAID)
    assert response.status_code == 201
    assert response.json() == {**PAID, "id": 1}


def test_list_settlements_reads_the_database_and_filters_by_trip(client):
    client.post("/api/settle_up/", json=PAID)
    client.post("/api/settle_up/", json={**PAID, "trip_id": 2, "amount": "10.00"})

    response = client.get("/api/settle_up/")
    assert response.status_code == 200
    assert [row["amount"] for row in response.json()] == ["30.00", "10.00"]

    response = client.get("/api/settle_up/", params={"trip_id": 2})
    assert [row["amount"] for row in response.json()] == ["10.00"]


def test_get_one_settlement(client):
    settlement_id = client.post("/api/settle_up/", json=PAID).json()["id"]

    response = client.get(f"/api/settle_up/{settlement_id}")
    assert response.status_code == 200
    assert response.json()["amount"] == "30.00"

    missing = client.get("/api/settle_up/999")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Settlement not found"


def test_update_settlement(client):
    settlement_id = client.post("/api/settle_up/", json=PAID).json()["id"]

    response = client.put(
        f"/api/settle_up/{settlement_id}",
        json={**PAID, "amount": "12.50", "currency": "USD"},
    )
    assert response.status_code == 200
    assert response.json()["amount"] == "12.50"
    assert response.json()["currency"] == "USD"

    # The change was saved, not just returned.
    saved = client.get(f"/api/settle_up/{settlement_id}").json()
    assert saved["amount"] == "12.50"


def test_update_settlement_validation_and_missing(client):
    settlement_id = client.post("/api/settle_up/", json=PAID).json()["id"]

    bad = {**PAID, "amount": "-1.00"}
    assert client.put(f"/api/settle_up/{settlement_id}", json=bad).status_code == 422
    missing = client.put("/api/settle_up/999", json=PAID)
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Settlement not found"


def test_delete_settlement(client):
    settlement_id = client.post("/api/settle_up/", json=PAID).json()["id"]

    response = client.delete(f"/api/settle_up/{settlement_id}")
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/api/settle_up/{settlement_id}").status_code == 404
    assert client.get("/api/settle_up/").json() == []

    missing = client.delete(f"/api/settle_up/{settlement_id}")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Settlement not found"


def test_who_owes_whom_endpoint(client):
    client.post("/api/shared_costs/", json=DINNER)
    client.post(
        "/api/shared_costs/",
        json={
            **DINNER,
            "trip_id": 2,
            "amount": "500.00",
            "paid_by_traveller_id": 4,
            "split_with": [4],
        },
    )

    response = client.get(
        "/api/settle_up/who-owes-whom",
        params={"trip_id": 1, "currency": "EUR"},
    )
    assert response.status_code == 200
    assert response.json() == [
        {
            "from_traveller_id": 2,
            "to_traveller_id": 1,
            "amount": "30.00",
            "currency": "EUR",
        },
        {
            "from_traveller_id": 3,
            "to_traveller_id": 1,
            "amount": "30.00",
            "currency": "EUR",
        },
    ]

    client.post("/api/settle_up/", json=PAID)
    response = client.get("/api/settle_up/who-owes-whom", params={"trip_id": 1})
    assert response.json() == [
        {
            "from_traveller_id": 3,
            "to_traveller_id": 1,
            "amount": "30.00",
            "currency": "EUR",
        },
    ]


def test_who_owes_whom_converts_to_the_target_currency(client):
    client.post(
        "/api/shared_costs/",
        json={**DINNER, "amount": "11.00", "currency": "USD", "split_with": [1, 2]},
    )
    response = client.get(
        "/api/settle_up/who-owes-whom",
        params={"trip_id": 1, "currency": "eur"},
    )
    assert response.status_code == 200
    # 11.00 USD split in two is 5.50 each, and 5.50 USD is 5.00 EUR.
    assert response.json() == [
        {
            "from_traveller_id": 2,
            "to_traveller_id": 1,
            "amount": "5.00",
            "currency": "EUR",
        },
    ]


def test_who_owes_whom_unknown_currency_is_422(client):
    response = client.get(
        "/api/settle_up/who-owes-whom",
        params={"trip_id": 1, "currency": "XYZ"},
    )
    assert response.status_code == 422
    assert "XYZ" in response.json()["detail"]


def test_who_owes_whom_handles_other_currencies(client):
    # 11.00 USD split in two is 5.50, which is 5.00 EUR. CAD has no rate, so it
    # stays in CAD instead of turning the whole request into an error.
    client.post(
        "/api/shared_costs/",
        json={**DINNER, "amount": "11.00", "currency": "USD", "split_with": [1, 2]},
    )
    client.post(
        "/api/shared_costs/",
        json={**DINNER, "amount": "10.00", "currency": "CAD", "split_with": [1, 2]},
    )
    response = client.get(
        "/api/settle_up/who-owes-whom",
        params={"trip_id": 1, "currency": "EUR"},
    )
    assert response.status_code == 200
    assert response.json() == [
        {
            "from_traveller_id": 2,
            "to_traveller_id": 1,
            "amount": "5.00",
            "currency": "EUR",
        },
        {
            "from_traveller_id": 2,
            "to_traveller_id": 1,
            "amount": "5.00",
            "currency": "CAD",
        },
    ]


def test_who_owes_whom_needs_a_trip(client):
    response = client.get("/api/settle_up/who-owes-whom")
    assert response.status_code == 422


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": "0"},
        {"amount": "12.345"},
        {"amount": 19.95},
        {"currency": "CAD"},
        {"currency": "12A"},
        {"date": "03/07/2026"},
        {"from_traveller_id": 1, "to_traveller_id": 1},
    ],
)
def test_invalid_settlement_is_rejected(client, changes):
    response = client.post("/api/settle_up/", json={**PAID, **changes})
    assert response.status_code == 422


def test_missing_trip_or_traveller_is_not_found(client):
    missing_trip = client.post("/api/settle_up/", json={**PAID, "trip_id": 999})
    assert missing_trip.status_code == 404
    assert missing_trip.json()["detail"] == "Trip not found"

    missing_person = client.post("/api/settle_up/", json={**PAID, "from_traveller_id": 999})
    assert missing_person.status_code == 404
    assert missing_person.json()["detail"] == "Traveller not found"

    created = client.post("/api/settle_up/", json=PAID).json()
    response = client.put(
        f"/api/settle_up/{created['id']}",
        json={**PAID, "to_traveller_id": 999},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Traveller not found"
    response = client.put(
        f"/api/settle_up/{created['id']}",
        json={**PAID, "trip_id": 999},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Trip not found"
    # The settlement was not changed.
    assert client.get(f"/api/settle_up/{created['id']}").json()["trip_id"] == 1
