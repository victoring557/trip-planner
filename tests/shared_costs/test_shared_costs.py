"""Tests for the Shared costs module. Owner: Diana Rubaga.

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
from src.shared_costs.models import Expense, ExpenseShare
from src.shared_costs.schemas import ExpenseCreate
from src.shared_costs.service import (
    balances,
    create_expense,
    delete_expense,
    get_expense,
    list_expenses,
    split_evenly,
    totals_per_person,
    trip_balances,
    trip_totals,
    update_expense,
)

DINNER = {
    "trip_id": 1,
    "paid_by_traveller_id": 1,
    "description": "Dinner in Lisbon",
    "amount": "84.50",
    "currency": "EUR",
    "spent_on": "2026-07-02",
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


def make_expense(**changes) -> ExpenseCreate:
    return ExpenseCreate(**{**DINNER, **changes})


def expense(
    traveller_id: int,
    amount: str,
    currency: str = "EUR",
    split_with: list[int] | None = None,
) -> Expense:
    """An expense that is not saved, for testing the calculations on their own."""
    row = Expense(
        trip_id=1,
        paid_by_traveller_id=traveller_id,
        description="Test",
        amount=Decimal(amount),
        currency=currency,
        spent_on=date(2026, 7, 1),
    )
    row.shares = [ExpenseShare(traveller_id=t) for t in (split_with or [])]
    return row


# Logic (the calculated result) -------------------------------------------


def test_totals_add_up_per_person():
    totals = totals_per_person(
        [expense(1, "84.50"), expense(2, "20.00"), expense(1, "15.50")],
    )
    assert [(t.paid_by_traveller_id, t.total, t.expenses) for t in totals] == [
        (1, Decimal("100.00"), 2),
        (2, Decimal("20.00"), 1),
    ]


def test_totals_are_exact_with_cents():
    totals = totals_per_person([expense(1, "0.10"), expense(1, "0.20")])
    assert totals[0].total == Decimal("0.30")


def test_totals_keep_currencies_apart():
    totals = totals_per_person([expense(1, "10.00", "EUR"), expense(1, "5.00", "USD")])
    assert [(t.currency, t.total) for t in totals] == [
        ("EUR", Decimal("10.00")),
        ("USD", Decimal("5.00")),
    ]


def test_totals_of_no_expenses_is_empty():
    assert totals_per_person([]) == []


def test_split_evenly_adds_up_to_the_exact_amount():
    assert split_evenly(Decimal("10.00"), [1, 2, 3]) == {
        1: Decimal("3.34"),
        2: Decimal("3.33"),
        3: Decimal("3.33"),
    }
    assert split_evenly(Decimal("84.50"), [2, 1]) == {1: Decimal("42.25"), 2: Decimal("42.25")}
    assert split_evenly(Decimal("0.01"), [1, 2]) == {1: Decimal("0.01"), 2: Decimal("0.00")}


def test_balance_is_paid_minus_share():
    # Diana (1) pays 90.00 for all three; Carlos (2) pays 30.00 for himself and Jorge (3).
    result = balances(
        [expense(1, "90.00", split_with=[1, 2, 3]), expense(2, "30.00", split_with=[2, 3])]
    )
    assert [(b.traveller_id, b.paid, b.share, b.balance) for b in result] == [
        (1, Decimal("90.00"), Decimal("30.00"), Decimal("60.00")),
        (2, Decimal("30.00"), Decimal("45.00"), Decimal("-15.00")),
        (3, Decimal("0.00"), Decimal("45.00"), Decimal("-45.00")),
    ]
    # The balances of a group always cancel out.
    assert sum(b.balance for b in result) == 0


def test_balance_without_split_is_only_for_the_payer():
    result = balances([expense(1, "20.00")])
    assert [(b.traveller_id, b.balance) for b in result] == [(1, Decimal("0.00"))]


def test_balances_keep_currencies_apart():
    result = balances([expense(1, "10.00", "EUR", [1, 2]), expense(2, "8.00", "USD", [1, 2])])
    assert [(b.traveller_id, b.currency, b.balance) for b in result] == [
        (1, "EUR", Decimal("5.00")),
        (1, "USD", Decimal("-4.00")),
        (2, "EUR", Decimal("-5.00")),
        (2, "USD", Decimal("4.00")),
    ]


def test_service_create_get_update_delete(db):
    created = create_expense(db, make_expense())
    assert created.id == 1
    assert get_expense(db, created.id).description == "Dinner in Lisbon"

    assert created.split_with == [1]

    updated = update_expense(db, created.id, make_expense(amount="90.00", split_with=[1, 2]))
    assert updated.amount == Decimal("90.00")
    assert updated.split_with == [1, 2]

    assert delete_expense(db, created.id) is True
    assert get_expense(db, created.id) is None
    assert list_expenses(db) == []


def test_service_missing_expense(db):
    assert get_expense(db, 99) is None
    assert update_expense(db, 99, make_expense()) is None
    assert delete_expense(db, 99) is False


def test_service_totals_for_one_trip_only(db):
    create_expense(db, make_expense(amount="10.00"))
    create_expense(db, make_expense(trip_id=2, amount="99.00"))
    totals = trip_totals(db, trip_id=1)
    assert [(t.paid_by_traveller_id, t.total) for t in totals] == [(1, Decimal("10.00"))]


def test_service_balances_for_one_trip_only(db):
    create_expense(db, make_expense(amount="10.00", split_with=[1, 2]))
    create_expense(db, make_expense(trip_id=2, amount="99.00"))
    result = trip_balances(db, trip_id=1)
    assert [(b.traveller_id, b.balance) for b in result] == [
        (1, Decimal("5.00")),
        (2, Decimal("-5.00")),
    ]


def test_schema_cleans_and_checks_input():
    assert make_expense(currency="eur").currency == "EUR"
    assert make_expense(description="  Taxi  ").description == "Taxi"
    assert make_expense().split_with == [1]
    assert make_expense(split_with=[3, 2, 3]).split_with == [2, 3]
    for bad in [
        {"amount": "0"},
        {"amount": "-5.00"},
        {"amount": "1.234"},
        {"description": "   "},
        {"currency": "E1R"},
        {"currency": "EURO"},
        {"split_with": [0]},
    ]:
        with pytest.raises(ValidationError):
            make_expense(**bad)


# Endpoints ----------------------------------------------------------------


def test_create_expense(client):
    response = client.post("/api/shared_costs/", json=DINNER)
    assert response.status_code == 201
    assert response.json() == {**DINNER, "id": 1, "split_with": [1]}


def test_create_expense_split_between_travellers(client):
    response = client.post("/api/shared_costs/", json={**DINNER, "split_with": [3, 1, 2]})
    assert response.status_code == 201
    assert response.json()["split_with"] == [1, 2, 3]


def test_list_expenses_reads_the_database_and_filters_by_trip(client):
    client.post("/api/shared_costs/", json=DINNER)
    client.post(
        "/api/shared_costs/",
        json={**DINNER, "trip_id": 2, "paid_by_traveller_id": 4, "description": "Taxi"},
    )

    response = client.get("/api/shared_costs/")
    assert response.status_code == 200
    assert [e["description"] for e in response.json()] == ["Dinner in Lisbon", "Taxi"]

    response = client.get("/api/shared_costs/", params={"trip_id": 2})
    assert [e["description"] for e in response.json()] == ["Taxi"]


def test_get_one_expense(client):
    expense_id = client.post("/api/shared_costs/", json=DINNER).json()["id"]
    response = client.get(f"/api/shared_costs/{expense_id}")
    assert response.status_code == 200
    assert response.json()["amount"] == "84.50"
    assert client.get("/api/shared_costs/999").status_code == 404


def test_update_expense(client):
    expense_id = client.post("/api/shared_costs/", json=DINNER).json()["id"]
    response = client.put(
        f"/api/shared_costs/{expense_id}",
        json={
            **DINNER,
            "description": "Dinner and drinks",
            "amount": "92.00",
            "split_with": [1, 2],
        },
    )
    assert response.status_code == 200
    assert response.json()["amount"] == "92.00"
    assert response.json()["split_with"] == [1, 2]
    # The change was saved, not just returned.
    saved = client.get(f"/api/shared_costs/{expense_id}").json()
    assert saved["description"] == "Dinner and drinks"


def test_update_expense_validation_and_missing(client):
    expense_id = client.post("/api/shared_costs/", json=DINNER).json()["id"]
    bad = {**DINNER, "amount": "-1.00"}
    assert client.put(f"/api/shared_costs/{expense_id}", json=bad).status_code == 422
    assert client.put("/api/shared_costs/999", json=DINNER).status_code == 404


def test_delete_expense(client):
    expense_id = client.post("/api/shared_costs/", json=DINNER).json()["id"]
    response = client.delete(f"/api/shared_costs/{expense_id}")
    assert response.status_code == 204
    assert client.get(f"/api/shared_costs/{expense_id}").status_code == 404
    assert client.get("/api/shared_costs/").json() == []
    assert client.delete(f"/api/shared_costs/{expense_id}").status_code == 404


def test_totals_endpoint(client):
    client.post("/api/shared_costs/", json=DINNER)
    client.post("/api/shared_costs/", json={**DINNER, "amount": "15.50"})
    client.post("/api/shared_costs/", json={**DINNER, "paid_by_traveller_id": 2, "amount": "20"})
    client.post(
        "/api/shared_costs/",
        json={**DINNER, "trip_id": 2, "paid_by_traveller_id": 4, "amount": "500.00"},
    )

    response = client.get("/api/shared_costs/totals", params={"trip_id": 1})
    assert response.status_code == 200
    assert response.json() == [
        {"paid_by_traveller_id": 1, "currency": "EUR", "total": "100.00", "expenses": 2},
        {"paid_by_traveller_id": 2, "currency": "EUR", "total": "20.00", "expenses": 1},
    ]


def test_balances_endpoint(client):
    client.post("/api/shared_costs/", json={**DINNER, "amount": "90.00", "split_with": [1, 2, 3]})
    client.post(
        "/api/shared_costs/",
        json={**DINNER, "paid_by_traveller_id": 2, "amount": "30.00", "split_with": [2, 3]},
    )
    client.post(
        "/api/shared_costs/",
        json={**DINNER, "trip_id": 2, "paid_by_traveller_id": 4, "amount": "500.00"},
    )

    response = client.get("/api/shared_costs/balances", params={"trip_id": 1})
    assert response.status_code == 200
    assert response.json() == [
        {
            "traveller_id": 1,
            "currency": "EUR",
            "paid": "90.00",
            "share": "30.00",
            "balance": "60.00",
        },
        {
            "traveller_id": 2,
            "currency": "EUR",
            "paid": "30.00",
            "share": "45.00",
            "balance": "-15.00",
        },
        {
            "traveller_id": 3,
            "currency": "EUR",
            "paid": "0.00",
            "share": "45.00",
            "balance": "-45.00",
        },
    ]


@pytest.mark.parametrize(
    "changes",
    [
        {"amount": "0"},
        {"amount": "12.345"},
        {"description": "  "},
        {"currency": "12A"},
        {"spent_on": "02/07/2026"},
        {"split_with": [-1]},
    ],
)
def test_invalid_expense_is_rejected(client, changes):
    response = client.post("/api/shared_costs/", json={**DINNER, **changes})
    assert response.status_code == 422


def test_missing_trip_or_traveller_is_rejected(client):
    missing_trip = client.post("/api/shared_costs/", json={**DINNER, "trip_id": 999})
    assert missing_trip.status_code == 404
    assert missing_trip.json()["detail"] == "Trip not found"

    missing_person = client.post(
        "/api/shared_costs/",
        json={**DINNER, "paid_by_traveller_id": 999},
    )
    assert missing_person.status_code == 404
    assert missing_person.json()["detail"] == "Traveller not found"

    # Traveller 4 is on trip 2, not on trip 1.
    other_trip = client.post(
        "/api/shared_costs/",
        json={**DINNER, "paid_by_traveller_id": 4},
    )
    assert other_trip.status_code == 400
    assert other_trip.json()["detail"] == "Traveller belongs to a different trip"

    created = client.post("/api/shared_costs/", json=DINNER).json()
    response = client.put(
        f"/api/shared_costs/{created['id']}",
        json={**DINNER, "trip_id": 999},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Trip not found"
    response = client.put(
        f"/api/shared_costs/{created['id']}",
        json={**DINNER, "split_with": [1, 999]},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Traveller not found"
    response = client.put(
        f"/api/shared_costs/{created['id']}",
        json={**DINNER, "split_with": [4]},
    )
    assert response.status_code == 400
    assert (
        client.get(f"/api/shared_costs/{created['id']}").json()["description"] == "Dinner in Lisbon"
    )
