"""Tests for the Budget module. Owner: Paul George.

Endpoint tests go through the API, logic tests call the service directly.
Each test gets a fresh in-memory SQLite database, so the real
data/trip_planner.db file is never touched.
"""

from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.bookings.models import Booking
from src.budget import models  # noqa: F401  (registers the budgets table on Base)
from src.budget.models import Budget
from src.budget.service import amount_left, category_key
from src.database import Base, get_db
from src.main import app
from src.shared_costs.models import Expense


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # Not used as a context manager, so init_db doesn't run on startup.
    test_client = TestClient(app)
    test_client.session = TestingSession  # to add bookings and shared costs directly
    # Create and update need a real trip. Two trips cover trip_id 1 and 2.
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
    yield test_client
    app.dependency_overrides.clear()


def budget(**changes):
    data = {
        "trip_id": 1,
        "category": "food",
        "amount": "250.00",
        "currency": "eur",
    }
    data.update(changes)
    return data


def test_create_budget(client):
    response = client.post("/api/budget/", json=budget(category="  food  "))
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == 1
    assert body["trip_id"] == 1
    assert body["category"] == "food"
    assert body["amount"] == "250.00"
    assert body["currency"] == "EUR"


def test_list_reads_the_database(client):
    client.post("/api/budget/", json=budget(category="transport", amount="80.00"))
    client.post("/api/budget/", json=budget(category="food", amount="250.00"))

    response = client.get("/api/budget/")
    assert response.status_code == 200
    # Sorted by category, so food comes before transport.
    assert [row["category"] for row in response.json()] == ["food", "transport"]
    assert [row["amount"] for row in response.json()] == ["250.00", "80.00"]


def test_list_filters_by_trip(client):
    client.post("/api/budget/", json=budget(trip_id=1, category="food"))
    client.post("/api/budget/", json=budget(trip_id=2, category="lodging"))

    response = client.get("/api/budget/", params={"trip_id": 2})
    assert [row["category"] for row in response.json()] == ["lodging"]


def test_currency_defaults_to_eur(client):
    response = client.post(
        "/api/budget/",
        json={"trip_id": 1, "category": "activities", "amount": "40.00"},
    )
    assert response.status_code == 201
    assert response.json()["currency"] == "EUR"


def test_amount_as_float_is_rejected(client):
    response = client.post("/api/budget/", json=budget(amount=19.95))
    assert response.status_code == 422


def test_negative_amount_is_rejected(client):
    response = client.post("/api/budget/", json=budget(amount="-1.00"))
    assert response.status_code == 422


def test_zero_amount_is_allowed(client):
    response = client.post("/api/budget/", json=budget(amount="0.00"))
    assert response.status_code == 201
    assert response.json()["amount"] == "0.00"


def test_bad_currency_is_rejected(client):
    response = client.post("/api/budget/", json=budget(currency="euro"))
    assert response.status_code == 422


def test_blank_category_is_rejected(client):
    response = client.post("/api/budget/", json=budget(category="   "))
    assert response.status_code == 422


def test_missing_trip_is_not_found(client):
    missing = client.post("/api/budget/", json=budget(trip_id=999))
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Trip not found"

    created = client.post("/api/budget/", json=budget()).json()
    response = client.put(f"/api/budget/{created['id']}", json=budget(trip_id=999))
    assert response.status_code == 404
    assert response.json()["detail"] == "Trip not found"
    # The budget was not changed.
    assert client.get(f"/api/budget/{created['id']}").json()["trip_id"] == 1


# Read one, update, delete ------------------------------------------------------


def test_get_one_budget(client):
    created = client.post("/api/budget/", json=budget()).json()

    response = client.get(f"/api/budget/{created['id']}")
    assert response.status_code == 200
    assert response.json() == created


def test_update_budget(client):
    created = client.post("/api/budget/", json=budget()).json()

    changes = budget(category="meals", amount="300.50", currency="usd", trip_id=2)
    response = client.put(f"/api/budget/{created['id']}", json=changes)
    assert response.status_code == 200
    assert response.json() == {
        "id": created["id"],
        "trip_id": 2,
        "category": "meals",
        "amount": "300.50",
        "currency": "USD",
    }
    # The change is saved in the database, not only returned.
    assert client.get(f"/api/budget/{created['id']}").json()["amount"] == "300.50"
    assert len(client.get("/api/budget/").json()) == 1


def test_update_with_invalid_data_is_rejected_and_keeps_the_budget(client):
    created = client.post("/api/budget/", json=budget()).json()

    response = client.put(f"/api/budget/{created['id']}", json=budget(amount="-5"))
    assert response.status_code == 422
    assert client.get(f"/api/budget/{created['id']}").json() == created


def test_delete_budget(client):
    created = client.post("/api/budget/", json=budget()).json()

    response = client.delete(f"/api/budget/{created['id']}")
    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"/api/budget/{created['id']}").status_code == 404
    assert client.get("/api/budget/").json() == []


def test_unknown_budget_gives_404(client):
    assert client.get("/api/budget/99").status_code == 404
    assert client.put("/api/budget/99", json=budget()).status_code == 404
    assert client.delete("/api/budget/99").status_code == 404
    assert client.get("/api/budget/99").json() == {"detail": "Budget not found"}


def test_id_must_be_a_number(client):
    assert client.get("/api/budget/abc").status_code == 422


# Amount left per category -----------------------------------------------------


def add_booking(client, kind="hotel", price="100.00", currency="EUR", trip_id=1):
    with client.session() as db:
        db.add(
            Booking(
                trip_id=trip_id,
                kind=kind,
                name=f"{kind} in Lisbon",
                price=Decimal(price),
                currency=currency,
                date=date(2026, 7, 2),
            )
        )
        db.commit()


def add_expense(client, amount="50.00", currency="EUR", trip_id=1):
    with client.session() as db:
        db.add(
            Expense(
                trip_id=trip_id,
                paid_by_traveller_id=1,
                description="Dinner in Lisbon",
                amount=Decimal(amount),
                currency=currency,
                spent_on=date(2026, 7, 2),
            )
        )
        db.commit()


def left(client, trip_id=1):
    response = client.get("/api/budget/left", params={"trip_id": trip_id})
    assert response.status_code == 200
    return {(row["category"], row["currency"]): row for row in response.json()}


def test_amount_left_without_any_spending_is_the_whole_budget(client):
    client.post("/api/budget/", json=budget(category="food", amount="250.00"))

    row = left(client)[("food", "EUR")]
    assert row == {
        "category": "food",
        "currency": "EUR",
        "has_budget": True,
        "budget": "250.00",
        "spent_bookings": "0.00",
        "spent_shared_costs": "0.00",
        "spent": "0.00",
        "left": "250.00",
    }


def test_amount_left_for_a_trip_without_budgets_is_empty(client):
    assert client.get("/api/budget/left", params={"trip_id": 7}).json() == []


def test_amount_left_needs_a_trip_id(client):
    assert client.get("/api/budget/left").status_code == 422


def test_bookings_are_subtracted_from_the_category_with_the_same_kind(client):
    client.post("/api/budget/", json=budget(category="hotel", amount="500.00"))
    client.post("/api/budget/", json=budget(category="activity", amount="100.00"))
    add_booking(client, "hotel", "180.00")
    add_booking(client, "hotel", "120.50")
    add_booking(client, "activity", "40.25")

    rows = left(client)
    assert rows[("hotel", "EUR")]["spent_bookings"] == "300.50"
    assert rows[("hotel", "EUR")]["left"] == "199.50"
    assert rows[("activity", "EUR")]["left"] == "59.75"


def test_shared_costs_are_subtracted_from_the_shared_costs_category(client):
    client.post("/api/budget/", json=budget(category="Shared costs", amount="200.00"))
    add_expense(client, "84.50")
    add_expense(client, "30.10")

    row = left(client)[("Shared costs", "EUR")]
    assert row["spent_shared_costs"] == "114.60"
    assert row["spent_bookings"] == "0.00"
    assert row["left"] == "85.40"


def test_bookings_and_shared_costs_together(client):
    client.post("/api/budget/", json=budget(category="hotel", amount="400.00"))
    client.post("/api/budget/", json=budget(category="shared_costs", amount="150.00"))
    client.post("/api/budget/", json=budget(category="food", amount="250.00"))
    add_booking(client, "hotel", "399.99")
    add_expense(client, "10.01")
    add_expense(client, "0.10")

    rows = left(client)
    assert rows[("hotel", "EUR")]["left"] == "0.01"
    assert rows[("shared_costs", "EUR")]["spent"] == "10.11"
    assert rows[("shared_costs", "EUR")]["left"] == "139.89"
    # Nothing is spent in food, so all of it is left.
    assert rows[("food", "EUR")]["left"] == "250.00"


def test_money_is_exact(client):
    client.post("/api/budget/", json=budget(category="activity", amount="1.00"))
    for _ in range(3):
        add_booking(client, "activity", "0.10")

    assert left(client)[("activity", "EUR")]["left"] == "0.70"


def test_over_budget_is_negative(client):
    client.post("/api/budget/", json=budget(category="hotel", amount="100.00"))
    add_booking(client, "hotel", "130.00")

    assert left(client)[("hotel", "EUR")]["left"] == "-30.00"


def test_only_the_spending_of_the_same_trip_counts(client):
    client.post("/api/budget/", json=budget(category="hotel", amount="500.00", trip_id=1))
    client.post("/api/budget/", json=budget(category="hotel", amount="900.00", trip_id=2))
    add_booking(client, "hotel", "100.00", trip_id=1)
    add_booking(client, "hotel", "700.00", trip_id=2)
    add_expense(client, "60.00", trip_id=2)

    assert left(client, trip_id=1)[("hotel", "EUR")]["left"] == "400.00"
    rows = left(client, trip_id=2)
    assert rows[("hotel", "EUR")]["left"] == "200.00"
    assert ("Shared costs", "EUR") in rows
    assert ("Shared costs", "EUR") not in left(client, trip_id=1)


def test_category_names_match_ignoring_case_and_plurals(client):
    client.post("/api/budget/", json=budget(category="Hotels", amount="300.00"))
    client.post("/api/budget/", json=budget(category="ACTIVITIES", amount="100.00"))
    add_booking(client, "hotel", "100.00")
    add_booking(client, "activity", "10.00")

    rows = left(client)
    assert rows[("Hotels", "EUR")]["left"] == "200.00"
    assert rows[("ACTIVITIES", "EUR")]["left"] == "90.00"
    assert len(rows) == 2


def test_other_names_for_a_kind_are_used_when_there_is_no_exact_budget(client):
    client.post("/api/budget/", json=budget(category="lodging", amount="500.00"))
    client.post("/api/budget/", json=budget(category="transport", amount="300.00"))
    add_booking(client, "hotel", "200.00")
    add_booking(client, "flight", "120.00")

    rows = left(client)
    assert rows[("lodging", "EUR")]["left"] == "300.00"
    assert rows[("transport", "EUR")]["left"] == "180.00"
    assert len(rows) == 2


def test_the_exact_name_wins_and_a_booking_is_counted_once(client):
    client.post("/api/budget/", json=budget(category="hotel", amount="500.00"))
    client.post("/api/budget/", json=budget(category="lodging", amount="500.00"))
    add_booking(client, "hotel", "200.00")

    rows = left(client)
    assert rows[("hotel", "EUR")]["spent"] == "200.00"
    assert rows[("lodging", "EUR")]["spent"] == "0.00"


def test_two_budgets_for_the_same_category_are_added_up(client):
    client.post("/api/budget/", json=budget(category="food", amount="100.00"))
    client.post("/api/budget/", json=budget(category="Food", amount="50.50"))

    rows = left(client)
    assert len(rows) == 1
    assert rows[("food", "EUR")]["budget"] == "150.50"


def test_spending_without_a_budget_shows_as_a_row_with_no_budget(client):
    client.post("/api/budget/", json=budget(category="food", amount="250.00"))
    add_booking(client, "flight", "89.90")
    add_expense(client, "20.00")

    rows = left(client)
    assert rows[("Flight", "EUR")] == {
        "category": "Flight",
        "currency": "EUR",
        "has_budget": False,
        "budget": "0.00",
        "spent_bookings": "89.90",
        "spent_shared_costs": "0.00",
        "spent": "89.90",
        "left": "-89.90",
    }
    assert rows[("Shared costs", "EUR")]["has_budget"] is False
    assert rows[("food", "EUR")]["has_budget"] is True


def test_currencies_are_never_mixed(client):
    client.post("/api/budget/", json=budget(category="hotel", amount="500.00", currency="EUR"))
    add_booking(client, "hotel", "100.00", currency="EUR")
    add_booking(client, "hotel", "999.00", currency="USD")

    rows = left(client)
    assert rows[("hotel", "EUR")]["left"] == "400.00"
    assert rows[("Hotel", "USD")]["spent"] == "999.00"
    assert rows[("Hotel", "USD")]["has_budget"] is False


def test_results_are_sorted_by_category_then_currency(client):
    client.post("/api/budget/", json=budget(category="hotel", amount="1.00", currency="USD"))
    client.post("/api/budget/", json=budget(category="hotel", amount="1.00", currency="EUR"))
    client.post("/api/budget/", json=budget(category="activity", amount="1.00"))

    response = client.get("/api/budget/left", params={"trip_id": 1})
    assert [(row["category"], row["currency"]) for row in response.json()] == [
        ("activity", "EUR"),
        ("hotel", "EUR"),
        ("hotel", "USD"),
    ]


def test_amount_left_logic_uses_decimal_without_a_database():
    budgets = [Budget(trip_id=1, category="Hotel", amount=Decimal("100.00"), currency="EUR")]
    bookings = [
        Booking(
            trip_id=1,
            kind="hotel",
            name="Hotel Alfama",
            price=Decimal("33.33"),
            currency="EUR",
            date=date(2026, 7, 2),
        )
    ]
    expenses = []

    (result,) = amount_left(budgets, bookings, expenses)
    assert result.left == Decimal("66.67")
    assert isinstance(result.left, Decimal)


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("Hotel", "hotel"),
        ("hotels", "hotel"),
        ("Activities", "activity"),
        ("Shared_costs", "shared cost"),
        ("  Shared   costs ", "shared cost"),
        ("glass", "glass"),
    ],
)
def test_category_key(name, key):
    assert category_key(name) == key
